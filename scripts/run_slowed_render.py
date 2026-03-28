"""
run_slowed_render.py
====================
Slowed-mode renders for seed=54 — three SLOWED_FACTOR variants.

Variants:
  slowed_090  SLOWED_FACTOR=0.90  (~10% slower, -1.8 semitones)
  slowed_085  SLOWED_FACTOR=0.85  (~15% slower, -2.5 semitones)
  slowed_075  SLOWED_FACTOR=0.75  (~25% slower, -4.5 semitones)

Implementation: after compute_route_rates(), every rate_map value is
multiplied by SLOWED_FACTOR.  _read_exact() passes this smaller rate
to time_stretch_best_effort() → audio is stretched slower + pitch drops.

Expected durations: 090->~323s  085->~342s  075->~388s  (vs original 291s)

Comparison figure: outputs/figures/slowed_comparison_seed54.png
  3 rows: original / slowed_090 / slowed_085
  each row: energy arc (left) + BPM-per-step bar (right)

PREFIX = "selfmade_slowed"
"""
from __future__ import annotations

import sys, shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "scripts"))
sys.path.insert(0, str(_ROOT))

import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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
from dj_effects_engine import (
    choose_effect, apply_effect_to_transition, EFFECT_POSITION_MAP,
)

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

DROP_AHEAD_MIN_SEC = 5.0
DROP_MIN_DUR_SLACK = 1.0

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
STRUCT_MAP_CSV  = PROJECT_ROOT / "outputs" / "tables" / "track_structure_map.csv"
PREFIX          = "selfmade_slowed"
ORIGINAL_DUR    = 291.0

SLOWED_VARIANTS = [
    ("090", 0.90),
    ("085", 0.85),
    ("075", 0.75),
]

OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
OUT_FIGURES = PROJECT_ROOT / "outputs" / "figures"
for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS, OUT_FIGURES]:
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
# Structure map
# ---------------------------------------------------------------------------
def load_structure_map(csv_path: Path) -> Dict[str, dict]:
    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    result: Dict[str, dict] = {}
    for _, row in df.iterrows():
        fn = str(row["filename"])
        result[fn] = {
            "drop_sec":     float(row["drop_sec"]),
            "duration_sec": float(row["duration_sec"]),
        }
    return result


# ---------------------------------------------------------------------------
# DSP helpers (identical to run_render_with_effects.py)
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
        return {"transition_type": "cut", "fade_sec": 0.25, "reason": "energy_jump",
                "vocal_risk": vocal_risk}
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
    La = a_seg.shape[1]; n = min(n_fade, La, b_seg.shape[1])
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
    t_swap    = np.clip((t - swap_pt) / max(1.0 - swap_pt, 1e-6), 0.0, 1.0)
    swap_exit = np.cos(t_swap * np.pi / 2).astype(np.float32)
    a_bass_c  = np.where(t < swap_pt, pre_duck_env, pre_duck_env * swap_exit)
    b_bass_c  = np.sin(t_swap * np.pi / 2)
    cross = (a_hi[:, La-n:] * a_hi_c[None, :] + a_lo[:, La-n:] * a_bass_c[None, :] +
             b_hi[:, :n]    * b_hi_c[None, :] + b_lo[:, :n]    * b_bass_c[None, :])
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def choose_style_v615(row, policy, route_mode, eff_pre, profile, vocal_risk=False):
    stretch_dev = abs(float(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6))))
    key_dist    = float(row.get("key_distance", 1.0))
    energy_jump = float(row.get("energy_jump", 0.0))
    score2      = float(row.get("score2", 0.0))
    min_blend   = float(profile["single_phrase_min_eff_pre"])
    if eff_pre < 0.3:                                                      base = "phrase_fade"
    elif key_dist == 0.0 and energy_jump > 0.10:                           base = "bass_swap"
    elif stretch_dev > 0.12:                                               base = "filter_fade"
    elif score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_blend:
                                                                           base = "single_phrase_blend"
    else:                                                                   base = "phrase_fade"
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


def _should_apply_precue(eff_pre):  return eff_pre >= 2.0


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
# Slowed render
# ---------------------------------------------------------------------------
def render_slowed(bundle, struct_map, render_cfg_main,
                  factor_tag: str, slowed_factor: float) -> dict:
    log(f"\n  === slowed_{factor_tag}  factor={slowed_factor}  seed={ANCHOR_SEED} ===")

    anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
    try:
        log(f"  anchor: [{anchor.genre}] {anchor.title}")
    except UnicodeEncodeError:
        log(f"  anchor: seed={ANCHOR_SEED}")

    artifacts  = run_selected_anchor_baseline(
        dj=dj, dje=dje, djc=djc, bundle=bundle, anchor=anchor, djm=djm,
        n_tracks=N_ROUTE_TRACKS, topn=TOPN, min_keep=MIN_KEEP,
        retrieval_k=RETRIEVAL_K,
    )
    route_df   = artifacts.route_df
    route_mode = artifacts.route_mode
    n_steps    = len(route_df)
    log(f"  route: {n_steps} steps  mode={route_mode}")

    policies = [choose_transition_policy_musical(
        row.to_dict(), route_mode=route_mode,
        analyses=bundle.analyses) for _, row in route_df.iterrows()]

    rates_df = djc.compute_route_rates(route_df)
    # ── KEY: apply slowed factor to every playback rate ──────────────────────
    rate_map_orig = dict(zip(rates_df["path"].astype(str),
                             rates_df["playback_rate"].astype(float)))
    rate_map = {k: v * slowed_factor for k, v in rate_map_orig.items()}

    pre_rolls, post_rolls, dwell_diag = dwell_analysis(route_df, policies, rate_map)
    n_dwell_pass = sum(1 for d in dwell_diag if d["dwell_pass"])
    n_too_short  = sum(1 for d in dwell_diag if d["too_short_bridge"])
    log(f"  dwell: {n_dwell_pass}/{len(dwell_diag)}  too_short:{n_too_short}")

    # BPM tracking
    bpm_a_list = [float(route_df.iloc[i].get("bpm_a", 128.0)) for i in range(n_steps)]
    bpm_b_list = [float(route_df.iloc[i].get("bpm_b", 128.0)) for i in range(n_steps)]
    all_bpms_orig = bpm_a_list + [bpm_b_list[-1]]
    avg_bpm_orig  = float(np.mean(all_bpms_orig))
    avg_bpm_slow  = avg_bpm_orig * slowed_factor

    profile     = EXPRESSIVE_PROFILE
    out_wav     = OUT_RENDERS / f"{PREFIX}_{factor_tag}_seed{ANCHOR_SEED}.wav"
    sr          = int(render_cfg_main.sr)
    target_peak = float(getattr(render_cfg_main, "target_peak", 0.98))
    n_ola       = int(round(OLA_STITCH_SEC * sr))
    gap         = np.zeros((2, int(round(0.02 * sr))), dtype=np.float32)

    fade_delta_map = {
        "phrase_fade":          float(profile["fade_delta_phrase"]),
        "filter_fade":          float(profile["fade_delta_filter"]),
        "bass_swap":            float(profile["fade_delta_bass"]),
        "single_phrase_blend":  float(profile["fade_delta_blend"]),
    }
    fade_max_map = {
        "phrase_fade":          float(profile["fade_max_phrase"]),
        "filter_fade":          float(profile["fade_max_filter"]),
        "bass_swap":            float(profile["fade_max_bass"]),
        "single_phrase_blend":  float(profile["fade_max_blend"]),
    }

    cursors: Dict[str, float] = {}
    def get_cursor(p):    return cursors.get(str(p), 0.0)
    def set_cursor(p, v): cursors[str(p)] = max(cursors.get(str(p), 0.0), v)

    pieces:     List[dict] = []
    log_rows:   List[dict] = []
    style_diag: List[dict] = []
    cont_segs:  List[dict] = []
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
            "monotonic_ok": mono_ok, "rewind_sec": round(overlap, 3),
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

    n_effects_applied = 0
    n_drop_applied    = 0
    for i in range(n_steps):
        row     = route_df.iloc[i].to_dict()
        rate_a  = float(rate_map[str(row["A_path"])])
        rate_b  = float(rate_map[str(row["B_path"])])
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])
        score2  = float(row.get("score2", 0.0))
        bpm_a   = float(row.get("bpm_a", 128.0))
        bpm_b   = float(row.get("bpm_b", 128.0))
        bpm_diff     = abs(bpm_a - bpm_b)
        energy_jump  = float(row.get("energy_jump", 0.0))
        a_title = Path(str(row["A_path"])).name
        b_title = Path(str(row["B_path"])).name

        hr_a       = float(bundle.analyses.get(str(row["A_path"]), {})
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

        base_fade = float(policies[i]["fade_sec"])
        fade_sec  = min(base_fade + fade_delta_map.get(style, 0.0),
                        fade_max_map.get(style, 9.0))

        a_heard = eff_pre + fade_sec
        a_seg   = _read_exact(row["A_path"], a_start, a_heard, rate_a, sr)
        set_cursor(str(row["A_path"]), a_start + a_heard * rate_a)
        record_seg("trans_a", row["A_path"], a_title, a_start,
                   a_start + a_heard * rate_a, a_heard, rate_a)

        # v2 drop-based b_seg read
        b_heard      = post_i + fade_sec
        b_name       = Path(str(row["B_path"])).name
        b_info       = struct_map.get(b_name, {})
        b_read_from  = entry_t
        drop_applied = False
        if b_info:
            drop_sec = float(b_info["drop_sec"])
            dur_b    = float(b_info["duration_sec"])
            if (drop_sec > entry_t + DROP_AHEAD_MIN_SEC and
                    drop_sec + b_heard / rate_b < dur_b - DROP_MIN_DUR_SLACK):
                b_read_from  = drop_sec
                drop_applied = True
                n_drop_applied += 1

        b_seg = _read_exact(row["B_path"], b_read_from, b_heard, rate_b, sr)
        set_cursor(str(row["B_path"]), entry_t + b_heard * rate_b)
        record_seg("trans_b", row["B_path"], b_title,
                   entry_t, entry_t + b_heard * rate_b, b_heard, rate_b)

        # Pre-cue duck
        precue_applied = False
        if _should_apply_precue(eff_pre):
            ramp_sec = float(PRECUE_CFG["duck_ramp_sec"])
            duck_db  = float(PRECUE_CFG["duck_db"])
            if eff_pre >= ramp_sec + 0.1:
                a_seg = _apply_precue_duck(a_seg, duck_db, ramp_sec, eff_pre, sr)
                precue_applied = True

        # DJ effect
        effect_type    = choose_effect(energy_jump, score2, bpm_diff, style, step_index=i)
        effect_applied = False
        if effect_type:
            position = EFFECT_POSITION_MAP.get(effect_type, "between")
            try:
                a_seg, b_seg = apply_effect_to_transition(
                    a_seg, b_seg, effect_type, sr, position)
                effect_applied = True
                n_effects_applied += 1
            except Exception as exc:
                log(f"  [effect ERR] step {i+1}: {exc}")

        trans = crossfade_v615(style, a_seg, b_seg, fade_sec, sr, profile)
        add_piece(trans.astype(np.float32), "gap")

        style_diag.append({
            "step": i+1, "factor_tag": factor_tag,
            "A_title": a_title[:30], "B_title": b_title[:30],
            "bpm_a": round(bpm_a, 1), "bpm_b": round(bpm_b, 1),
            "bpm_a_slow": round(bpm_a * slowed_factor, 1),
            "bpm_b_slow": round(bpm_b * slowed_factor, 1),
            "energy_jump": round(energy_jump, 4), "score2": round(score2, 4),
            "effect_type": effect_type or "", "effect_applied": effect_applied,
            "drop_applied": drop_applied, "precue_applied": precue_applied,
        })
        log_rows.append({
            "kind": "transition", "step": i+1,
            "A_title": a_title, "B_title": b_title,
            "style": style, "fade_sec": round(fade_sec, 2),
            "eff_pre_roll": round(eff_pre, 2),
            "drop_applied": drop_applied,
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

    # Outro
    rl        = route_df.iloc[-1].to_dict()
    rate_last = float(rate_map[str(rl["B_path"])])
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
    result_audio = pieces[0]["audio"]
    for k in range(1, len(pieces)):
        audio_k = pieces[k]["audio"]
        join    = pieces[k - 1]["join_after"]
        if join == "ola":
            result_audio = _ola_join(result_audio, audio_k, n_ola)
        elif join == "gap":
            result_audio = np.concatenate([result_audio, gap, audio_k], axis=1)
        else:
            result_audio = np.concatenate([result_audio, audio_k], axis=1)

    peak = float(np.max(np.abs(result_audio)) + 1e-9)
    mix  = (result_audio * (target_peak / peak)).astype(np.float32)
    sf.write(out_wav, mix.T, sr)
    wav_mb  = out_wav.stat().st_size / 1024 / 1024
    dur_sec = mix.shape[1] / sr

    cs_df   = pd.DataFrame(cont_segs) if cont_segs else pd.DataFrame()
    n_rw    = int((cs_df["rewind_sec"] > 0.05).sum()) if not cs_df.empty else -1
    cont_ok = (n_rw == 0)

    n_precue = sum(1 for sd in style_diag if sd.get("precue_applied"))

    log(f"  WAV: {wav_mb:.1f} MB  dur={dur_sec:.0f}s  "
        f"effects:{n_effects_applied}/{n_steps}  drop:{n_drop_applied}/{n_steps}  "
        f"precue:{n_precue}/{n_steps}  cont:{'PASS' if cont_ok else 'FAIL'}")

    # Save CSVs
    pd.DataFrame(style_diag).to_csv(
        OUT_TABLES / f"{PREFIX}_{factor_tag}_style_diag.csv",
        index=False, encoding="utf-8")
    if not cs_df.empty:
        cs_df.to_csv(
            OUT_TABLES / f"{PREFIX}_{factor_tag}_continuity.csv",
            index=False, encoding="utf-8")

    return {
        "factor_tag": factor_tag, "slowed_factor": slowed_factor,
        "n_steps": n_steps, "n_effects": n_effects_applied,
        "n_drop": n_drop_applied, "n_precue": n_precue,
        "cont_ok": cont_ok, "dur_sec": dur_sec, "wav_mb": wav_mb,
        "avg_bpm_orig": avg_bpm_orig, "avg_bpm_slow": avg_bpm_slow,
        "style_diag": style_diag,
        "out_wav": str(out_wav),
        "route_df": route_df,
    }


# ---------------------------------------------------------------------------
# Comparison figure
# ---------------------------------------------------------------------------
def make_comparison_figure(results_map: dict) -> None:
    """
    results_map keys: "090", "085"
    Each entry has route_df, style_diag, avg_bpm_orig/slow, dur_sec
    """
    ORIG_STYLE_CSV = (OUT_TABLES /
                      "selfmade_transition_effects_style_diag.csv")

    # Load original style diag for BPMs
    orig_bpms_a = [128.0] * 7  # fallback
    orig_energy = [0.0]  * 8
    orig_dur    = ORIGINAL_DUR
    if ORIG_STYLE_CSV.exists():
        odf = pd.read_csv(ORIG_STYLE_CSV, encoding="utf-8")
        orig_bpms_a = list(odf["bpm_a"].astype(float))
        orig_energy  = ([0.5] * (len(orig_bpms_a) + 1))  # placeholder

    # 3 rows: original / 090 / 085
    row_specs = [
        ("original", None, "#2471A3", orig_dur, orig_bpms_a,
         [b * 1.0 for b in orig_bpms_a]),
        ("slowed_090", "090", "#E67E22", None, None, None),
        ("slowed_085", "085", "#8E44AD", None, None, None),
    ]
    for idx in range(1, len(row_specs)):
        tag = row_specs[idx][1]
        if tag in results_map:
            r = results_map[tag]
            bpms_a_orig = [float(sd["bpm_a"]) for sd in r["style_diag"]]
            bpms_a_slow = [float(sd["bpm_a_slow"]) for sd in r["style_diag"]]
            row_specs[idx] = (row_specs[idx][0], tag, row_specs[idx][2],
                              r["dur_sec"], bpms_a_orig, bpms_a_slow)

    fig, axes = plt.subplots(3, 2, figsize=(14, 10))
    fig.patch.set_facecolor("white")

    for row_i, (label, tag, color, dur_sec, bpms_orig, bpms_slow) in enumerate(row_specs):
        ax_arc = axes[row_i, 0]
        ax_bpm = axes[row_i, 1]

        # Energy arc: simple step line from route energies
        if tag in results_map if tag else True:
            rdf = None
            if tag and tag in results_map:
                rdf = results_map[tag]["route_df"]
            elif tag is None:
                # Try to load original route CSV
                orig_route = (OUT_TABLES /
                              "selfmade_transition_v6_15_seed54_route.csv")
                if orig_route.exists():
                    rdf = pd.read_csv(orig_route, encoding="utf-8-sig")

            if rdf is not None:
                energies = ([float(rdf.iloc[0]["A_energy"])] +
                            [float(rdf.iloc[i]["B_energy"])
                             for i in range(len(rdf))])
                n_tr = len(rdf)
                # Estimate time positions uniformly across dur_sec
                t_dur = dur_sec if dur_sec else ORIGINAL_DUR
                t_pos = np.linspace(0, t_dur, len(energies))
                ax_arc.fill_between(t_pos, 0, energies, alpha=0.20, color=color)
                ax_arc.plot(t_pos, energies, color=color, linewidth=2.0)
                ax_arc.set_xlim(0, t_dur + 5)
                e_max = max(energies) if energies else 1.0
                ax_arc.set_ylim(0, e_max * 1.35)
                # Transition markers
                for ti in np.linspace(0, t_dur, n_tr + 2)[1:-1]:
                    ax_arc.axvline(x=ti, color=color, linewidth=1.0,
                                   alpha=0.5, linestyle="--")
                ax_arc.set_xlabel("Mix time (s)", fontsize=8)
                ax_arc.set_ylabel("Energy", fontsize=8)
            else:
                ax_arc.text(0.5, 0.5, "no data", ha="center", va="center",
                            transform=ax_arc.transAxes)

        ax_arc.set_title(f"{label}  ({dur_sec:.0f}s)" if dur_sec else label,
                         fontsize=9, fontweight="bold", color=color)
        ax_arc.spines["top"].set_visible(False)
        ax_arc.spines["right"].set_visible(False)
        ax_arc.grid(axis="x", alpha=0.2, linestyle=":")

        # BPM bars: original vs slowed per step
        if bpms_orig:
            x = np.arange(len(bpms_orig))
            bw = 0.35
            ax_bpm.bar(x - bw / 2, bpms_orig, width=bw, label="BPM orig",
                       color=color, alpha=0.55)
            ax_bpm.bar(x + bw / 2, bpms_slow,  width=bw, label="BPM slowed",
                       color=color, alpha=0.90)
            ax_bpm.set_xticks(x)
            ax_bpm.set_xticklabels([f"A{i+1}" for i in range(len(bpms_orig))],
                                   fontsize=7)
            ax_bpm.set_ylabel("BPM", fontsize=8)
            ax_bpm.legend(fontsize=7, loc="upper right")
        ax_bpm.set_title(f"{label} BPM", fontsize=9, fontweight="bold", color=color)
        ax_bpm.spines["top"].set_visible(False)
        ax_bpm.spines["right"].set_visible(False)
        ax_bpm.grid(axis="y", alpha=0.2, linestyle=":")

    fig.suptitle(
        "Slowed Comparison — seed=54\n"
        "original vs slowed_090 (x0.90) vs slowed_085 (x0.85)",
        fontsize=12, fontweight="bold", y=1.01)
    plt.tight_layout()

    out_fig = OUT_FIGURES / "slowed_comparison_seed54.png"
    fig.savefig(out_fig, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    log(f"  Figure saved: {out_fig.name}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    log("=" * 60)
    log(f"run_slowed_render  seed={ANCHOR_SEED}  variants: 090/085/075")
    log("=" * 60)

    struct_map = load_structure_map(STRUCT_MAP_CSV)
    log(f"  struct map: {len(struct_map)} tracks")
    log(f"  ffmpeg: {bool(shutil.which('ffmpeg'))}")

    log("  loading bundle ...")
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

    all_results = {}
    summary_rows = []

    for factor_tag, slowed_factor in SLOWED_VARIANTS:
        res = render_slowed(bundle, struct_map, render_cfg_main,
                            factor_tag, slowed_factor)
        all_results[factor_tag] = res
        semitones = 12.0 * np.log2(slowed_factor)
        summary_rows.append({
            "variant":      f"slowed_{factor_tag}",
            "factor":       slowed_factor,
            "semitones":    round(semitones, 2),
            "dur_sec":      round(res["dur_sec"], 1),
            "dur_delta":    round(res["dur_sec"] - ORIGINAL_DUR, 1),
            "avg_bpm_orig": round(res["avg_bpm_orig"], 1),
            "avg_bpm_slow": round(res["avg_bpm_slow"], 1),
            "effects":      f"{res['n_effects']}/{res['n_steps']}",
            "drop":         f"{res['n_drop']}/{res['n_steps']}",
            "precue":       f"{res['n_precue']}/{res['n_steps']}",
            "cont":         "PASS" if res["cont_ok"] else "FAIL",
            "wav_mb":       round(res["wav_mb"], 1),
            "out_wav":      Path(res["out_wav"]).name,
        })

    # Summary CSV
    summary_df = pd.DataFrame(summary_rows)
    summary_csv = OUT_TABLES / f"{PREFIX}_summary_seed{ANCHOR_SEED}.csv"
    summary_df.to_csv(summary_csv, index=False, encoding="utf-8")
    log(f"  Summary CSV: {summary_csv.name}")

    # Comparison figure (original + 090 + 085)
    make_comparison_figure({k: all_results[k] for k in ["090", "085"]
                            if k in all_results})

    # Report
    rpt_path = OUT_REPORTS / f"{PREFIX}_report_seed{ANCHOR_SEED}.md"
    with open(rpt_path, "w", encoding="utf-8") as f:
        f.write("# Slowed Render Report — seed=54\n\n")
        f.write(f"**Date:** 2026-03-28\n")
        f.write(f"**Original duration:** {ORIGINAL_DUR:.0f}s\n\n---\n\n")
        f.write("## Summary\n\n")
        f.write("| variant | factor | semitones | dur_sec | delta | "
                "avg_bpm_orig | avg_bpm_slow | effects | cont | WAV |\n")
        f.write("|---------|--------|-----------|---------|-------|"
                "-------------|-------------|---------|------|-----|\n")
        for r in summary_rows:
            f.write(
                f"| {r['variant']} | {r['factor']} | {r['semitones']:+.1f} | "
                f"**{r['dur_sec']:.0f}s** | {r['dur_delta']:+.0f}s | "
                f"{r['avg_bpm_orig']:.1f} | {r['avg_bpm_slow']:.1f} | "
                f"{r['effects']} | {r['cont']} | `{r['out_wav']}` |\n"
            )
        f.write("\n## Subjectief advies\n\n")
        f.write("- **slowed_090** (x0.90, -1.8st): минимальный эффект, "
                "сохраняет энергию переходов.\n")
        f.write("- **slowed_085** (x0.85, -2.5st): канонический жанр "
                "slowed+reverb — оптимальный баланс.\n")
        f.write("- **slowed_075** (x0.75, -4.5st): экстремальное замедление, "
                "атмосферный эффект, теряется ритм.\n\n")
        f.write("---\n\n*Сгенерировано автоматически.*\n")
    log(f"  Report: {rpt_path.name}")

    # Final summary
    log("=" * 60)
    log("SLOWED RENDER COMPLETE")
    for r in summary_rows:
        log(f"  {r['variant']}  dur={r['dur_sec']:.0f}s (+{r['dur_delta']:.0f}s)  "
            f"BPM {r['avg_bpm_orig']:.0f}->{r['avg_bpm_slow']:.0f}  "
            f"cont={r['cont']}  {r['wav_mb']:.1f}MB")
    log("=" * 60)


if __name__ == "__main__":
    main()
