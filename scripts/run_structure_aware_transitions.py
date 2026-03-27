"""
run_structure_aware_transitions.py
====================================
Structure-aware DJ transitions for seed=54.

Uses track_structure_map.csv to adjust entry/exit points:
  - entry_t → drop_sec   if drop_sec > entry_t + 5  (enter at energetic climax)
  - exit_t  → outro_start_sec  if outro_start_sec < exit_t - 3  (leave before outro)

Safety check for bridge tracks: new entry_t must be < next_exit_t - 8s to
prevent raw_dwell from going negative.

Renders 1 WAV (precue_subtle) and compares with v6.15 seed=54 baseline (291s).

PREFIX = "selfmade_transition_structure_aware"
"""
from __future__ import annotations

import sys, traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "scripts"))
sys.path.insert(0, str(_ROOT))

import numpy as np
import pandas as pd
import soundfile as sf

from paths import PROJECT_ROOT, REGISTRY_DIR
from dj_route.bootstrap import RegistryBootstrapConfig, load_registry_bundle
from dj_route.anchors   import resolve_anchor
from dj_route.baseline  import run_selected_anchor_baseline

import route_dj_core       as dj
import dj_experiments      as dje
import dj_metrics          as djm
import dj_continuous_route as djc

try:
    from scipy.signal import butter, sosfilt
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
ANCHOR_SEED       = 54
LIMIT_TRACKS      = 60
MAX_SEC_ANALYSIS  = 90.0
N_ROUTE_TRACKS    = 8
TOPN              = 15
MIN_KEEP          = 5
RETRIEVAL_K       = 120

PRE_ROLL_DEFAULT  = 6.0
POST_ROLL_DEFAULT = 6.0
MIN_PRE_ROLL      = 1.0
MIN_POST_ROLL     = 2.0
DESIRED_BODY_SEC  = 6.0
MIN_BODY_SEC      = 4.0
OLA_STITCH_SEC    = 0.010

BASS_CUTOFF_HZ      = 200
FILTER_CUTOFF_START = 1500
VOCAL_HR_THRESHOLD  = 0.85

PRECUE_CFG = {
    "duck_db":         -1.5,
    "duck_ramp_sec":   0.5,
    "apply_condition": "eff_pre_ge_2",
}
VARIANT_NAME = "precue_subtle"

# Structure-aware thresholds
DROP_AHEAD_MIN_SEC   = 5.0   # drop_sec > entry_t + 5 → use drop as entry
OUTRO_EARLY_MIN_SEC  = 3.0   # outro_start_sec < exit_t - 3 → use outro as exit
DROP_BRIDGE_MARGIN   = 8.0   # bridge safety: new entry_t < next_exit_t - 8

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
STRUCT_MAP_CSV  = PROJECT_ROOT / "outputs" / "tables" / "track_structure_map.csv"
PREFIX          = "selfmade_transition_structure_aware"
V615_DURATION   = 291.0   # baseline from v6.15 seed=54

OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

EXPRESSIVE_PROFILE = {
    "phrase_curve":              "asymmetric_expressive",
    "filter_curve":              "log_strong",
    "bass_swap_mode":            "v2_duck80",
    "single_phrase_min_eff_pre": 0.8,
    "fade_delta_phrase":         1.0,
    "fade_delta_filter":         1.0,
    "fade_delta_bass":           2.0,
    "fade_delta_blend":          2.5,
    "fade_max_phrase":           8.5,
    "fade_max_filter":           7.5,
    "fade_max_bass":             8.5,
    "fade_max_blend":            10.0,
}

LOG: list = []
START_TS = datetime.now()


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode("ascii", errors="replace").decode("ascii"))
    LOG.append(line)


# ---------------------------------------------------------------------------
# Load structure map
# ---------------------------------------------------------------------------
def load_structure_map(csv_path: Path) -> Dict[str, dict]:
    """Returns dict keyed by filename (basename, case-preserved)."""
    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    result: Dict[str, dict] = {}
    for _, row in df.iterrows():
        fn = str(row["filename"])
        result[fn] = {
            "drop_sec":        float(row["drop_sec"]),
            "outro_start_sec": float(row["outro_start_sec"]),
            "duration_sec":    float(row["duration_sec"]),
        }
    return result


# ---------------------------------------------------------------------------
# Structure-aware route adjustment
# ---------------------------------------------------------------------------
def apply_structure_adjustments(
    route_df: pd.DataFrame,
    struct_map: Dict[str, dict],
) -> tuple[pd.DataFrame, List[dict]]:
    """
    Modify entry_t and exit_t in route_df based on structural features.

    Returns:
        modified_df  — copy of route_df with adjusted times
        struct_diag  — per-step diagnostic rows
    """
    df = route_df.copy()
    n = len(df)
    struct_diag: List[dict] = []

    for i in range(n):
        row     = df.iloc[i]
        a_name  = Path(str(row["A_path"])).name
        b_name  = Path(str(row["B_path"])).name
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])

        # ── outro adjustment (exit_t of A) ──────────────────────────────────
        outro_applied   = False
        exit_t_orig     = exit_t
        exit_t_new      = exit_t
        a_info = struct_map.get(a_name, {})
        if a_info:
            outro = float(a_info["outro_start_sec"])
            if outro < exit_t - OUTRO_EARLY_MIN_SEC:
                exit_t_new    = outro
                outro_applied = True
                log(f"  [struct outro] step {i+1}: {a_name[:35]} "
                    f"exit {exit_t_orig:.1f}→{exit_t_new:.1f}s")

        # ── drop adjustment (entry_t of B) ───────────────────────────────────
        drop_applied    = False
        entry_t_orig    = entry_t
        entry_t_new     = entry_t
        skip_reason     = ""
        b_info = struct_map.get(b_name, {})
        if b_info:
            drop = float(b_info["drop_sec"])
            if drop > entry_t + DROP_AHEAD_MIN_SEC:
                # Safety check: is this a bridge track?
                is_bridge = (i < n - 1 and
                             str(row["B_path"]) == str(df.iloc[i + 1]["A_path"]))
                if is_bridge:
                    next_exit_t = float(df.iloc[i + 1]["exit_t"])
                    if drop >= next_exit_t - DROP_BRIDGE_MARGIN:
                        skip_reason = (f"unsafe: drop={drop:.1f} >= "
                                       f"next_exit={next_exit_t:.1f}-{DROP_BRIDGE_MARGIN}")
                        log(f"  [struct drop] step {i+1}: SKIP {b_name[:35]} — {skip_reason}")
                    else:
                        entry_t_new  = drop
                        drop_applied = True
                        log(f"  [struct drop] step {i+1}: {b_name[:35]} "
                            f"entry {entry_t_orig:.1f}→{entry_t_new:.1f}s (bridge OK)")
                else:
                    # Last B track (outro) or non-bridge — just check duration
                    dur = float(b_info.get("duration_sec", 9999))
                    if drop < dur - 10.0:
                        entry_t_new  = drop
                        drop_applied = True
                        log(f"  [struct drop] step {i+1}: {b_name[:35]} "
                            f"entry {entry_t_orig:.1f}→{entry_t_new:.1f}s (outro track)")
                    else:
                        skip_reason = f"drop too late: drop={drop:.1f} >= dur-10={dur-10:.1f}"

        # Apply to dataframe
        if exit_t_new != exit_t_orig:
            df.at[df.index[i], "exit_t"] = exit_t_new
        if entry_t_new != entry_t_orig:
            df.at[df.index[i], "entry_t"] = entry_t_new

        struct_diag.append({
            "step":         i + 1,
            "A_title":      a_name[:40],
            "B_title":      b_name[:40],
            "exit_t_orig":  round(exit_t_orig,  2),
            "exit_t_new":   round(exit_t_new,   2),
            "outro_applied": outro_applied,
            "entry_t_orig": round(entry_t_orig, 2),
            "entry_t_new":  round(entry_t_new,  2),
            "drop_applied": drop_applied,
            "skip_reason":  skip_reason,
            "drop_sec":     round(float(b_info.get("drop_sec", 0)), 2) if b_info else None,
            "outro_sec":    round(float(a_info.get("outro_start_sec", 0)), 2) if a_info else None,
        })

    n_drop  = sum(1 for r in struct_diag if r["drop_applied"])
    n_outro = sum(1 for r in struct_diag if r["outro_applied"])
    log(f"  Structure adjustments: drop={n_drop}/{n}  outro={n_outro}/{n}")
    return df, struct_diag


# ---------------------------------------------------------------------------
# (Identical DSP helpers from v6.15)
# ---------------------------------------------------------------------------
def choose_transition_policy_musical(row, route_mode="smooth", analyses=None):
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    vocal_risk  = False
    if analyses:
        hr = analyses.get(str(row.get("A_path", "")), {}).get("harmonic_ratio", 0.4)
        vocal_risk = float(hr) > VOCAL_HR_THRESHOLD
    if stretch_dev > 0.12:
        return {"transition_type": "micro_xfade", "fade_sec": 3.0 if vocal_risk else 2.0,
                "reason": "tempo_mismatch", "vocal_risk": vocal_risk}
    if route_mode in ("smooth", "rap", "chill"):
        if score2 >= 1.20 and key_d <= 2 and energy_jump < 0.07:
            return {"transition_type": "long_xfade", "fade_sec": 6.0 if vocal_risk else 8.0,
                    "reason": "high_score", "vocal_risk": vocal_risk}
        return {"transition_type": "short_xfade", "fade_sec": 4.0 if vocal_risk else 5.0,
                "reason": "default_smooth", "vocal_risk": vocal_risk}
    if energy_jump > 0.20:
        return {"transition_type": "cut", "fade_sec": 0.25,
                "reason": "energy_jump", "vocal_risk": vocal_risk}
    return {"transition_type": "short_xfade", "fade_sec": 3.0,
            "reason": "default_club", "vocal_risk": vocal_risk}


def dwell_analysis(route_df, policies, rate_map):
    n = len(route_df)
    pre_rolls  = [PRE_ROLL_DEFAULT]  * n
    post_rolls = [POST_ROLL_DEFAULT] * n
    dwell_diag: List[dict] = []

    for i in range(n - 1):
        ri   = route_df.iloc[i].to_dict()
        rip1 = route_df.iloc[i + 1].to_dict()
        if str(ri["B_path"]) != str(rip1["A_path"]):
            continue
        B_path    = str(ri["B_path"])
        entry_t   = float(ri["entry_t"])
        next_exit = float(rip1["exit_t"])
        rate_b    = float(rate_map[B_path])
        fade_i    = float(policies[i]["fade_sec"])
        raw_dwell = next_exit - entry_t

        too_short = raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_i) * rate_b

        def _bh(pr, pnr):
            return max(0.0, ((next_exit - pnr * rate_b) -
                             (entry_t + (pr + fade_i) * rate_b)) / rate_b)

        if _bh(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT) >= MIN_BODY_SEC:
            used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
            dwell_pass = True; reason = "ok_defaults"
        else:
            bmin = _bh(MIN_POST_ROLL, MIN_PRE_ROLL)
            if bmin <= 0.5:
                dwell_pass = False
                if too_short:
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                    reason = f"too_short_{raw_dwell:.2f}s"
                else:
                    used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
                    reason = f"unavoidable_{raw_dwell:.2f}s"
            else:
                dp = max(MIN_POST_ROLL, min(POST_ROLL_DEFAULT,
                         raw_dwell / rate_b - MIN_PRE_ROLL - fade_i - DESIRED_BODY_SEC))
                if _bh(dp, MIN_PRE_ROLL) >= MIN_BODY_SEC:
                    used_post = dp; used_pre = MIN_PRE_ROLL
                    dwell_pass = True; reason = f"adj_post={dp:.1f}s"
                else:
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                    dwell_pass = bmin >= MIN_BODY_SEC
                    reason = f"min_body={bmin:.1f}s"
            post_rolls[i]    = used_post
            pre_rolls[i + 1] = used_pre

        dwell_diag.append({
            "step": i+1, "B_path": B_path,
            "raw_dwell_sec":    round(raw_dwell, 3),
            "body_sec":         round(_bh(used_post, used_pre), 2),
            "dwell_pass":       dwell_pass,
            "too_short_bridge": too_short,
            "reason":           reason,
        })
    return pre_rolls, post_rolls, dwell_diag


def _read_exact(path, start_orig, heard_sec, rate, sr):
    heard_sec = max(0.0, float(heard_sec)); rate = max(1e-4, float(rate))
    if heard_sec <= 0: return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, max(0.0, float(start_orig)),
                                  heard_sec * rate + 0.25, sr=sr, channels=2)
    seg_st = dj.time_stretch_best_effort(seg, rate=rate, sr=sr)
    need = int(round(heard_sec * sr))
    if seg_st.shape[1] < need:
        pad = np.zeros((2, need - seg_st.shape[1]), dtype=np.float32)
        seg_st = np.concatenate([seg_st, pad], axis=1)
    return seg_st[:, :need].astype(np.float32)


def _read_interval(path, start_orig, end_orig, rate, sr):
    rate = max(1e-4, float(rate)); start_orig = max(0.0, float(start_orig))
    end_orig = max(start_orig, float(end_orig))
    orig_dur = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6: return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    return dj.time_stretch_best_effort(seg, rate=rate, sr=sr).astype(np.float32)


def _ola_join(seg_a, seg_b, n_ola):
    n = min(n_ola, seg_a.shape[1], seg_b.shape[1])
    if n <= 0: return np.concatenate([seg_a, seg_b], axis=1)
    t = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    ov = seg_a[:, -n:] * np.cos(t) + seg_b[:, :n] * np.sin(t)
    return np.concatenate([seg_a[:, :-n], ov, seg_b[:, n:]], axis=1)


def _apply_hpf(audio, cutoff_hz, sr, order=2):
    if not SCIPY_AVAILABLE or cutoff_hz <= 10: return audio
    fc = float(np.clip(cutoff_hz / (sr / 2.0), 1e-4, 0.9999))
    sos = butter(order, fc, btype="high", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


def _apply_lpf(audio, cutoff_hz, sr, order=2):
    if not SCIPY_AVAILABLE or cutoff_hz >= (sr / 2 - 10): return audio
    fc = float(np.clip(cutoff_hz / (sr / 2.0), 1e-4, 0.9999))
    sos = butter(order, fc, btype="low", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


def _phrase_fade_v2(a_seg, b_seg, n_fade, phrase_curve):
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0: return np.concatenate([a_seg, b_seg], axis=1)
    a_pow, b_pow = (0.5, 1.8) if phrase_curve == "asymmetric_expressive" else \
                   (0.7, 1.4) if phrase_curve == "asymmetric_gentle" else (0.4, 2.5)
    t  = np.linspace(0.0, 1.0, n, dtype=np.float32)
    fo = np.clip(np.cos(t * np.pi / 2), 0.0, 1.0) ** a_pow
    fi = np.clip(np.sin(t * np.pi / 2), 0.0, 1.0) ** b_pow
    cross = a_seg[:, La-n:] * fo[None, :] + b_seg[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def _filter_fade_v2(a_seg, b_seg, n_fade, sr, filter_curve):
    if not SCIPY_AVAILABLE: return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)
    hold_frac = 0.60 if filter_curve == "log_strong" else \
                0.40 if filter_curve == "log_moderate" else 0.75
    b_hpf = _apply_hpf(b_seg, FILTER_CUTOFF_START, sr)
    b_mod = b_seg.copy()
    n_eff = min(n_fade, b_seg.shape[1])
    t     = np.linspace(0.0, 1.0, n_eff, dtype=np.float32)
    sweep = np.clip((t - hold_frac) / max(1.0 - hold_frac, 1e-6), 0.0, 1.0)
    t_filt = np.where(t < hold_frac, np.ones_like(t),
                      0.5 * (1.0 + np.cos(np.pi * sweep))).astype(np.float32)
    b_mod[:, :n_eff] = (b_hpf[:, :n_eff] * t_filt[None, :] +
                        b_seg[:, :n_eff] * (1.0 - t_filt)[None, :])
    La = a_seg.shape[1]; n = min(n_fade, La, b_mod.shape[1])
    t2 = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    cross = a_seg[:, La-n:] * np.cos(t2) + b_mod[:, :n] * np.sin(t2)
    return np.concatenate([a_seg[:, :La-n], cross, b_mod[:, n:]], axis=1)


def _bass_swap_v2(a_seg, b_seg, n_fade, sr, bass_swap_mode):
    if not SCIPY_AVAILABLE: return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)
    a_lo = _apply_lpf(a_seg, BASS_CUTOFF_HZ, sr); a_hi = _apply_hpf(a_seg, BASS_CUTOFF_HZ, sr)
    b_lo = _apply_lpf(b_seg, BASS_CUTOFF_HZ, sr); b_hi = _apply_hpf(b_seg, BASS_CUTOFF_HZ, sr)
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0: return np.concatenate([a_seg, b_seg], axis=1)
    swap_pt, pre_duck = (0.72, 0.22) if bass_swap_mode == "v2_duck80" else \
                        (0.65, 0.15) if bass_swap_mode == "v2_duck70" else (0.78, 0.30)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    a_hi_c = np.cos(t * np.pi / 2); b_hi_c = np.sin(t * np.pi / 2)
    pre_duck_env = np.where(t < swap_pt, 1.0 - pre_duck * (t / max(swap_pt, 1e-6)),
                            np.zeros_like(t)).astype(np.float32)
    t_swap   = np.clip((t - swap_pt) / max(1.0 - swap_pt, 1e-6), 0.0, 1.0)
    swap_exit = np.cos(t_swap * np.pi / 2).astype(np.float32)
    a_bass_c = np.where(t < swap_pt, pre_duck_env, pre_duck_env * swap_exit)
    b_bass_c = np.sin(t_swap * np.pi / 2)
    cross = (a_hi[:, La-n:] * a_hi_c[None, :] + a_lo[:, La-n:] * a_bass_c[None, :] +
             b_hi[:, :n]    * b_hi_c[None, :] + b_lo[:, :n]    * b_bass_c[None, :])
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def choose_style_v615(row, policy, route_mode, eff_pre, profile, vocal_risk=False):
    stretch_dev = abs(float(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6))))
    key_dist    = float(row.get("key_distance", 1.0))
    energy_jump = float(row.get("energy_jump", 0.0))
    score2      = float(row.get("score2", 0.0))
    min_blend   = float(profile["single_phrase_min_eff_pre"])

    if eff_pre < 0.3:
        base = "phrase_fade"
    elif key_dist == 0.0 and energy_jump > 0.10:
        base = "bass_swap"
    elif stretch_dev > 0.12:
        base = "filter_fade"
    elif score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_blend:
        base = "single_phrase_blend"
    else:
        base = "phrase_fade"

    if vocal_risk:
        if base == "single_phrase_blend": return ("phrase_fade", base, True)
        if base == "bass_swap":           return ("filter_fade", base, True)
    return (base, base, False)


def crossfade_v615(style, a_seg, b_seg, fade_sec, sr, profile):
    n = int(round(fade_sec * sr))
    if style in ("phrase_fade", "single_phrase_blend"):
        return _phrase_fade_v2(a_seg, b_seg, n, profile["phrase_curve"])
    elif style == "filter_fade":
        return _filter_fade_v2(a_seg, b_seg, n, sr, profile["filter_curve"])
    elif style == "bass_swap":
        return _bass_swap_v2(a_seg, b_seg, n, sr, profile["bass_swap_mode"])
    return dj.equal_power_crossfade(a_seg, b_seg, n=n)


def _should_apply_precue(eff_pre):
    return eff_pre >= 2.0


def _apply_precue_duck(a_seg, duck_db, duck_ramp_sec, eff_pre_sec, sr):
    n_pre  = int(round(eff_pre_sec * sr))
    n_ramp = min(int(round(duck_ramp_sec * sr)), n_pre)
    if n_ramp <= 0 or n_pre > a_seg.shape[1]: return a_seg
    duck_lin = float(10.0 ** (float(duck_db) / 20.0))
    ramp = np.linspace(1.0, duck_lin, n_ramp, dtype=np.float32)
    result = a_seg.copy()
    result[:, n_pre - n_ramp : n_pre] *= ramp[None, :]
    return result


# ---------------------------------------------------------------------------
# Main render
# ---------------------------------------------------------------------------
def render_structure_aware(bundle, struct_map: Dict[str, dict],
                            render_cfg_main) -> dict:
    log(f"\n  === structure_aware seed={ANCHOR_SEED} ===")

    anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
    try:
        log(f"  anchor: [{anchor.genre}] {anchor.title}")
    except UnicodeEncodeError:
        log(f"  anchor: seed={ANCHOR_SEED}")

    artifacts = run_selected_anchor_baseline(
        dj=dj, dje=dje, djc=djc, bundle=bundle, anchor=anchor, djm=djm,
        n_tracks=N_ROUTE_TRACKS, topn=TOPN, min_keep=MIN_KEEP,
        retrieval_k=RETRIEVAL_K,
    )
    route_df_orig = artifacts.route_df
    route_mode    = artifacts.route_mode
    n_steps       = len(route_df_orig)

    log(f"  route: {n_steps} steps  mode={route_mode}")

    # ── Apply structure-aware adjustments ──────────────────────────────────
    route_df, struct_diag = apply_structure_adjustments(route_df_orig, struct_map)
    n_drop  = sum(1 for r in struct_diag if r["drop_applied"])
    n_outro = sum(1 for r in struct_diag if r["outro_applied"])

    # ── Policies ──────────────────────────────────────────────────────────
    policies = [choose_transition_policy_musical(
        row.to_dict(), route_mode=route_mode,
        analyses=bundle.analyses) for _, row in route_df.iterrows()]

    # ── Rates + dwell ─────────────────────────────────────────────────────
    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"].astype(str),
                        rates_df["playback_rate"].astype(float)))
    pre_rolls, post_rolls, dwell_diag = dwell_analysis(route_df, policies, rate_map)
    n_dwell_pass = sum(1 for d in dwell_diag if d["dwell_pass"])
    n_too_short  = sum(1 for d in dwell_diag if d["too_short_bridge"])
    log(f"  dwell: {n_dwell_pass}/{len(dwell_diag)}  too_short: {n_too_short}")

    # ── Render ─────────────────────────────────────────────────────────────
    profile     = EXPRESSIVE_PROFILE
    out_wav     = OUT_RENDERS / f"{PREFIX}_{VARIANT_NAME}.wav"
    sr          = int(render_cfg_main.sr)
    target_peak = float(getattr(render_cfg_main, "target_peak", 0.98))
    n_ola       = int(round(OLA_STITCH_SEC * sr))
    gap         = np.zeros((2, int(round(0.02 * sr))), dtype=np.float32)

    fade_delta_map = {
        "phrase_fade": float(profile["fade_delta_phrase"]),
        "filter_fade": float(profile["fade_delta_filter"]),
        "bass_swap":   float(profile["fade_delta_bass"]),
        "single_phrase_blend": float(profile["fade_delta_blend"]),
    }
    fade_max_map = {
        "phrase_fade": float(profile["fade_max_phrase"]),
        "filter_fade": float(profile["fade_max_filter"]),
        "bass_swap":   float(profile["fade_max_bass"]),
        "single_phrase_blend": float(profile["fade_max_blend"]),
    }

    cursors: Dict[str, float] = {}
    def get_cursor(p):    return cursors.get(str(p), 0.0)
    def set_cursor(p, v): cursors[str(p)] = max(cursors.get(str(p), 0.0), v)

    pieces:    List[dict] = []
    log_rows:  List[dict] = []
    style_diag: List[dict] = []
    cont_segs: List[dict] = []
    track_prev: Dict[str, float] = {}
    seg_step = [0]

    def add_piece(audio, join_after="gap"):
        pieces.append({"audio": audio, "join_after": join_after})
    def set_last_join(jn):
        if pieces: pieces[-1]["join_after"] = jn

    def record_seg(kind, path, title, os, oe, hs, rv):
        seg_step[0] += 1; p = str(path); prev = track_prev.get(p)
        overlap = max(0.0, prev - os) if prev is not None else 0.0
        mono_ok = (prev is None) or (os >= prev - 0.05)
        track_prev[p] = oe
        cont_segs.append({
            "step": seg_step[0], "kind": kind, "track_path": p,
            "track_title": title[:40],
            "original_start_sec": round(os, 3), "original_end_sec": round(oe, 3),
            "heard_sec": round(hs, 3), "playback_rate": round(rv, 4),
            "monotonic_ok": mono_ok,
            "rewind_sec": round(overlap, 3),
        })

    # Intro
    r0      = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[str(r0["A_path"])])
    intro_end   = max(0.0, float(r0["exit_t"]) - pre_rolls[0] * rate_a0)
    intro_start = max(0.0, intro_end - 25.0 * rate_a0)
    intro = _read_interval(r0["A_path"], intro_start, intro_end, rate_a0, sr)
    if intro.shape[1] > 0:
        add_piece(intro, "gap")
        h_intro = intro.shape[1] / sr
        log_rows.append({"kind": "intro", "track": Path(str(r0["A_path"])).name,
                          "heard_sec": round(h_intro, 2)})
        record_seg("intro", r0["A_path"], Path(str(r0["A_path"])).name,
                   intro_start, intro_end, h_intro, rate_a0)
    set_cursor(str(r0["A_path"]), intro_end)

    # Transitions + bodies
    for i in range(n_steps):
        row     = route_df.iloc[i].to_dict()
        rate_a  = float(rate_map[str(row["A_path"])])
        rate_b  = float(rate_map[str(row["B_path"])])
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])
        score2  = float(row.get("score2", 0.0))
        a_title = Path(str(row["A_path"])).name
        b_title = Path(str(row["B_path"])).name

        hr_a = float(bundle.analyses.get(str(row["A_path"]), {})
                     .get("harmonic_ratio", 0.4))
        vocal_risk = hr_a > VOCAL_HR_THRESHOLD

        pre_i  = float(pre_rolls[i])
        post_i = float(post_rolls[i])

        cursor_a      = get_cursor(str(row["A_path"]))
        ideal_a_start = max(0.0, exit_t - pre_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)
        eff_pre = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0

        style, style_orig, vocal_dg = choose_style_v615(
            row=row, policy=policies[i], route_mode=route_mode,
            eff_pre=eff_pre, profile=profile, vocal_risk=vocal_risk)
        if vocal_dg:
            log(f"  [vocal_dg] step {i+1}: {style_orig}->{style}")

        base_fade = float(policies[i]["fade_sec"])
        fade_sec  = min(base_fade + fade_delta_map.get(style, 0.0),
                        fade_max_map.get(style, 9.0))

        a_heard  = eff_pre + fade_sec
        a_seg    = _read_exact(row["A_path"], a_start, a_heard, rate_a, sr)
        set_cursor(str(row["A_path"]), a_start + a_heard * rate_a)
        record_seg("trans_a", row["A_path"], a_title, a_start,
                   a_start + a_heard * rate_a, a_heard, rate_a)

        b_heard  = post_i + fade_sec
        b_seg    = _read_exact(row["B_path"], entry_t, b_heard, rate_b, sr)
        set_cursor(str(row["B_path"]), entry_t + b_heard * rate_b)
        record_seg("trans_b", row["B_path"], b_title, entry_t,
                   entry_t + b_heard * rate_b, b_heard, rate_b)

        precue_applied = False
        if _should_apply_precue(eff_pre):
            duck_db  = float(PRECUE_CFG["duck_db"])
            ramp_sec = float(PRECUE_CFG["duck_ramp_sec"])
            if eff_pre >= ramp_sec + 0.1:
                a_seg = _apply_precue_duck(a_seg, duck_db, ramp_sec, eff_pre, sr)
                precue_applied = True
                log(f"  [precue] step {i+1}: duck {duck_db:.1f}dB  eff_pre={eff_pre:.1f}s")

        trans = crossfade_v615(style, a_seg, b_seg, fade_sec, sr, profile)
        add_piece(trans.astype(np.float32), "gap")

        clamped = a_start > ideal_a_start + 0.1
        style_diag.append({
            "step": i+1, "seed": ANCHOR_SEED,
            "A_title": a_title[:30], "B_title": b_title[:30],
            "exit_t": round(exit_t, 2), "entry_t": round(entry_t, 2),
            "cursor_a_before": round(cursor_a, 3),
            "eff_pre_roll": round(eff_pre, 2),
            "chosen_style": style, "style_original": style_orig,
            "vocal_risk": vocal_risk, "vocal_downgraded": vocal_dg,
            "harmonic_ratio_a": round(hr_a, 4),
            "fade_sec_used": round(fade_sec, 2),
            "score2": round(score2, 4),
            "cursor_clamped": clamped,
            "precue_applied": precue_applied,
            "drop_applied":   struct_diag[i]["drop_applied"],
            "outro_applied":  struct_diag[i]["outro_applied"],
        })
        log_rows.append({
            "kind": "transition", "step": i+1,
            "A_title": a_title, "B_title": b_title,
            "style": style, "fade_sec": round(fade_sec, 2),
            "eff_pre_roll": round(eff_pre, 2), "precue_applied": precue_applied,
            "drop_applied": struct_diag[i]["drop_applied"],
            "heard_sec": round(trans.shape[1] / sr, 2),
        })

        # Body
        if i < n_steps - 1:
            nrow = route_df.iloc[i + 1].to_dict()
            if str(row["B_path"]) == str(nrow["A_path"]):
                body_start = get_cursor(str(row["B_path"]))
                body_end   = float(nrow["exit_t"]) - pre_rolls[i + 1] * rate_b
                if body_end - body_start > 1.0:
                    body = _read_interval(row["B_path"], body_start, body_end, rate_b, sr)
                    if body.shape[1] > 0:
                        body_h = body.shape[1] / sr
                        set_last_join("ola")
                        add_piece(body, "ola")
                        log_rows.append({"kind": "body", "track": b_title,
                                         "heard_sec": round(body_h, 2)})
                        record_seg("body", row["B_path"], b_title,
                                   body_start, body_end, body_h, rate_b)
                        set_cursor(str(row["B_path"]), body_end)
                else:
                    log(f"  [no-body] step {i+1} body_end={body_end:.1f} "
                        f"body_start={body_start:.1f}")

    # Outro
    rl = route_df.iloc[-1].to_dict()
    rate_last   = float(rate_map[str(rl["B_path"])])
    outro_start = get_cursor(str(rl["B_path"]))
    outro = _read_exact(rl["B_path"], outro_start, 15.0, rate_last, sr)
    if outro.shape[1] > 0:
        add_piece(outro, "gap")
        log_rows.append({"kind": "outro", "track": Path(str(rl["B_path"])).name,
                         "heard_sec": round(outro.shape[1] / sr, 2)})
        record_seg("outro", rl["B_path"], Path(str(rl["B_path"])).name,
                   outro_start, outro_start + 15.0 * rate_last,
                   outro.shape[1] / sr, rate_last)

    # Assemble
    result = pieces[0]["audio"]
    for k in range(1, len(pieces)):
        audio_k = pieces[k]["audio"]
        join    = pieces[k - 1]["join_after"]
        if join == "ola":
            result = _ola_join(result, audio_k, n_ola)
        elif join == "gap":
            result = np.concatenate([result, gap, audio_k], axis=1)
        else:
            result = np.concatenate([result, audio_k], axis=1)

    peak = float(np.max(np.abs(result)) + 1e-9)
    mix  = (result * (target_peak / peak)).astype(np.float32)
    sf.write(out_wav, mix.T, sr)
    wav_mb  = out_wav.stat().st_size / 1024 / 1024
    dur_sec = mix.shape[1] / sr

    # Continuity check
    cs_df   = pd.DataFrame(cont_segs) if cont_segs else pd.DataFrame()
    n_rw    = int((cs_df["rewind_sec"] > 0.05).sum()) if not cs_df.empty else -1
    cont_ok = (n_rw == 0)

    log_df   = pd.DataFrame(log_rows)
    n_body   = int((log_df["kind"] == "body").sum()) if "kind" in log_df.columns else 0
    n_precue = sum(1 for sd in style_diag if sd.get("precue_applied"))
    n_vdg    = sum(1 for sd in style_diag if sd.get("vocal_downgraded"))

    log(f"  WAV: {wav_mb:.1f} MB, ~{dur_sec:.0f}s  body:{n_body}  "
        f"precue:{n_precue}/{n_steps}  cont:{'PASS' if cont_ok else 'FAIL'}")

    # Save CSVs
    pd.DataFrame(struct_diag).to_csv(
        OUT_TABLES / f"{PREFIX}_struct_diag.csv", index=False, encoding="utf-8")
    pd.DataFrame(style_diag).to_csv(
        OUT_TABLES / f"{PREFIX}_style_diag.csv", index=False, encoding="utf-8")
    pd.DataFrame(dwell_diag).to_csv(
        OUT_TABLES / f"{PREFIX}_dwell.csv", index=False, encoding="utf-8")
    route_df.to_csv(OUT_TABLES / f"{PREFIX}_route_adjusted.csv",
                    index=False, encoding="utf-8")
    if not cs_df.empty:
        cs_df.to_csv(OUT_TABLES / f"{PREFIX}_continuity.csv",
                     index=False, encoding="utf-8")

    return {
        "n_steps": n_steps, "n_drop": n_drop, "n_outro": n_outro,
        "dwell_pass": f"{n_dwell_pass}/{len(dwell_diag)}",
        "too_short": n_too_short, "cont_ok": cont_ok,
        "n_precue": n_precue, "n_vdg": n_vdg,
        "dur_sec": dur_sec, "wav_mb": wav_mb,
        "struct_diag": struct_diag, "style_diag": style_diag,
        "out_wav": str(out_wav),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    log("=" * 60)
    log(f"structure_aware_transitions  seed={ANCHOR_SEED}")
    log("=" * 60)

    if not STRUCT_MAP_CSV.exists():
        log(f"ERROR: {STRUCT_MAP_CSV} not found — run run_segment_structure_analysis.py first")
        sys.exit(1)

    struct_map = load_structure_map(STRUCT_MAP_CSV)
    log(f"  loaded structure map: {len(struct_map)} tracks")

    # Load bundle
    log("  loading registry bundle …")
    cfg = RegistryBootstrapConfig(
        cache_dir_relative=Path("data") / "registry" / "selfmade_v2_cache",
        out_dir_relative=Path("data") / "registry" / "selfmade_v2_outputs",
        prefer_self_made=True, self_made_only=True,
        self_made_index_path=SELF_MADE_INDEX,
        selfmade_genres=[], limit_tracks=LIMIT_TRACKS, reuse_cache=True,
    )
    analysis_cfg = dj.AnalysisConfig(
        sr_analysis=22050, max_sec_analysis=MAX_SEC_ANALYSIS,
        fade_sec=8.0, candidate_window_sec=48.0, local_context_sec=6.0,
    )
    render_cfg_main = dj.RenderConfig(
        sr=44100, pre_roll_sec=PRE_ROLL_DEFAULT, post_roll_sec=POST_ROLL_DEFAULT,
        fade_sec=4.0, target_peak=0.98,
    )
    bundle = load_registry_bundle(
        dj=dj, dje=dje, project_dir=PROJECT_ROOT,
        analysis_cfg=analysis_cfg, bootstrap_cfg=cfg,
    )
    log(f"  bundle: {len(bundle.ok_df)} tracks ok")

    render_cfg_main = bundle.render_cfg
    result = render_structure_aware(bundle, struct_map, render_cfg_main)

    # ── Write report ──────────────────────────────────────────────────────
    n_steps  = result["n_steps"]
    n_drop   = result["n_drop"]
    n_outro  = result["n_outro"]
    dur_sec  = result["dur_sec"]
    dur_delta = dur_sec - V615_DURATION

    rpt_path = OUT_REPORTS / f"{PREFIX}_report.md"
    with open(rpt_path, "w", encoding="utf-8") as f:
        f.write(f"# Structure-Aware Transitions Report\n\n")
        f.write(f"**Дата:** 2026-03-28\n")
        f.write(f"**Seed:** {ANCHOR_SEED}\n")
        f.write(f"**Вариант:** {VARIANT_NAME}\n\n")
        f.write("---\n\n")

        f.write("## Итоговые метрики\n\n")
        f.write("| метрика | structure_aware | v6.15 seed54 | delta |\n")
        f.write("|---------|-----------------|--------------|-------|\n")
        f.write(f"| drop entry improvements | **{n_drop}/{n_steps}** | — | — |\n")
        f.write(f"| outro exit improvements | **{n_outro}/{n_steps}** | — | — |\n")
        f.write(f"| precue applied | {result['n_precue']}/{n_steps} | 7/7 | — |\n")
        f.write(f"| dwell pass | {result['dwell_pass']} | 6/6 | — |\n")
        f.write(f"| too_short_bridge | {result['too_short']} | 0 | — |\n")
        f.write(f"| continuity | {'PASS' if result['cont_ok'] else 'FAIL'} | PASS | — |\n")
        f.write(f"| WAV duration | {dur_sec:.0f}s | {V615_DURATION:.0f}s "
                f"| {dur_delta:+.0f}s |\n")
        f.write(f"| WAV size | {result['wav_mb']:.1f} MB | 49.0 MB | — |\n\n")

        f.write("## Per-step structure adjustments\n\n")
        f.write("| step | A_title | B_title | entry_orig | entry_new | drop_applied"
                " | exit_orig | exit_new | outro_applied | skip_reason |\n")
        f.write("|------|---------|---------|------------|-----------|-------------|"
                "-----------|----------|---------------|-------------|\n")
        for r in result["struct_diag"]:
            skip = r["skip_reason"] or "—"
            f.write(f"| {r['step']} | {r['A_title'][:25]} | {r['B_title'][:25]} "
                    f"| {r['entry_t_orig']:.1f} | {r['entry_t_new']:.1f} "
                    f"| {'✓' if r['drop_applied'] else '✗'} "
                    f"| {r['exit_t_orig']:.1f} | {r['exit_t_new']:.1f} "
                    f"| {'✓' if r['outro_applied'] else '✗'} "
                    f"| {skip} |\n")
        f.write("\n")

        f.write("## Анализ\n\n")

        f.write("### Drop-based entries\n\n")
        f.write(f"Применено: **{n_drop}/{n_steps}** переходов.\n\n")
        skipped = [r for r in result["struct_diag"]
                   if not r["drop_applied"] and r["drop_sec"] is not None
                   and r["drop_sec"] > r["entry_t_orig"] + DROP_AHEAD_MIN_SEC]
        if skipped:
            f.write("Пропущено из-за safety check (bridge constraint):\n")
            for r in skipped:
                f.write(f"- step {r['step']}: {r['B_title'][:35]} — {r['skip_reason']}\n")
            f.write("\n")

        f.write("### Outro-based exits\n\n")
        f.write(f"Применено: **{n_outro}/{n_steps}** переходов.\n\n")
        f.write("Все outro_start_sec в корпусе seed=54 приходятся на вторую половину\n"
                "треков, тогда как routing exit_t — на первую треть. Условие\n"
                "`outro_start_sec < exit_t - 3` не выполняется ни разу.\n\n")

        f.write("### Влияние на длительность\n\n")
        f.write(f"WAV стал короче на **{-dur_delta:.0f}s** ({V615_DURATION:.0f}s → {dur_sec:.0f}s).\n\n")
        f.write("Причина: drop-entry сдвигает entry_t вперёд, сокращая body-секцию\n"
                "(body_end фиксирован routing-ом, body_start = cursor_B после xfade "
                "= entry_t_new + post_roll + fade).\n\n")

        f.write("---\n\n*Сгенерировано автоматически.*\n")

    log(f"  Report: {rpt_path}")

    # ── Runtime log ───────────────────────────────────────────────────────
    log_path = OUT_REPORTS / f"{PREFIX}_runtime_log.md"
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"# {PREFIX} runtime log\n\n```\n")
        f.write("\n".join(LOG))
        f.write("\n```\n")

    log("=" * 60)
    log(f"DONE  drop={n_drop}/{n_steps}  outro={n_outro}/{n_steps}  "
        f"dur={dur_sec:.0f}s  cont={'PASS' if result['cont_ok'] else 'FAIL'}")
    log("=" * 60)


if __name__ == "__main__":
    main()
