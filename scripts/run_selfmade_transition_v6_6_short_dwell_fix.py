"""
run_selfmade_transition_v6_6_short_dwell_fix.py

v6.6 — фикс short-dwell bridge в dwell_analysis.

Диагноз (v6.5): Lee Tonya raw_dwell=2.04s — физически unavoidable cursor-clamp.
Баг: в unavoidable ветке dwell_analysis устанавливал post_roll=6.0s (POST_ROLL_DEFAULT),
     что гнало cursor ещё дальше за exit_t.

Фикс: если raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_sec) * rate_b
      → too_short_bridge=True → post_roll[i]=MIN_POST_ROLL, pre_roll[i+1]=MIN_PRE_ROLL.

Step 4 eff_pre после фикса: cursor по-прежнему > exit_t (физика),
но clamp_sec уменьшается: 13.54s -> ~9.9s.

Рендерит 1 WAV: precue_subtle поверх expressive profile.
Наследует: continuity (v3), dwell (v4+fix), OLA seam stitch (v5),
           стиль v6.1 expressive, RuntimeWarning fix (v6.2).
PREFIX = "selfmade_transition_v6_6"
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
ANCHOR_SEED       = 42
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

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v6_6"
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Style profile: expressive (same as v6.1–v6.4)
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# Precue profile: subtle only (same as v6.4)
# ---------------------------------------------------------------------------
PRECUE_CFG = {
    "duck_db":         -1.5,
    "duck_ramp_sec":   0.5,
    "apply_condition": "eff_pre_ge_2",
    "label":           "precue_subtle — short_dwell_fix v6.6",
}
VARIANT_NAME = "precue_subtle"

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
        vocal_risk = float(hr) > 0.60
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
# Dwell analysis  (v6.6: too_short_bridge fix)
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

        # v6.6: detect too-short bridge — even MIN rolls cannot fit a transition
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
                    # v6.6 fix: limit cursor damage to MIN rolls
                    reason = f"too_short_bridge_raw_dwell={raw_dwell:.2f}s"
                    used_post = MIN_POST_ROLL
                    used_pre  = MIN_PRE_ROLL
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
# DSP v2 (RuntimeWarning fixed)
# ---------------------------------------------------------------------------
def _phrase_fade_v2(a_seg, b_seg, n_fade, phrase_curve):
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0: return np.concatenate([a_seg, b_seg], axis=1)
    if phrase_curve == "asymmetric_gentle":    a_pow, b_pow = 0.7, 1.4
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
    t_swap   = np.clip((t - swap_pt) / max(1.0 - swap_pt, 1e-6), 0.0, 1.0)
    swap_exit = np.cos(t_swap * np.pi / 2).astype(np.float32)
    a_bass_c  = np.where(t < swap_pt, pre_duck_env, pre_duck_env * swap_exit)
    b_bass_c  = np.sin(t_swap * np.pi / 2)
    cross = (a_hi[:, La-n:] * a_hi_c[None, :] +
             a_lo[:, La-n:] * a_bass_c[None, :] +
             b_hi[:, :n]    * b_hi_c[None, :] +
             b_lo[:, :n]    * b_bass_c[None, :])
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def choose_style_v61(row, policy, route_mode, eff_pre, profile):
    stretch_dev = abs(float(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6))))
    key_dist    = float(row.get("key_distance", 1.0))
    energy_jump = float(row.get("energy_jump", 0.0))
    score2      = float(row.get("score2", 0.0))
    min_eff_blend = float(profile["single_phrase_min_eff_pre"])
    if eff_pre < 0.3:
        return ("phrase_fade", f"very_constrained_eff_pre={eff_pre:.1f}s")
    if key_dist == 0.0 and energy_jump > 0.10:
        return ("bass_swap", f"same_key_dist=0_energy_jump={energy_jump:.3f}>0.10")
    if stretch_dev > 0.12:
        return ("filter_fade", f"stretch_dev={stretch_dev:.3f}>0.12")
    if score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_eff_blend:
        return ("single_phrase_blend",
                f"score2={score2:.3f}_eff_pre={eff_pre:.1f}s>={min_eff_blend:.1f}s")
    return ("phrase_fade", f"default_score2={score2:.3f}_eff_pre={eff_pre:.1f}s")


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
def render_v66(
    route_df, render_cfg, pre_rolls, post_rolls, policies,
    route_mode="smooth", intro_heard_sec=25.0, outro_heard_sec=15.0,
    ola_stitch_sec=OLA_STITCH_SEC, analyses=None,
):
    profile = EXPRESSIVE_PROFILE
    out_wav = OUT_RENDERS / f"{PREFIX}_{VARIANT_NAME}.wav"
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

        pol_new     = policies[i]
        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])

        cursor_a      = get_cursor(row["A_path"])
        ideal_a_start = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)
        eff_pre = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0

        style, style_reason = choose_style_v61(
            row=row, policy=pol_new, route_mode=route_mode,
            eff_pre=eff_pre, profile=profile)

        base_fade = float(pol_new["fade_sec"])
        fade_sec  = min(
            base_fade + fade_delta_map.get(style, 0.0),
            fade_max_map.get(style, 9.0)
        )

        clamped = (a_start > ideal_a_start + 0.1)
        if clamped:
            log(f"  [cursor-clamp] step {i+1} A={a_title[:20]}: eff_pre={eff_pre:.1f}s [{style}]")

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

        # Pre-cue duck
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
                log(f"  [precue] step {i+1} A={a_title[:16]}: "
                    f"duck {duck_db:.1f}dB / {duck_ramp_sec:.1f}s  eff_pre={eff_pre:.1f}s  score2={score2:.3f}")

        # Crossfade
        trans = crossfade_by_style_v61(style, a_seg, b_seg, fade_sec, sr, profile)
        trans = trans.astype(np.float32)
        add_piece(trans, "gap")
        t_heard = trans.shape[1] / sr

        style_diag.append({
            "step": i + 1,
            "A_title": a_title[:30], "B_title": b_title[:30],
            "chosen_style": style, "reason": style_reason,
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
        })
        log_rows.append({
            "kind": "transition", "step": i + 1,
            "A_title": a_title, "B_title": b_title,
            "transition_style": style,
            "fade_sec_base": round(base_fade, 2), "fade_sec_used": round(fade_sec, 2),
            "eff_pre_roll": round(eff_pre, 2), "post_roll_used": round(post_roll_i, 2),
            "rate_a": round(rate_a, 4), "rate_b": round(rate_b, 4),
            "energy_jump": row.get("energy_jump", np.nan),
            "key_distance": row.get("key_distance", np.nan),
            "score2": round(score2, 4),
            "heard_sec": round(t_heard, 2),
            "cursor_clamped": clamped,
            "precue_applied": precue_applied,
            "precue_duck_db": precue_duck_db_actual,
            "precue_ramp_sec": precue_ramp_sec_actual,
        })
        diag_rows.append({
            "step": i+1,
            "A_title": a_title, "B_title": b_title,
            "exit_t": round(exit_t, 2), "entry_t": round(entry_t, 2),
            "cursor_a_before": round(cursor_a, 2), "a_start_clamped": round(a_start, 2),
            "eff_pre_roll": round(eff_pre, 2), "post_roll_used": round(post_roll_i, 2),
            "chosen_style": style, "fade_sec_used": round(fade_sec, 2),
            "score2": round(score2, 4),
            "precue_applied": precue_applied,
            "precue_duck_db": precue_duck_db_actual,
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
                log(f"  [no-body] step {i+1} B={b_title[:20]}: diff={body_end-body_start:.1f}s")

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

    return out_wav, pd.DataFrame(log_rows), diag_rows, cont_segs, seam_diag, style_diag


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log(f"  scipy available: {SCIPY_AVAILABLE}")
log(f"  variant: {VARIANT_NAME}  —  {PRECUE_CFG['label']}")
log(f"  fix: too_short_bridge -> post_roll=MIN_POST_ROLL={MIN_POST_ROLL}s, pre_roll=MIN_PRE_ROLL={MIN_PRE_ROLL}s")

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
    log(f"  ok_df: {n_ok}  datasets: {bundle.pool_df['dataset'].value_counts().to_dict()}")
    STATUS["bundle"] = f"OK ({n_ok}/60)"
except Exception:
    tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
    STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 2: anchor ===")
anchor = None
if bundle is not None:
    try:
        anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
        log(f"  [{anchor.genre}] {anchor.title}  tempo={anchor.tempo:.1f}")
        STATUS["anchor"] = f"OK: [{anchor.genre}] {anchor.title}"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["anchor"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["anchor"] = "SKIP"

log("=== STEP 3: route ===")
artifacts = None
if anchor is not None and bundle is not None:
    try:
        artifacts = run_selected_anchor_baseline(
            dj=dj, dje=dje, djc=djc, bundle=bundle, anchor=anchor, djm=djm,
            n_tracks=N_ROUTE_TRACKS, topn=TOPN, min_keep=MIN_KEEP, retrieval_k=RETRIEVAL_K,
        )
        rdf = artifacts.route_df
        log(f"  {len(rdf)} transitions, mode={artifacts.route_mode}")
        log(f"  exit_t:  {[round(float(rdf.iloc[i]['exit_t']), 1) for i in range(len(rdf))]}")
        log(f"  entry_t: {[round(float(rdf.iloc[i]['entry_t']), 1) for i in range(len(rdf))]}")
        STATUS["route"] = f"OK ({len(rdf)} transitions, mode={artifacts.route_mode})"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["route"] = "SKIP"

log("=== STEP 4: policies ===")
policies_list: List[dict] = []
if artifacts is not None:
    for _, row in artifacts.route_df.iterrows():
        policies_list.append(choose_transition_policy_musical(
            row.to_dict(), route_mode=artifacts.route_mode,
            analyses=bundle.analyses if bundle else None))

log("=== STEP 5: dwell analysis (v6.6 fix) ===")
pre_rolls_final:  List[float] = [PRE_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
post_rolls_final: List[float] = [POST_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
dwell_diag_rows:  List[dict]  = []
if artifacts is not None and len(policies_list) > 0:
    try:
        rates_pre = djc.compute_route_rates(artifacts.route_df)
        rm_pre    = dict(zip(rates_pre["path"], rates_pre["playback_rate"]))
        pre_rolls_final, post_rolls_final, dwell_diag_rows = dwell_analysis(
            artifacts.route_df, policies_list, rm_pre)
        n_pass  = sum(1 for d in dwell_diag_rows if d["dwell_pass"])
        n_unav  = sum(1 for d in dwell_diag_rows if d["unavoidable"])
        n_short = sum(1 for d in dwell_diag_rows if d["too_short_bridge"])
        log(f"  bridge: {len(dwell_diag_rows)}  pass: {n_pass}  unavoidable: {n_unav}  too_short: {n_short}")
        for d in dwell_diag_rows:
            if d["too_short_bridge"]:
                log(f"    [too_short] {d['track_title'][:30]}  raw_dwell={d['raw_dwell_sec']:.2f}s"
                    f"  post_roll={d['post_roll_used']:.1f}s  pre_next={d['pre_roll_next_used']:.1f}s")
        STATUS["dwell"] = f"OK ({n_pass}/{len(dwell_diag_rows)} pass, {n_short} too_short_bridge fixed)"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["dwell"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 6: save shared CSVs ===")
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

log("=== STEP 7: render ===")
log(f"  {VARIANT_NAME}: {PRECUE_CFG['label']}")

CAN_RENDER = (
    shutil.which("ffmpeg") is not None and
    artifacts is not None and
    len(artifacts.route_df) > 0 and
    len(policies_list) > 0
)

out_wav = None
log_df = pd.DataFrame()
style_diag_out: List[dict] = []
cont_segs_out:  List[dict] = []

if not CAN_RENDER:
    log("  BLOCKED: ffmpeg not found or route missing")
    STATUS["wav"] = "SKIP"
else:
    try:
        (out_wav, log_df, diag_rows, cont_segs_out, seam_diag, style_diag_out) = render_v66(
            route_df=artifacts.route_df.copy(),
            render_cfg=render_cfg_main,
            pre_rolls=pre_rolls_final,
            post_rolls=post_rolls_final,
            policies=policies_list,
            route_mode=artifacts.route_mode,
            intro_heard_sec=25.0,
            outro_heard_sec=15.0,
            analyses=bundle.analyses if bundle else None,
        )

        wav_mb  = out_wav.stat().st_size / 1024 / 1024
        dur_sec = float(log_df["heard_sec"].sum()) if "heard_sec" in log_df.columns else 0
        n_body  = int((log_df["kind"] == "body").sum()) if "kind" in log_df.columns else 0
        n_precue = sum(1 for sd in style_diag_out if sd.get("precue_applied"))

        log(f"  WAV: {wav_mb:.1f} MB, ~{dur_sec:.0f}s  body: {n_body}")
        for sd in style_diag_out:
            try:
                precue_str = (f"  [duck {sd['precue_duck_db']:.1f}dB]"
                              if sd.get("precue_applied") else "")
                log(f"  [{sd['chosen_style']:<22}] step {sd['step']} "
                    f"{sd['A_title'][:14]} -> {sd['B_title'][:14]}"
                    f"  fade={sd['fade_sec_used']:.1f}s  score2={sd['score2']:.3f}"
                    f"  eff_pre={sd['eff_pre_roll']:.1f}s{precue_str}")
            except UnicodeEncodeError:
                pass
        log(f"  precue applied on {n_precue}/7 steps")

        cs_df = pd.DataFrame(cont_segs_out) if cont_segs_out else pd.DataFrame()
        n_rw  = int((cs_df["rewind_sec"] > 0.05).sum()) if not cs_df.empty else -1
        n_fm  = int((cs_df["monotonic_ok"] == False).sum()) if not cs_df.empty else -1
        cont_pass = (n_rw == 0 and n_fm == 0)

        log_df.to_csv(OUT_TABLES / f"{PREFIX}_{VARIANT_NAME}_render_log.csv",
                      index=False, encoding="utf-8")
        if diag_rows:
            pd.DataFrame(diag_rows).to_csv(
                OUT_TABLES / f"{PREFIX}_{VARIANT_NAME}_transition_diagnostics.csv",
                index=False, encoding="utf-8")
        if cont_segs_out:
            pd.DataFrame(cont_segs_out).to_csv(
                OUT_TABLES / f"{PREFIX}_{VARIANT_NAME}_continuity_segments.csv",
                index=False, encoding="utf-8")
        if seam_diag:
            pd.DataFrame(seam_diag).to_csv(
                OUT_TABLES / f"{PREFIX}_{VARIANT_NAME}_seam_diagnostics.csv",
                index=False, encoding="utf-8")
        if style_diag_out:
            pd.DataFrame(style_diag_out).to_csv(
                OUT_TABLES / f"{PREFIX}_{VARIANT_NAME}_style_diagnostics.csv",
                index=False, encoding="utf-8")

        STATUS["wav"] = (f"OK ({wav_mb:.1f} MB, ~{dur_sec:.0f}s, "
                         f"continuity={'PASS' if cont_pass else 'FAIL'}, "
                         f"precue={n_precue}/7)")
        STATUS["continuity"] = "PASS" if cont_pass else f"FAIL({n_rw} rewinds)"
        STATUS["precue_applied"] = f"{n_precue}/7 steps"

    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["wav"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 8 — status + report
# ---------------------------------------------------------------------------
pd.DataFrame([{"key": k, "value": v} for k, v in STATUS.items()]).to_csv(
    OUT_TABLES / f"{PREFIX}_status.csv", index=False, encoding="utf-8")

log("=== STEP 8: report ===")

def _overall():
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals): return "PARTIAL"
    if all(v.startswith("OK") or v == "PASS" for v in vals): return "READY"
    return "PARTIAL"

overall = _overall()
ts      = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

style_counts = {}
if style_diag_out:
    style_counts = pd.DataFrame(style_diag_out)["chosen_style"].value_counts().to_dict()

# Compute step4 clamp info for report
step4_eff_pre_v64 = 0.0   # known from v6.5
step4_clamp_v64   = 13.54
step4_eff_pre_v66 = next(
    (sd["eff_pre_roll"] for sd in style_diag_out if sd["step"] == 4), "?")
step4_clamp_v66 = "?"
if diag_rows:
    d4 = next((d for d in diag_rows if d["step"] == 4), None)
    if d4:
        step4_clamp_v66 = round(d4["a_start_clamped"] - (d4["exit_t"] - d4["eff_pre_roll"] * 0.9167), 2)

short_bridge_rows = [d for d in dwell_diag_rows if d.get("too_short_bridge")]

rep = [
    f"# {PREFIX}_report\n",
    f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
    f"**scipy:** {'available' if SCIPY_AVAILABLE else 'MISSING'}\n",
    "## Fix: too_short_bridge\n",
    "Если `raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_sec) * rate_b`,",
    "dwell_analysis устанавливает `post_roll[i]=MIN_POST_ROLL`, `pre_roll[i+1]=MIN_PRE_ROLL`.",
    "Это предотвращает избыточное продвижение cursor за exit_t следующего шага.\n",
    "## Too-short bridges detected\n",
    "| step | track | raw_dwell | post_roll | pre_next | reason |",
    "|------|-------|-----------|-----------|----------|--------|",
]
for d in short_bridge_rows:
    rep.append(f"| {d['step']} | {d['track_title'][:25]} | {d['raw_dwell_sec']:.3f}s "
               f"| {d['post_roll_used']:.1f}s | {d['pre_roll_next_used']:.1f}s | {d['reason']} |")

rep += [
    "",
    "## Step 4 before vs after fix\n",
    "| metric | v6.4 (bug) | v6.6 (fix) |",
    "|--------|-----------|-----------|",
    f"| post_roll step3 Lee Tonya | 6.0s | {MIN_POST_ROLL:.1f}s |",
    f"| pre_roll step4 Lee Tonya | 6.0s | {MIN_PRE_ROLL:.1f}s |",
    f"| step4 eff_pre | {step4_eff_pre_v64:.1f}s | {step4_eff_pre_v66}s |",
    f"| step4 clamp_sec | {step4_clamp_v64:.2f}s | ~{step4_clamp_v66}s |",
    f"| note | cursor > exit_t (unavoidable) | cursor > exit_t (unavoidable) |",
    "",
    "## Transitions\n",
    "| step | style | fade | eff_pre | score2 | precue |",
    "|------|-------|------|---------|--------|--------|",
]
for sd in style_diag_out:
    precue_str = f"YES ({sd['precue_duck_db']:.1f}dB)" if sd.get("precue_applied") else "no"
    rep.append(f"| {sd['step']} | {sd['chosen_style']} | {sd['fade_sec_used']:.1f}s "
               f"| {sd['eff_pre_roll']:.1f}s | {sd['score2']:.3f} | {precue_str} |")

rep += ["", "## Status\n", "| key | value |", "|-----|-------|"]
for k, v in STATUS.items():
    rep.append(f"| {k} | {v} |")

try:
    (OUT_REPORTS / f"{PREFIX}_report.md").write_text("\n".join(rep), encoding="utf-8")
    (OUT_REPORTS / f"{PREFIX}_runtime_log.md").write_text("\n".join(LOG), encoding="utf-8")
    log("  report/runtime_log saved")
except Exception:
    log(f"  WARN: {traceback.format_exc().splitlines()[-1]}")

# ---------------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------------
print()
print("=" * 65)
print(f"  SELFMADE TRANSITION V6.6 SHORT-DWELL FIX: {overall}")
print("=" * 65)
for k, v in STATUS.items():
    try: print(f"  + {k:<22}: {v}")
    except: pass
print()
print(f"  [{VARIANT_NAME}]  —  {PRECUE_CFG['label']}")
if out_wav:
    try:
        wav_mb  = out_wav.stat().st_size / 1024 / 1024
        dur_sec = float(log_df["heard_sec"].sum()) if "heard_sec" in log_df.columns else 0
        n_precue = sum(1 for sd in style_diag_out if sd.get("precue_applied"))
        print(f"    continuity    : {STATUS.get('continuity', '?')}")
        print(f"    dwell         : {STATUS.get('dwell', '?')}")
        print(f"    precue applied: {n_precue}/7 steps "
              f"{[sd['step'] for sd in style_diag_out if sd.get('precue_applied')]}")
        print(f"    styles        : {style_counts}")
        print(f"    WAV           : {wav_mb:.1f} MB, ~{dur_sec:.0f}s")
        print()
        for sd in style_diag_out:
            try:
                precue_str = f"  [duck {sd['precue_duck_db']:.1f}dB/{sd['precue_ramp_sec']:.1f}s]" \
                             if sd.get("precue_applied") else ""
                print(f"    step {sd['step']}  [{sd['chosen_style']:<22}]"
                      f"  fade {sd['fade_sec_base']:.0f}s->{sd['fade_sec_used']:.0f}s"
                      f"  eff_pre={sd['eff_pre_roll']:.1f}s  score2={sd['score2']:.3f}{precue_str}")
            except UnicodeEncodeError:
                pass
    except: pass

print()
print("  Too-short bridges fixed:")
for d in short_bridge_rows:
    try:
        print(f"    step {d['step']} {d['track_title'][:30]}: "
              f"raw_dwell={d['raw_dwell_sec']:.2f}s  post={d['post_roll_used']:.1f}s  pre_next={d['pre_roll_next_used']:.1f}s")
    except UnicodeEncodeError:
        pass

print()
print("  Step 4 before vs after fix:")
print(f"    v6.4: eff_pre=0.0s  clamp=13.54s  (post_roll step3=6.0s)")
print(f"    v6.6: eff_pre={step4_eff_pre_v66}s  (post_roll step3={MIN_POST_ROLL:.1f}s)")

print()
print("  Output files:")
for sfx in ["_render_log.csv", "_style_diagnostics.csv",
            "_transition_diagnostics.csv", "_continuity_segments.csv",
            "_seam_diagnostics.csv"]:
    f = OUT_TABLES / f"{PREFIX}_{VARIANT_NAME}{sfx}"
    try: print(f"    {'+'if f.exists() else 'x'} {f}")
    except UnicodeEncodeError: pass
f = OUT_RENDERS / f"{PREFIX}_{VARIANT_NAME}.wav"
try: print(f"    {'+'if f.exists() else 'x'} {f}")
except UnicodeEncodeError: pass
for f in [
    OUT_TABLES  / f"{PREFIX}_route.csv",
    OUT_TABLES  / f"{PREFIX}_dwell_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_status.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    try: print(f"    {'+'if f.exists() else 'x'} {f}")
    except UnicodeEncodeError: pass
