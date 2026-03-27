"""
run_selfmade_transition_v6_12_fade_trim.py

v6.12 — fade_trim experiment.

Наблюдение (v6.11): steps 2 и 3 имеют eff_pre=1.0s — dwell-constrained.
Precue не применяется (eff_pre < 2.0s).

Гипотеза: для constrained шагов уменьшение fade_sec освобождает eff_pre.
Trim rule: if eff_pre < 2.0s AND fade_sec > 4.0s => fade_sec = max(3.0, fade_sec - 1.0)

Рендерит 2 варианта:
  - baseline    (без trim, идентично v6.11)
  - fade_trimmed (с trim rule)

Наследует v6.11: seed=43, threshold=0.85, precue_subtle, dwell v6.6 fix, OLA, expressive profile.
PREFIX = "selfmade_transition_v6_12"
"""
from __future__ import annotations

import sys
import shutil
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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
LIMIT_TRACKS      = 60
MAX_SEC_ANALYSIS  = 90.0
ANCHOR_SEED       = 43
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
VOCAL_HR_THRESHOLD  = 0.85   # harmonic_ratio > threshold → vocal_risk (v6.11+)

# v6.12: fade trim experiment
TRIM_EFF_PRE_MAX  = 2.0   # trim applies when eff_pre < this
TRIM_FADE_MIN     = 4.0   # trim applies when fade_sec > this
TRIM_DELTA        = 1.0   # trim reduces fade_sec by this
TRIM_FADE_FLOOR   = 3.0   # trim floors fade_sec at this value

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v6_12"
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

PRECUE_CFG = {
    "duck_db":         -1.5,
    "duck_ramp_sec":   0.5,
    "apply_condition": "eff_pre_ge_2",
    "label":           "precue_subtle — fade_trim v6.12",
}

VARIANTS = {
    "baseline":     {"trim_fade": False},
    "fade_trimmed": {"trim_fade": True},
}

LOG: list = []
STATUS: dict = {}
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
# Policies
# ---------------------------------------------------------------------------
def choose_transition_policy_musical(row: dict, route_mode: str = "smooth",
                                     analyses: Optional[Dict] = None) -> dict:
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    vocal_risk  = False
    if analyses is not None:
        hr = analyses.get(str(row.get("A_path", "")), {}).get("harmonic_ratio", 0.4)
        vocal_risk = float(hr) > VOCAL_HR_THRESHOLD
    if stretch_dev > 0.12:
        fade = 3.0 if vocal_risk else 2.0
        return {"transition_type": "micro_xfade", "fade_sec": fade,
                "reason": "tempo_mismatch_12pct", "vocal_risk": vocal_risk}
    if route_mode in ("smooth", "rap", "chill"):
        if score2 >= 1.20 and key_d <= 2 and energy_jump < 0.07:
            fade = 8.0 if not vocal_risk else 6.0
            return {"transition_type": "long_xfade", "fade_sec": fade,
                    "reason": "high_score_smooth", "vocal_risk": vocal_risk}
        fade = 5.0 if not vocal_risk else 4.0
        return {"transition_type": "short_xfade", "fade_sec": fade,
                "reason": "default_smooth", "vocal_risk": vocal_risk}
    if energy_jump > 0.20:
        return {"transition_type": "cut", "fade_sec": 0.25,
                "reason": "extreme_energy_jump", "vocal_risk": vocal_risk}
    return {"transition_type": "short_xfade", "fade_sec": 3.0,
            "reason": "default_club", "vocal_risk": vocal_risk}


# ---------------------------------------------------------------------------
# Dwell analysis (v6.6 fix)
# ---------------------------------------------------------------------------
def dwell_analysis(
    route_df: pd.DataFrame,
    policies: List[dict],
    rate_map: Dict[str, float],
) -> Tuple[List[float], List[float], List[dict]]:
    n = len(route_df)
    pre_rolls  = [PRE_ROLL_DEFAULT]  * n
    post_rolls = [POST_ROLL_DEFAULT] * n
    dwell_diag: List[dict] = []

    for i in range(n - 1):
        row_i   = route_df.iloc[i].to_dict()
        row_ip1 = route_df.iloc[i + 1].to_dict()
        if str(row_i["B_path"]) != str(row_ip1["A_path"]):
            continue
        B_path      = str(row_i["B_path"])
        B_title     = Path(B_path).name
        entry_t     = float(row_i["entry_t"])
        next_exit_t = float(row_ip1["exit_t"])
        rate_b      = float(rate_map[B_path])
        fade_i      = float(policies[i]["fade_sec"])
        raw_dwell   = next_exit_t - entry_t

        too_short_bridge = raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_i) * rate_b

        def _bh(pr, pnr):
            bs = entry_t + (pr + fade_i) * rate_b
            be = next_exit_t - pnr * rate_b
            return max(0.0, (be - bs) / rate_b)

        body_default = _bh(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT)
        if body_default >= MIN_BODY_SEC:
            body_sec = body_default; dwell_pass = True
            bridge_only = False; reason = "ok_with_defaults"
            used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
        else:
            body_min = _bh(MIN_POST_ROLL, MIN_PRE_ROLL)
            if body_min <= 0.5:
                body_sec = body_min; dwell_pass = False
                bridge_only = True
                if too_short_bridge:
                    reason = f"too_short_bridge_raw_dwell={raw_dwell:.2f}s"
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                else:
                    reason = f"unavoidable_bridge_raw_dwell={raw_dwell:.2f}s"
                    used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
            else:
                desired_post = raw_dwell / rate_b - MIN_PRE_ROLL - fade_i - DESIRED_BODY_SEC
                desired_post = max(MIN_POST_ROLL, min(POST_ROLL_DEFAULT, desired_post))
                body_w = _bh(desired_post, MIN_PRE_ROLL)
                if body_w >= MIN_BODY_SEC:
                    used_post = desired_post; used_pre = MIN_PRE_ROLL
                    body_sec = body_w; dwell_pass = True
                    bridge_only = False
                    reason = f"adjusted_post={desired_post:.1f}s_pre={MIN_PRE_ROLL:.1f}s"
                else:
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                    body_sec = body_min; dwell_pass = body_sec >= MIN_BODY_SEC
                    bridge_only = body_sec < 1.0
                    reason = f"min_settings_body={body_sec:.1f}s"
            post_rolls[i]     = used_post
            pre_rolls[i + 1]  = used_pre

        body_min_check = _bh(MIN_POST_ROLL, MIN_PRE_ROLL)
        dwell_diag.append({
            "step": i+1, "track_title": B_title[:40], "track_path": B_path,
            "entry_t": round(entry_t, 3), "next_exit_t": round(next_exit_t, 3),
            "raw_dwell_sec": round(raw_dwell, 3),
            "body_sec_default": round(_bh(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT), 2),
            "body_sec": round(body_sec, 2),
            "post_roll_used": round(used_post, 2),
            "pre_roll_next_used": round(used_pre, 2),
            "bridge_only_track": bridge_only,
            "unavoidable": (body_min_check <= 0.5),
            "too_short_bridge": too_short_bridge,
            "min_dwell_target_sec": MIN_BODY_SEC,
            "dwell_pass": dwell_pass, "reason": reason,
        })
    return pre_rolls, post_rolls, dwell_diag


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------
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
    rate       = max(1e-4, float(rate))
    start_orig = max(0.0, float(start_orig))
    end_orig   = max(start_orig, float(end_orig))
    orig_dur   = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6: return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    return dj.time_stretch_best_effort(seg, rate=rate, sr=sr).astype(np.float32)


def _ola_join(seg_a, seg_b, n_ola):
    n = min(n_ola, seg_a.shape[1], seg_b.shape[1])
    if n <= 0: return np.concatenate([seg_a, seg_b], axis=1)
    t  = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    fo = np.cos(t); fi = np.sin(t)
    ov = seg_a[:, -n:] * fo[None, :] + seg_b[:, :n] * fi[None, :]
    return np.concatenate([seg_a[:, :-n], ov, seg_b[:, n:]], axis=1)


def _apply_hpf(audio, cutoff_hz, sr, order=2):
    if not SCIPY_AVAILABLE or cutoff_hz <= 10: return audio
    nyq = sr / 2.0
    fc  = float(np.clip(cutoff_hz / nyq, 1e-4, 0.9999))
    sos = butter(order, fc, btype="high", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


def _apply_lpf(audio, cutoff_hz, sr, order=2):
    if not SCIPY_AVAILABLE or cutoff_hz >= (sr / 2 - 10): return audio
    nyq = sr / 2.0
    fc  = float(np.clip(cutoff_hz / nyq, 1e-4, 0.9999))
    sos = butter(order, fc, btype="low", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


# ---------------------------------------------------------------------------
# DSP v2
# ---------------------------------------------------------------------------
def _phrase_fade_v2(a_seg, b_seg, n_fade, phrase_curve):
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0: return np.concatenate([a_seg, b_seg], axis=1)
    if phrase_curve == "asymmetric_gentle":       a_pow, b_pow = 0.7, 1.4
    elif phrase_curve == "asymmetric_expressive": a_pow, b_pow = 0.5, 1.8
    else:                                          a_pow, b_pow = 0.4, 2.5
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    fo = np.clip(np.cos(t * np.pi / 2), 0.0, 1.0) ** a_pow
    fi = np.clip(np.sin(t * np.pi / 2), 0.0, 1.0) ** b_pow
    cross = a_seg[:, La-n:] * fo[None, :] + b_seg[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def _filter_fade_v2(a_seg, b_seg, n_fade, sr, filter_curve):
    if not SCIPY_AVAILABLE:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)
    if filter_curve == "log_moderate":  hold_frac = 0.40
    elif filter_curve == "log_strong":  hold_frac = 0.60
    else:                               hold_frac = 0.75
    b_hpf = _apply_hpf(b_seg, FILTER_CUTOFF_START, sr, order=2)
    b_mod = b_seg.copy()
    n_eff = min(n_fade, b_seg.shape[1])
    t = np.linspace(0.0, 1.0, n_eff, dtype=np.float32)
    sweep_t = np.clip((t - hold_frac) / max(1.0 - hold_frac, 1e-6), 0.0, 1.0)
    t_filt = np.where(t < hold_frac, np.ones_like(t),
                      0.5 * (1.0 + np.cos(np.pi * sweep_t))).astype(np.float32)
    b_mod[:, :n_eff] = (b_hpf[:, :n_eff] * t_filt[None, :] +
                         b_seg[:, :n_eff] * (1.0 - t_filt)[None, :])
    La = a_seg.shape[1]
    n  = min(n_fade, La, b_mod.shape[1])
    t2 = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    fo = np.cos(t2); fi = np.sin(t2)
    cross = a_seg[:, La-n:] * fo[None, :] + b_mod[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_mod[:, n:]], axis=1)


def _bass_swap_v2(a_seg, b_seg, n_fade, sr, bass_swap_mode):
    if not SCIPY_AVAILABLE:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)
    a_lo = _apply_lpf(a_seg, BASS_CUTOFF_HZ, sr)
    a_hi = _apply_hpf(a_seg, BASS_CUTOFF_HZ, sr)
    b_lo = _apply_lpf(b_seg, BASS_CUTOFF_HZ, sr)
    b_hi = _apply_hpf(b_seg, BASS_CUTOFF_HZ, sr)
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0: return np.concatenate([a_seg, b_seg], axis=1)
    if bass_swap_mode == "v2_duck70":    swap_pt, pre_duck = 0.65, 0.15
    elif bass_swap_mode == "v2_duck80":  swap_pt, pre_duck = 0.72, 0.22
    else:                                swap_pt, pre_duck = 0.78, 0.30
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    a_hi_c = np.cos(t * np.pi / 2)
    b_hi_c = np.sin(t * np.pi / 2)
    pre_duck_env = np.where(t < swap_pt,
                            1.0 - pre_duck * (t / max(swap_pt, 1e-6)),
                            np.zeros_like(t)).astype(np.float32)
    t_swap    = np.clip((t - swap_pt) / max(1.0 - swap_pt, 1e-6), 0.0, 1.0)
    swap_exit = np.cos(t_swap * np.pi / 2).astype(np.float32)
    a_bass_c  = np.where(t < swap_pt, pre_duck_env, pre_duck_env * swap_exit)
    b_bass_c  = np.sin(t_swap * np.pi / 2)
    cross = (a_hi[:, La-n:] * a_hi_c[None, :] +
             a_lo[:, La-n:] * a_bass_c[None, :] +
             b_hi[:, :n]    * b_hi_c[None, :] +
             b_lo[:, :n]    * b_bass_c[None, :])
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


# ---------------------------------------------------------------------------
# choose_style_v69 — vocal-aware (v6.9 изменение)
# ---------------------------------------------------------------------------
def choose_style_v69(row, policy, route_mode, eff_pre, profile, vocal_risk=False):
    """Choose transition style with vocal_risk downgrade rules."""
    stretch_dev   = abs(float(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6))))
    key_dist      = float(row.get("key_distance", 1.0))
    energy_jump   = float(row.get("energy_jump", 0.0))
    score2        = float(row.get("score2", 0.0))
    min_eff_blend = float(profile["single_phrase_min_eff_pre"])

    # Base style selection (unchanged from v6.1)
    if eff_pre < 0.3:
        base_style  = "phrase_fade"
        base_reason = f"very_constrained_eff_pre={eff_pre:.1f}s"
    elif key_dist == 0.0 and energy_jump > 0.10:
        base_style  = "bass_swap"
        base_reason = f"same_key_dist=0_energy_jump={energy_jump:.3f}>0.10"
    elif stretch_dev > 0.12:
        base_style  = "filter_fade"
        base_reason = f"stretch_dev={stretch_dev:.3f}>0.12"
    elif score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_eff_blend:
        base_style  = "single_phrase_blend"
        base_reason = f"score2={score2:.3f}_eff_pre={eff_pre:.1f}s>={min_eff_blend:.1f}s"
    else:
        base_style  = "phrase_fade"
        base_reason = f"default_score2={score2:.3f}_eff_pre={eff_pre:.1f}s"

    # v6.9: vocal downgrade
    if vocal_risk:
        if base_style == "single_phrase_blend":
            return ("phrase_fade",
                    f"vocal_downgrade:single_phrase_blend->phrase_fade | {base_reason}",
                    True, base_style)
        if base_style == "bass_swap":
            return ("filter_fade",
                    f"vocal_downgrade:bass_swap->filter_fade | {base_reason}",
                    True, base_style)

    return (base_style, base_reason, False, base_style)


def crossfade_by_style_v61(style, a_seg, b_seg, fade_sec, sr, profile):
    n_fade = int(round(fade_sec * sr))
    if style in ("phrase_fade", "single_phrase_blend"):
        return _phrase_fade_v2(a_seg, b_seg, n_fade, profile["phrase_curve"])
    elif style == "filter_fade":
        return _filter_fade_v2(a_seg, b_seg, n_fade, sr, profile["filter_curve"])
    elif style == "bass_swap":
        return _bass_swap_v2(a_seg, b_seg, n_fade, sr, profile["bass_swap_mode"])
    else:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)


# ---------------------------------------------------------------------------
# Pre-cue duck
# ---------------------------------------------------------------------------
def _should_apply_precue(precue_cfg, eff_pre, score2):
    cond = precue_cfg.get("apply_condition", "never")
    if cond == "never" or float(precue_cfg.get("duck_db", 0.0)) == 0.0:
        return False
    if cond == "eff_pre_ge_2":
        return eff_pre >= 2.0
    return False


def _apply_precue_duck(a_seg, duck_db, duck_ramp_sec, eff_pre_sec, sr):
    n_pre  = int(round(eff_pre_sec * sr))
    n_ramp = min(int(round(duck_ramp_sec * sr)), n_pre)
    if n_ramp <= 0 or n_pre <= 0 or n_pre > a_seg.shape[1]:
        return a_seg
    duck_lin = float(10.0 ** (float(duck_db) / 20.0))
    ramp = np.linspace(1.0, duck_lin, n_ramp, dtype=np.float32)
    result = a_seg.copy()
    result[:, n_pre - n_ramp : n_pre] *= ramp[None, :]
    return result


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------
def render_v612(
    route_df, render_cfg, pre_rolls, post_rolls, policies,
    route_mode="smooth", intro_heard_sec=25.0, outro_heard_sec=15.0,
    ola_stitch_sec=OLA_STITCH_SEC, analyses=None,
    trim_fade=False, variant_name="baseline",
):
    profile = EXPRESSIVE_PROFILE
    out_wav = OUT_RENDERS / f"{PREFIX}_{variant_name}.wav"
    sr          = int(render_cfg.sr)
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))
    n_ola       = int(round(ola_stitch_sec * sr))
    gap         = np.zeros((2, int(round(0.02 * sr))), dtype=np.float32)

    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    fade_delta_map = {
        "phrase_fade":         float(profile["fade_delta_phrase"]),
        "filter_fade":         float(profile["fade_delta_filter"]),
        "bass_swap":           float(profile["fade_delta_bass"]),
        "single_phrase_blend": float(profile["fade_delta_blend"]),
    }
    fade_max_map = {
        "phrase_fade":         float(profile["fade_max_phrase"]),
        "filter_fade":         float(profile["fade_max_filter"]),
        "bass_swap":           float(profile["fade_max_bass"]),
        "single_phrase_blend": float(profile["fade_max_blend"]),
    }

    cursors: Dict[str, float] = {}
    def get_cursor(p):    return cursors.get(str(p), 0.0)
    def set_cursor(p, v): cursors[str(p)] = max(cursors.get(str(p), 0.0), v)

    pieces_meta: List[dict] = []
    def add_piece(audio, join_after="gap"):
        pieces_meta.append({"audio": audio, "join_after": join_after})
    def set_last_join(jn):
        if pieces_meta: pieces_meta[-1]["join_after"] = jn

    log_rows:   List[dict] = []
    diag_rows:  List[dict] = []
    cont_segs:  List[dict] = []
    seam_diag:  List[dict] = []
    style_diag: List[dict] = []
    seg_step = [0]; track_prev: Dict[str, float] = {}
    vocal_diag: List[dict] = []  # per-step vocal info
    step_details: List[dict] = []  # per-step trim comparison

    def record_seg(kind, path, title, os, oe, hs, rv):
        seg_step[0] += 1; p = str(path); prev = track_prev.get(p)
        if prev is None:
            mono_ok = True; overlap = 0.0; gp = 0.0
        else:
            overlap = max(0.0, prev - os); gp = max(0.0, os - prev)
            mono_ok = os >= prev - 0.05
        track_prev[p] = oe
        cont_segs.append({
            "step": seg_step[0], "kind": kind, "track_path": p,
            "track_title": title[:40],
            "original_start_sec": round(os, 3), "original_end_sec": round(oe, 3),
            "heard_sec": round(hs, 3), "playback_rate": round(rv, 4),
            "monotonic_ok": mono_ok,
            "overlap_with_prev_same_track_sec": round(overlap, 3),
            "rewind_sec": round(overlap, 3),
            "gap_from_prev_same_track_sec": round(gp, 3),
        })

    # INTRO
    r0 = route_df.iloc[0].to_dict(); rate_a0 = float(rate_map[r0["A_path"]])
    pre0 = pre_rolls[0]
    intro_end   = max(0.0, float(r0["exit_t"]) - pre0 * rate_a0)
    intro_start = max(0.0, intro_end - intro_heard_sec * rate_a0)
    intro = _read_interval(r0["A_path"], intro_start, intro_end, rate_a0, sr)
    if intro.shape[1] > 0:
        add_piece(intro, "gap"); h_intro = intro.shape[1] / sr
        log_rows.append({"kind": "intro", "track": Path(str(r0["A_path"])).name,
                          "start_orig": round(intro_start, 2), "end_orig": round(intro_end, 2),
                          "playback_rate": round(rate_a0, 4), "heard_sec": round(h_intro, 2)})
        record_seg("intro", r0["A_path"], Path(str(r0["A_path"])).name,
                   intro_start, intro_end, h_intro, rate_a0)
    set_cursor(r0["A_path"], intro_end)

    # TRANSITIONS + BODIES
    for i in range(len(route_df)):
        row     = route_df.iloc[i].to_dict()
        rate_a  = float(rate_map[row["A_path"]])
        rate_b  = float(rate_map[row["B_path"]])
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])
        a_title = Path(str(row["A_path"])).name
        b_title = Path(str(row["B_path"])).name
        score2  = float(row.get("score2", 0.0))

        # v6.9: compute vocal_risk for A-side
        hr_a = float(analyses.get(str(row["A_path"]), {}).get("harmonic_ratio", 0.4)) \
               if analyses else 0.4
        vocal_risk = hr_a > VOCAL_HR_THRESHOLD

        pol_new     = policies[i]
        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])

        cursor_a      = get_cursor(row["A_path"])
        ideal_a_start = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)
        eff_pre = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0

        # v6.9: style selection with vocal downgrade
        style, style_reason, vocal_downgraded, style_original = choose_style_v69(
            row=row, policy=pol_new, route_mode=route_mode,
            eff_pre=eff_pre, profile=profile, vocal_risk=vocal_risk)

        if vocal_downgraded:
            log(f"  [vocal_risk] step {i+1} A={a_title[:20]}: "
                f"hr={hr_a:.3f} > {VOCAL_HR_THRESHOLD} "
                f"=> {style_original} -> {style}")

        base_fade = float(pol_new["fade_sec"])
        fade_sec  = min(
            base_fade + fade_delta_map.get(style, 0.0),
            fade_max_map.get(style, 9.0)
        )

        # v6.12: fade trim for dwell-constrained steps
        fade_sec_before_trim = fade_sec
        trim_applied = False
        if trim_fade and eff_pre < TRIM_EFF_PRE_MAX and fade_sec > TRIM_FADE_MIN:
            fade_sec_trimmed = max(TRIM_FADE_FLOOR, fade_sec - TRIM_DELTA)
            log(f"  [fade_trim] step {i+1} A={a_title[:20]}: "
                f"fade {fade_sec:.1f}s -> {fade_sec_trimmed:.1f}s  eff_pre={eff_pre:.1f}s")
            fade_sec = fade_sec_trimmed
            trim_applied = True

        clamped = (a_start > ideal_a_start + 0.1)
        if clamped:
            log(f"  [cursor-clamp] step {i+1} A={a_title[:20]}: eff_pre={eff_pre:.1f}s")

        a_heard    = eff_pre + fade_sec
        a_seg      = _read_exact(row["A_path"], a_start, a_heard, rate_a, sr)
        a_orig_end = a_start + a_heard * rate_a
        set_cursor(row["A_path"], a_orig_end)
        record_seg("trans_a", row["A_path"], a_title, a_start, a_orig_end, a_heard, rate_a)

        b_heard    = post_roll_i + fade_sec
        b_seg      = _read_exact(row["B_path"], entry_t, b_heard, rate_b, sr)
        b_orig_end = entry_t + b_heard * rate_b
        set_cursor(row["B_path"], b_orig_end)
        record_seg("trans_b", row["B_path"], b_title, entry_t, b_orig_end, b_heard, rate_b)

        precue_applied = False
        precue_duck_db_actual  = 0.0
        precue_ramp_sec_actual = 0.0
        if _should_apply_precue(PRECUE_CFG, eff_pre, score2):
            duck_db       = float(PRECUE_CFG["duck_db"])
            duck_ramp_sec = float(PRECUE_CFG["duck_ramp_sec"])
            if eff_pre >= duck_ramp_sec + 0.1:
                a_seg = _apply_precue_duck(a_seg, duck_db, duck_ramp_sec, eff_pre, sr)
                precue_applied = True
                precue_duck_db_actual  = duck_db
                precue_ramp_sec_actual = duck_ramp_sec
                log(f"  [precue] step {i+1} A={a_title[:14]}: "
                    f"duck {duck_db:.1f}dB / {duck_ramp_sec:.1f}s  eff_pre={eff_pre:.1f}s")

        trans = crossfade_by_style_v61(style, a_seg, b_seg, fade_sec, sr, profile)
        trans = trans.astype(np.float32)
        add_piece(trans, "gap")
        t_heard = trans.shape[1] / sr

        style_diag.append({
            "step": i + 1,
            "A_title": a_title[:30], "B_title": b_title[:30],
            "harmonic_ratio_a": round(hr_a, 4),
            "vocal_risk": vocal_risk,
            "style_original": style_original,
            "chosen_style": style,
            "vocal_downgraded": vocal_downgraded,
            "reason": style_reason,
            "fade_sec_base": round(base_fade, 2), "fade_sec_used": round(fade_sec, 2),
            "eff_pre_roll": round(eff_pre, 2),
            "score2": round(score2, 4),
            "energy_jump": round(float(row.get("energy_jump", 0)), 4),
            "key_distance": row.get("key_distance", np.nan),
            "stretch_ratio": round(float(row.get("stretch_ratio", 1)), 4),
            "cursor_clamped": clamped,
            "precue_applied": precue_applied,
            "precue_duck_db": precue_duck_db_actual,
            "precue_ramp_sec": precue_ramp_sec_actual,
            "fade_sec_before_trim": round(fade_sec_before_trim, 2),
            "trim_applied": trim_applied,
        })
        step_details.append({
            "step": i + 1,
            "A_title": a_title[:30],
            "eff_pre": round(eff_pre, 2),
            "fade_sec_before_trim": round(fade_sec_before_trim, 2),
            "fade_sec_used": round(fade_sec, 2),
            "trim_applied": trim_applied,
            "precue_applied": precue_applied,
        })
        log_rows.append({
            "kind": "transition", "step": i + 1,
            "A_title": a_title, "B_title": b_title,
            "transition_style": style,
            "style_original": style_original,
            "vocal_risk": vocal_risk,
            "vocal_downgraded": vocal_downgraded,
            "harmonic_ratio_a": round(hr_a, 4),
            "fade_sec_base": round(base_fade, 2), "fade_sec_used": round(fade_sec, 2),
            "eff_pre_roll": round(eff_pre, 2), "post_roll_used": round(post_roll_i, 2),
            "rate_a": round(rate_a, 4), "rate_b": round(rate_b, 4),
            "energy_jump": row.get("energy_jump", np.nan),
            "score2": round(score2, 4),
            "heard_sec": round(t_heard, 2),
            "cursor_clamped": clamped,
            "precue_applied": precue_applied,
        })
        diag_rows.append({
            "step": i+1,
            "A_title": a_title, "B_title": b_title,
            "exit_t": round(exit_t, 2), "entry_t": round(entry_t, 2),
            "cursor_a_before": round(cursor_a, 2), "a_start_clamped": round(a_start, 2),
            "eff_pre_roll": round(eff_pre, 2), "post_roll_used": round(post_roll_i, 2),
            "chosen_style": style, "style_original": style_original,
            "vocal_risk": vocal_risk, "vocal_downgraded": vocal_downgraded,
            "harmonic_ratio_a": round(hr_a, 4),
            "fade_sec_used": round(fade_sec, 2),
            "score2": round(score2, 4), "precue_applied": precue_applied,
        })
        vocal_diag.append({
            "step": i+1, "A_title": a_title[:30],
            "harmonic_ratio_a": round(hr_a, 4),
            "vocal_risk": vocal_risk,
            "style_original": style_original,
            "chosen_style": style,
            "vocal_downgraded": vocal_downgraded,
        })

        # BODY
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if str(row["B_path"]) != str(next_row["A_path"]):
                continue
            body_start = get_cursor(row["B_path"])
            body_end   = float(next_row["exit_t"]) - pre_rolls[i + 1] * rate_b
            if body_end - body_start > 1.0:
                body = _read_interval(row["B_path"], body_start, body_end, rate_b, sr)
                if body.shape[1] > 0:
                    body_h = body.shape[1] / sr
                    set_last_join("ola")
                    seam_diag.append({
                        "seam_type": "trans_b_to_body", "step": i+1,
                        "track_path": str(row["B_path"]), "track_title": b_title[:40],
                        "orig_position": round(body_start, 3),
                        "transition_style": style,
                        "ola_stitch_ms": ola_stitch_sec * 1000,
                        "seam_risk": "high" if post_roll_i <= 3.0 else "medium",
                    })
                    add_piece(body, "ola")
                    seam_diag.append({
                        "seam_type": "body_to_trans_a", "step": i+1,
                        "track_path": str(row["B_path"]), "track_title": b_title[:40],
                        "orig_position": round(body_end, 3),
                        "transition_style": style,
                        "ola_stitch_ms": ola_stitch_sec * 1000,
                        "seam_risk": "high" if body_h <= 3.0 else "medium",
                    })
                    log_rows.append({"kind": "body", "track": b_title,
                                      "start_orig": round(body_start, 2),
                                      "end_orig": round(body_end, 2),
                                      "playback_rate": round(rate_b, 4),
                                      "heard_sec": round(body_h, 2)})
                    record_seg("body", row["B_path"], b_title,
                               body_start, body_end, body_h, rate_b)
                    set_cursor(row["B_path"], body_end)
            else:
                log(f"  [no-body] step {i+1} B={b_title[:16]}: diff={body_end-body_start:.1f}s")

    # OUTRO
    rl = route_df.iloc[-1].to_dict(); rate_last = float(rate_map[rl["B_path"]])
    last_title  = Path(str(rl["B_path"])).name
    outro_start = get_cursor(rl["B_path"])
    outro = _read_exact(rl["B_path"], outro_start, outro_heard_sec, rate_last, sr)
    if outro.shape[1] > 0:
        o_h = outro.shape[1] / sr
        outro_end = outro_start + outro_heard_sec * rate_last
        add_piece(outro, "gap")
        log_rows.append({"kind": "outro", "track": last_title,
                          "start_orig": round(outro_start, 2),
                          "playback_rate": round(rate_last, 4), "heard_sec": round(o_h, 2)})
        record_seg("outro", rl["B_path"], last_title, outro_start, outro_end, o_h, rate_last)

    # Assemble
    result = pieces_meta[0]["audio"]
    for k in range(1, len(pieces_meta)):
        audio_k = pieces_meta[k]["audio"]
        join    = pieces_meta[k - 1]["join_after"]
        if join == "ola":
            result = _ola_join(result, audio_k, n_ola)
        elif join == "gap":
            result = np.concatenate([result, gap, audio_k], axis=1)
        else:
            result = np.concatenate([result, audio_k], axis=1)

    peak = float(np.max(np.abs(result)) + 1e-9)
    mix  = (result * (target_peak / peak)).astype(np.float32)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_wav, mix.T, sr)

    return out_wav, pd.DataFrame(log_rows), diag_rows, cont_segs, seam_diag, style_diag, vocal_diag, step_details


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX exists: {SELF_MADE_INDEX.exists()}")
log(f"  scipy: {SCIPY_AVAILABLE}")
log(f"  seed: {ANCHOR_SEED}  variants: {list(VARIANTS.keys())}")
log(f"  vocal_hr_threshold: {VOCAL_HR_THRESHOLD}")
log(f"  downgrade rules: single_phrase_blend->phrase_fade | bass_swap->filter_fade")

log("=== STEP 1: bundle ===")
bundle = None; render_cfg_main = None
try:
    smoke_cfg = RegistryBootstrapConfig(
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
        analysis_cfg=analysis_cfg, bootstrap_cfg=smoke_cfg,
    )
    n_ok = len(bundle.ok_df)
    log(f"  ok_df: {n_ok}")
    STATUS["bundle"] = f"OK ({n_ok}/60)"
except Exception:
    tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
    STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 2: anchor + route ===")
artifacts = None
if bundle is not None:
    try:
        anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
        log(f"  [{anchor.genre}] {anchor.title}  tempo={anchor.tempo:.1f}")
        STATUS["anchor"] = f"OK: [{anchor.genre}] {anchor.title}"
        artifacts = run_selected_anchor_baseline(
            dj=dj, dje=dje, djc=djc, bundle=bundle, anchor=anchor, djm=djm,
            n_tracks=N_ROUTE_TRACKS, topn=TOPN, min_keep=MIN_KEEP, retrieval_k=RETRIEVAL_K,
        )
        rdf = artifacts.route_df
        log(f"  {len(rdf)} transitions, mode={artifacts.route_mode}")
        STATUS["route"] = f"OK ({len(rdf)} transitions)"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["anchor"] = STATUS.get("anchor", f"FAIL")
        STATUS["route"]  = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 3: policies ===")
policies_list: List[dict] = []
if artifacts is not None:
    for _, row in artifacts.route_df.iterrows():
        policies_list.append(choose_transition_policy_musical(
            row.to_dict(), route_mode=artifacts.route_mode,
            analyses=bundle.analyses if bundle else None))

log("=== STEP 4: dwell analysis ===")
pre_rolls_final:  List[float] = [PRE_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
post_rolls_final: List[float] = [POST_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
dwell_diag_rows:  List[dict]  = []
if artifacts is not None and len(policies_list) > 0:
    try:
        rates_pre = djc.compute_route_rates(artifacts.route_df)
        rm_pre    = dict(zip(rates_pre["path"], rates_pre["playback_rate"]))
        pre_rolls_final, post_rolls_final, dwell_diag_rows = dwell_analysis(
            artifacts.route_df, policies_list, rm_pre)
        n_pass      = sum(1 for d in dwell_diag_rows if d["dwell_pass"])
        n_too_short = sum(1 for d in dwell_diag_rows if d["too_short_bridge"])
        log(f"  bridge: {len(dwell_diag_rows)}  pass: {n_pass}  too_short: {n_too_short}")
        STATUS["dwell"] = f"OK ({n_pass}/{len(dwell_diag_rows)} pass, too_short={n_too_short})"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["dwell"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 5: save shared CSVs ===")
if artifacts is not None:
    try:
        artifacts.route_df.to_csv(
            OUT_TABLES / f"{PREFIX}_route.csv", index=False, encoding="utf-8")
        if dwell_diag_rows:
            pd.DataFrame(dwell_diag_rows).to_csv(
                OUT_TABLES / f"{PREFIX}_dwell_diagnostics.csv", index=False, encoding="utf-8")
        STATUS["csv_shared"] = "OK"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL: {tb.splitlines()[-1]}")
        STATUS["csv_shared"] = "FAIL"

log("=== STEP 6: render ===")
CAN_RENDER = (
    shutil.which("ffmpeg") is not None and
    artifacts is not None and
    len(artifacts.route_df) > 0 and
    len(policies_list) > 0
)

all_step_details: Dict[str, List[dict]] = {}
last_style_diag:  List[dict] = []
cont_pass_all:    Dict[str, bool] = {}

if not CAN_RENDER:
    log("  BLOCKED: ffmpeg not found or route missing")
    STATUS["wav_baseline"] = STATUS["wav_trimmed"] = "SKIP"
else:
    for vname, vcfg in VARIANTS.items():
        trim_f = vcfg["trim_fade"]
        log(f"\n  --- variant: {vname} (trim_fade={trim_f}) ---")
        try:
            (out_wav, log_df, diag_rows, cont_segs_out, seam_diag,
             style_diag_v, vocal_diag_v, step_details_v) = render_v612(
                route_df=artifacts.route_df.copy(),
                render_cfg=render_cfg_main,
                pre_rolls=pre_rolls_final,
                post_rolls=post_rolls_final,
                policies=policies_list,
                route_mode=artifacts.route_mode,
                intro_heard_sec=25.0,
                outro_heard_sec=15.0,
                analyses=bundle.analyses if bundle else None,
                trim_fade=trim_f,
                variant_name=vname,
            )

            wav_mb   = out_wav.stat().st_size / 1024 / 1024
            dur_sec  = float(log_df["heard_sec"].sum()) if "heard_sec" in log_df.columns else 0
            n_body   = int((log_df["kind"] == "body").sum()) if "kind" in log_df.columns else 0
            n_precue = sum(1 for sd in style_diag_v if sd.get("precue_applied"))
            n_trim   = sum(1 for sd in step_details_v if sd.get("trim_applied"))

            cs_df     = pd.DataFrame(cont_segs_out) if cont_segs_out else pd.DataFrame()
            n_rw      = int((cs_df["rewind_sec"] > 0.05).sum()) if not cs_df.empty else -1
            cont_pass = (n_rw == 0)
            cont_pass_all[vname] = cont_pass

            log(f"  WAV: {wav_mb:.1f} MB, ~{dur_sec:.0f}s  body: {n_body}")
            log(f"  trim applied: {n_trim}/7  precue: {n_precue}/7")

            for sd in style_diag_v:
                try:
                    tr_str  = f"  [TRIMMED {sd.get('fade_sec_before_trim',.0):.1f}->{sd['fade_sec_used']:.1f}s]" \
                              if sd.get("trim_applied") else ""
                    pre_str = f"  [duck {sd['precue_duck_db']:.1f}dB]" \
                              if sd.get("precue_applied") else ""
                    log(f"  step {sd['step']} [{sd['chosen_style']:<16}] "
                        f"eff_pre={sd['eff_pre_roll']:.1f}s"
                        f"{tr_str}{pre_str}")
                except UnicodeEncodeError:
                    pass

            log_df.to_csv(OUT_TABLES / f"{PREFIX}_{vname}_render_log.csv",
                          index=False, encoding="utf-8")
            if diag_rows:
                pd.DataFrame(diag_rows).to_csv(
                    OUT_TABLES / f"{PREFIX}_{vname}_transition_diagnostics.csv",
                    index=False, encoding="utf-8")
            if cont_segs_out:
                pd.DataFrame(cont_segs_out).to_csv(
                    OUT_TABLES / f"{PREFIX}_{vname}_continuity_segments.csv",
                    index=False, encoding="utf-8")
            if seam_diag:
                pd.DataFrame(seam_diag).to_csv(
                    OUT_TABLES / f"{PREFIX}_{vname}_seam_diagnostics.csv",
                    index=False, encoding="utf-8")
            if style_diag_v:
                pd.DataFrame(style_diag_v).to_csv(
                    OUT_TABLES / f"{PREFIX}_{vname}_style_diagnostics.csv",
                    index=False, encoding="utf-8")

            all_step_details[vname] = step_details_v
            if vname == list(VARIANTS.keys())[-1]:
                last_style_diag = style_diag_v

            STATUS[f"wav_{vname}"] = (
                f"OK ({wav_mb:.1f} MB, ~{dur_sec:.0f}s, "
                f"continuity={'PASS' if cont_pass else 'FAIL'}, "
                f"precue={n_precue}/7, trim={n_trim}/7)"
            )
            STATUS[f"continuity_{vname}"] = "PASS" if cont_pass else f"FAIL({n_rw} rewinds)"

        except Exception:
            tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
            STATUS[f"wav_{vname}"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# Comparison table
# ---------------------------------------------------------------------------
log("\n=== STEP 6b: comparison table ===")
if len(all_step_details) == 2:
    base_d = {sd["step"]: sd for sd in all_step_details.get("baseline", [])}
    trim_d = {sd["step"]: sd for sd in all_step_details.get("fade_trimmed", [])}
    cmp_rows = []
    for step in sorted(set(base_d) | set(trim_d)):
        b = base_d.get(step, {})
        t = trim_d.get(step, {})
        cmp_rows.append({
            "step":               step,
            "A_title":            b.get("A_title", t.get("A_title", "")),
            "eff_pre_baseline":   b.get("eff_pre", ""),
            "eff_pre_trimmed":    t.get("eff_pre", ""),
            "fade_baseline":      b.get("fade_sec_used", ""),
            "fade_trimmed":       t.get("fade_sec_used", ""),
            "trim_applied":       t.get("trim_applied", False),
            "precue_baseline":    b.get("precue_applied", ""),
            "precue_trimmed":     t.get("precue_applied", ""),
            "eff_pre_changed":    b.get("eff_pre", -1) != t.get("eff_pre", -2),
            "precue_changed":     b.get("precue_applied", None) != t.get("precue_applied", None),
        })
    cmp_df = pd.DataFrame(cmp_rows)
    cmp_path = OUT_TABLES / f"{PREFIX}_fade_trim_comparison.csv"
    cmp_df.to_csv(cmp_path, index=False, encoding="utf-8")
    log(f"  saved: {cmp_path.name}")

    # console summary
    log(f"\n  {'step':<5} {'A_title':<20} {'eff_pre B':>9} {'eff_pre T':>9} "
        f"{'fade B':>7} {'fade T':>7} {'trim':>5} {'precue B':>9} {'precue T':>9}")
    log(f"  {'-'*5} {'-'*20} {'-'*9} {'-'*9} {'-'*7} {'-'*7} {'-'*5} {'-'*9} {'-'*9}")
    for r in cmp_rows:
        try:
            log(f"  {r['step']:<5} {str(r['A_title'])[:20]:<20} "
                f"{str(r['eff_pre_baseline']):>9} {str(r['eff_pre_trimmed']):>9} "
                f"{str(r['fade_baseline']):>7} {str(r['fade_trimmed']):>7} "
                f"{'YES' if r['trim_applied'] else 'no':>5} "
                f"{'YES' if r['precue_baseline'] else 'no':>9} "
                f"{'YES' if r['precue_trimmed'] else 'no':>9}")
        except UnicodeEncodeError:
            pass

    n_trim_total   = sum(1 for r in cmp_rows if r["trim_applied"])
    n_precue_base  = sum(1 for r in cmp_rows if r["precue_baseline"])
    n_precue_trim  = sum(1 for r in cmp_rows if r["precue_trimmed"])
    n_eff_changed  = sum(1 for r in cmp_rows if r["eff_pre_changed"])
    STATUS["trim_steps"]    = f"{n_trim_total}/7"
    STATUS["precue_baseline"] = f"{n_precue_base}/7"
    STATUS["precue_trimmed"]  = f"{n_precue_trim}/7"
    STATUS["eff_pre_changed"] = f"{n_eff_changed}/7"

# ---------------------------------------------------------------------------
# STEP 7 — status + report
# ---------------------------------------------------------------------------
pd.DataFrame([{"key": k, "value": v} for k, v in STATUS.items()]).to_csv(
    OUT_TABLES / f"{PREFIX}_status.csv", index=False, encoding="utf-8")

log("=== STEP 7: report ===")

def _overall():
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals): return "PARTIAL"
    if all(v.startswith("OK") or v == "PASS" or "/" in v for v in vals): return "READY"
    return "PARTIAL"

overall = _overall()
ts      = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

cmp_rows_rep = cmp_rows if "cmp_rows" in dir() else []

rep = [
    f"# {PREFIX}_report",
    f"",
    f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s",
    f"",
    f"**Anchor:** seed={ANCHOR_SEED} — {STATUS.get('anchor','?')}",
    f"",
    f"## Fade trim rule",
    f"",
    f"- Condition: `eff_pre < {TRIM_EFF_PRE_MAX}s AND fade_sec > {TRIM_FADE_MIN}s`",
    f"- Action: `fade_sec = max({TRIM_FADE_FLOOR}, fade_sec - {TRIM_DELTA})`",
    f"- Hypothesis: reducing fade frees eff_pre for constrained steps",
    f"",
    f"## Per-step comparison: baseline vs fade_trimmed",
    f"",
    f"| step | A_title | eff_pre_B | eff_pre_T | fade_B | fade_T | trim | precue_B | precue_T |",
    f"|------|---------|-----------|-----------|--------|--------|------|----------|----------|",
]
for r in cmp_rows_rep:
    rep.append(
        f"| {r['step']} | {str(r['A_title'])[:22]} "
        f"| {r['eff_pre_baseline']} | {r['eff_pre_trimmed']} "
        f"| {r['fade_baseline']} | {r['fade_trimmed']} "
        f"| {'**YES**' if r['trim_applied'] else 'no'} "
        f"| {'YES' if r['precue_baseline'] else 'no'} "
        f"| {'YES' if r['precue_trimmed'] else 'no'} |"
    )

rep += [
    f"",
    f"## Summary",
    f"",
    f"| metric | value |",
    f"|--------|-------|",
    f"| trim_steps      | {STATUS.get('trim_steps','?')} |",
    f"| eff_pre_changed | {STATUS.get('eff_pre_changed','?')} |",
    f"| precue_baseline | {STATUS.get('precue_baseline','?')} |",
    f"| precue_trimmed  | {STATUS.get('precue_trimmed','?')} |",
    f"| continuity_baseline | {STATUS.get('continuity_baseline','?')} |",
    f"| continuity_fade_trimmed | {STATUS.get('continuity_fade_trimmed','?')} |",
    f"| dwell | {STATUS.get('dwell','?')} |",
    f"",
    f"## Conclusion",
    f"",
    f"If `eff_pre_changed = 0/7`: trim does NOT free eff_pre.",
    f"Reason: eff_pre is cursor-determined. Body end = `exit_t - pre_roll * rate`",
    f"is independent of fade_sec. Cursor lands at body end in both variants.",
    f"Trim only changes fade crossfade duration, not the audio window available for precue.",
    f"",
    f"## Status",
    f"",
    f"| key | value |",
    f"|-----|-------|",
]
for k, v in STATUS.items():
    rep.append(f"| {k} | {v} |")

try:
    (OUT_REPORTS / f"{PREFIX}_report.md").write_text("\n".join(rep), encoding="utf-8")
    (OUT_REPORTS / f"{PREFIX}_runtime_log.md").write_text("\n".join(LOG), encoding="utf-8")
    log("  report saved")
except Exception:
    log(f"  WARN: {traceback.format_exc().splitlines()[-1]}")

# ---------------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------------
print()
print("=" * 65)
print(f"  SELFMADE TRANSITION V6.12 FADE-TRIM: {overall}")
print("=" * 65)
for k, v in STATUS.items():
    try: print(f"  + {k:<28}: {v}")
    except: pass

print()
print(f"  Trim: {STATUS.get('trim_steps','?')} steps trimmed")
print(f"  eff_pre changed: {STATUS.get('eff_pre_changed','?')}")
print(f"  precue: baseline={STATUS.get('precue_baseline','?')}  trimmed={STATUS.get('precue_trimmed','?')}")
print()
print("  Output files:")
for f in [
    OUT_TABLES  / f"{PREFIX}_fade_trim_comparison.csv",
    OUT_TABLES  / f"{PREFIX}_baseline_style_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_fade_trimmed_style_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_route.csv",
    OUT_TABLES  / f"{PREFIX}_dwell_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_status.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    try: print(f"    {'+'if f.exists() else 'x'} {f}")
    except UnicodeEncodeError: pass
for vname in VARIANTS:
    f = OUT_RENDERS / f"{PREFIX}_{vname}.wav"
    try: print(f"    {'+'if f.exists() else 'x'} {f}")
    except UnicodeEncodeError: pass
