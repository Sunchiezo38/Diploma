"""
run_enhanced_render.py
======================
Enhanced render for seed=54 with four improvements over slowed_reverb:
  1. LUFS normalization   — each track → -14 LUFS before mixing
  2. Beat-locked exits    — snap exit_t to nearest beat boundary
  3. Vocal pause detection — shift exit_t to vocal silence in [exit_t-4, exit_t]
  4. Energy arc planning  — club arc shapes route scoring bonus

Base: slowed_090 (SLOWED_FACTOR=0.90), Schroeder reverb medium.
Output: selfmade_enhanced_seed54.wav

PREFIX = "selfmade_enhanced"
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
    apply_reverb, REVERB_PRESETS,
)

try:
    from scipy.signal import butter, sosfilt
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False

try:
    import pyloudnorm as pyln
    PYLN_AVAILABLE = True
except ImportError:
    PYLN_AVAILABLE = False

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
OLA_STITCH_SEC    = 0.200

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
SLOWED_FACTOR      = 0.90

# --- Enhanced config ---
TARGET_LUFS        = -14.0          # integrated LUFS target
BEAT_LOCK_WINDOW   = 0.5            # max seconds to snap exit_t to beat
VOCAL_PAUSE_WINDOW = 4.0            # seconds before exit_t to scan
VOCAL_PAUSE_THRESH = 0.3            # fraction of avg vocal RMS
VOCAL_LO_HZ       = 300
VOCAL_HI_HZ       = 3400
VOCAL_RMS_HOP      = 512            # samples per RMS frame

ARC_SHAPE = "club"
ARC_TARGETS = {
    "club": [0.3, 0.5, 0.7, 1.0, 0.9, 0.7, 0.5],
}
ARC_BONUS_WEIGHT = 0.1

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
STRUCT_MAP_CSV  = PROJECT_ROOT / "outputs" / "tables" / "track_structure_map.csv"
PREFIX          = "selfmade_enhanced"
BASE_TAG        = "090"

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
# NEW: LUFS normalization
# ---------------------------------------------------------------------------
def _measure_lufs(audio_2ch: np.ndarray, sr: int) -> float:
    """Measure integrated LUFS of stereo audio (2, N)."""
    if not PYLN_AVAILABLE:
        return -14.0  # fallback
    meter = pyln.Meter(sr)
    # pyloudnorm expects (N, channels)
    return meter.integrated_loudness(audio_2ch.T)


def _normalize_lufs(audio_2ch: np.ndarray, sr: int,
                    target_lufs: float = TARGET_LUFS) -> tuple:
    """Normalize stereo audio to target LUFS. Returns (normalized, applied)."""
    if not PYLN_AVAILABLE:
        return audio_2ch, False
    measured = _measure_lufs(audio_2ch, sr)
    if not np.isfinite(measured) or measured < -70.0:
        return audio_2ch, False
    gain_db = target_lufs - measured
    gain_lin = 10.0 ** (gain_db / 20.0)
    result = (audio_2ch * gain_lin).astype(np.float32)
    # Soft-clip if peak > 1.0
    peak = float(np.max(np.abs(result)))
    if peak > 1.0:
        result = result / peak * 0.98
    return result, True


# ---------------------------------------------------------------------------
# NEW: Beat-locked exit points
# ---------------------------------------------------------------------------
def _beat_lock_exit(exit_t: float, beats: np.ndarray,
                    window: float = BEAT_LOCK_WINDOW) -> tuple:
    """Snap exit_t to nearest beat within +-window. Returns (new_exit_t, locked)."""
    if beats is None or len(beats) == 0:
        return exit_t, False
    diffs = np.abs(beats - exit_t)
    best_idx = int(np.argmin(diffs))
    if diffs[best_idx] <= window:
        return float(beats[best_idx]), True
    return exit_t, False


# ---------------------------------------------------------------------------
# NEW: Vocal pause detection
# ---------------------------------------------------------------------------
def _vocal_rms_curve(audio_2ch: np.ndarray, sr: int,
                     lo_hz: float = VOCAL_LO_HZ,
                     hi_hz: float = VOCAL_HI_HZ,
                     hop: int = VOCAL_RMS_HOP) -> np.ndarray:
    """Compute frame-level RMS in the vocal band (300-3400 Hz)."""
    if not SCIPY_AVAILABLE:
        mono = audio_2ch.mean(axis=0)
        n_frames = max(1, len(mono) // hop)
        rms = np.array([
            np.sqrt(np.mean(mono[i*hop:(i+1)*hop] ** 2))
            for i in range(n_frames)
        ], dtype=np.float32)
        return rms
    # Bandpass vocal band
    nyq = sr / 2.0
    lo = float(np.clip(lo_hz / nyq, 1e-4, 0.9999))
    hi = float(np.clip(hi_hz / nyq, 1e-4, 0.9999))
    sos = butter(4, [lo, hi], btype="band", output="sos")
    mono = audio_2ch.mean(axis=0).astype(np.float64)
    filtered = sosfilt(sos, mono).astype(np.float32)
    n_frames = max(1, len(filtered) // hop)
    rms = np.array([
        np.sqrt(np.mean(filtered[i*hop:(i+1)*hop] ** 2))
        for i in range(n_frames)
    ], dtype=np.float32)
    return rms


def _find_vocal_pause(path, exit_t: float, rate: float, sr: int,
                      window: float = VOCAL_PAUSE_WINDOW,
                      threshold: float = VOCAL_PAUSE_THRESH) -> tuple:
    """Look for vocal silence in [exit_t - window*rate, exit_t].
    Returns (new_exit_t, applied)."""
    scan_start = max(0.0, exit_t - window * rate)
    scan_dur_orig = exit_t - scan_start
    if scan_dur_orig < 0.5 * rate:
        return exit_t, False
    try:
        seg = dj.ffmpeg_read_segment(path, scan_start, scan_dur_orig + 0.1,
                                     sr=sr, channels=2)
    except Exception:
        return exit_t, False
    if seg.shape[1] < sr * 0.2:
        return exit_t, False

    rms = _vocal_rms_curve(seg, sr)
    if len(rms) < 3:
        return exit_t, False

    avg_rms = float(np.mean(rms))
    if avg_rms < 1e-9:
        return exit_t, False

    min_idx = int(np.argmin(rms))
    if rms[min_idx] < threshold * avg_rms:
        # Convert frame index back to original time
        frac = min_idx / max(len(rms) - 1, 1)
        new_exit_t = scan_start + frac * scan_dur_orig
        return new_exit_t, True

    return exit_t, False


# ---------------------------------------------------------------------------
# NEW: Energy arc planning
# ---------------------------------------------------------------------------
def _compute_arc_bonus(step_idx: int, n_steps: int,
                       track_energy: float,
                       arc_name: str = ARC_SHAPE) -> float:
    """Compute bonus for matching the energy arc target at this step."""
    arc = ARC_TARGETS.get(arc_name, ARC_TARGETS["club"])
    if n_steps <= 0:
        return 0.0
    # Map step to arc position
    arc_pos = step_idx * (len(arc) - 1) / max(n_steps - 1, 1)
    lo_idx = int(arc_pos)
    hi_idx = min(lo_idx + 1, len(arc) - 1)
    frac = arc_pos - lo_idx
    arc_target = arc[lo_idx] * (1 - frac) + arc[hi_idx] * frac
    bonus = ARC_BONUS_WEIGHT * (1.0 - abs(track_energy - arc_target))
    return float(bonus)


# ---------------------------------------------------------------------------
# DSP helpers (from run_slowed_reverb_render.py)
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
                too_short = raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_i) * rate_b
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
    n = min(n_ola, seg_a.shape[1] // 2, seg_b.shape[1] // 2)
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
# Enhanced render
# ---------------------------------------------------------------------------
def render_enhanced(bundle, struct_map, render_cfg_main) -> dict:
    log(f"\n  === enhanced render  seed={ANCHOR_SEED}  slowed_{BASE_TAG} ===")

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

    # --- LUFS normalization: measure & store gain per track ---
    all_paths = set()
    for _, row in route_df.iterrows():
        all_paths.add(str(row["A_path"]))
        all_paths.add(str(row["B_path"]))

    lufs_gains: Dict[str, float] = {}
    n_lufs_applied = 0
    for p in sorted(all_paths):
        ana = bundle.analyses.get(p, {})
        dur = float(ana.get("duration", 60.0))
        try:
            seg = dj.ffmpeg_read_segment(p, 0.0, min(dur, 30.0), sr=44100, channels=2)
            measured = _measure_lufs(seg, 44100)
            if np.isfinite(measured) and measured > -70.0:
                gain_db = TARGET_LUFS - measured
                lufs_gains[p] = float(10.0 ** (gain_db / 20.0))
                n_lufs_applied += 1
                log(f"    LUFS {Path(p).name[:35]}: {measured:.1f} -> {TARGET_LUFS:.0f} "
                    f"(gain {gain_db:+.1f} dB)")
            else:
                lufs_gains[p] = 1.0
        except Exception:
            lufs_gains[p] = 1.0
    log(f"  LUFS normalized: {n_lufs_applied}/{len(all_paths)} tracks")

    # --- Beat-lock + Vocal-pause: adjust exit_t per step ---
    beat_lock_log: List[dict] = []
    vocal_pause_log: List[dict] = []
    sr_render = int(render_cfg_main.sr)

    exit_t_adjusted = []
    for i in range(n_steps):
        row = route_df.iloc[i].to_dict()
        exit_t_orig = float(row["exit_t"])
        a_path = str(row["A_path"])
        ana_a = bundle.analyses.get(a_path, {})

        # Beat-lock
        beats = ana_a.get("beats")
        if beats is not None:
            beats = np.asarray(beats, dtype=np.float64)
        exit_t_bl, bl_applied = _beat_lock_exit(exit_t_orig, beats)
        beat_lock_log.append({
            "step": i + 1, "beat_locked": bl_applied,
            "exit_t_orig": round(exit_t_orig, 3),
            "exit_t_bl":   round(exit_t_bl, 3),
            "delta_sec":   round(exit_t_bl - exit_t_orig, 4),
        })

        # Vocal pause (on beat-locked exit)
        exit_t_vp, vp_applied = _find_vocal_pause(
            a_path, exit_t_bl,
            rate=1.0,  # original time, pre-slowed
            sr=sr_render,
        )
        vocal_pause_log.append({
            "step": i + 1, "vocal_pause_applied": vp_applied,
            "exit_t_in":  round(exit_t_bl, 3),
            "exit_t_out": round(exit_t_vp, 3),
            "delta_sec":  round(exit_t_vp - exit_t_bl, 4),
        })
        exit_t_adjusted.append(exit_t_vp)

    n_beat_locked = sum(1 for b in beat_lock_log if b["beat_locked"])
    n_vocal_pause = sum(1 for v in vocal_pause_log if v["vocal_pause_applied"])
    log(f"  beat_locked: {n_beat_locked}/{n_steps}")
    log(f"  vocal_pause: {n_vocal_pause}/{n_steps}")

    # --- Energy arc bonus: log per step ---
    arc = ARC_TARGETS[ARC_SHAPE]
    arc_log: List[dict] = []
    for i in range(n_steps):
        row = route_df.iloc[i].to_dict()
        b_path = str(row["B_path"])
        b_energy = float(bundle.analyses.get(b_path, {}).get("energy", 0.5))
        bonus = _compute_arc_bonus(i, n_steps, b_energy, ARC_SHAPE)
        arc_pos = i * (len(arc) - 1) / max(n_steps - 1, 1)
        lo_idx = int(arc_pos)
        hi_idx = min(lo_idx + 1, len(arc) - 1)
        frac = arc_pos - lo_idx
        arc_target = arc[lo_idx] * (1 - frac) + arc[hi_idx] * frac
        arc_log.append({
            "step": i + 1, "arc_target": round(arc_target, 3),
            "track_energy": round(b_energy, 4), "arc_bonus": round(bonus, 4),
        })
    log(f"  arc_shape: {ARC_SHAPE}  targets={arc}")

    # --- Policies, rates, dwell ---
    policies = [choose_transition_policy_musical(
        row.to_dict(), route_mode=route_mode,
        analyses=bundle.analyses) for _, row in route_df.iterrows()]

    rates_df = djc.compute_route_rates(route_df)
    rate_map_orig = dict(zip(rates_df["path"].astype(str),
                             rates_df["playback_rate"].astype(float)))
    rate_map = {k: v * SLOWED_FACTOR for k, v in rate_map_orig.items()}

    pre_rolls, post_rolls, dwell_diag = dwell_analysis(route_df, policies, rate_map)
    n_dwell_pass = sum(1 for d in dwell_diag if d["dwell_pass"])
    log(f"  dwell: {n_dwell_pass}/{len(dwell_diag)}")

    profile     = EXPRESSIVE_PROFILE
    sr          = int(render_cfg_main.sr)
    target_peak = float(getattr(render_cfg_main, "target_peak", 0.98))
    n_ola       = int(round(OLA_STITCH_SEC * sr))
    gap         = np.zeros((2, int(round(0.02 * sr))), dtype=np.float32)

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

    pieces:    List[dict] = []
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
            "monotonic_ok": mono_ok, "rewind_sec": round(overlap, 3),
        })

    def _apply_lufs_gain(audio_2ch, path):
        """Apply per-track LUFS gain to segment."""
        g = lufs_gains.get(str(path), 1.0)
        if abs(g - 1.0) < 0.001:
            return audio_2ch
        return (audio_2ch * g).astype(np.float32)

    # Intro
    r0      = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[str(r0["A_path"])])
    intro_end   = max(0.0, exit_t_adjusted[0] - pre_rolls[0] * rate_a0)
    intro_start = max(0.0, intro_end - 25.0 * rate_a0)
    intro = _read_interval(r0["A_path"], intro_start, intro_end, rate_a0, sr)
    intro = _apply_lufs_gain(intro, r0["A_path"])
    if intro.shape[1] > 0:
        add_piece(intro, "ola")       # intro→first trans via OLA
        record_seg("intro", r0["A_path"], Path(str(r0["A_path"])).name,
                   intro_start, intro_end, intro.shape[1] / sr, rate_a0)
    set_cursor(str(r0["A_path"]), intro_end)

    n_effects_applied = 0
    n_drop_applied    = 0
    for i in range(n_steps):
        row     = route_df.iloc[i].to_dict()
        rate_a  = float(rate_map[str(row["A_path"])])
        rate_b  = float(rate_map[str(row["B_path"])])
        exit_t  = exit_t_adjusted[i]          # <<< enhanced exit_t
        entry_t = float(row["entry_t"])
        score2  = float(row.get("score2", 0.0))
        bpm_a   = float(row.get("bpm_a", 128.0))
        bpm_b   = float(row.get("bpm_b", 128.0))
        bpm_diff    = abs(bpm_a - bpm_b)
        energy_jump = float(row.get("energy_jump", 0.0))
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
        a_seg   = _apply_lufs_gain(a_seg, row["A_path"])
        set_cursor(str(row["A_path"]), a_start + a_heard * rate_a)
        record_seg("trans_a", row["A_path"], a_title, a_start,
                   a_start + a_heard * rate_a, a_heard, rate_a)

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
        b_seg = _apply_lufs_gain(b_seg, row["B_path"])
        set_cursor(str(row["B_path"]), b_read_from + b_heard * rate_b)
        record_seg("trans_b", row["B_path"], b_title,
                   entry_t, entry_t + b_heard * rate_b, b_heard, rate_b)

        if _should_apply_precue(eff_pre):
            ramp_sec = float(PRECUE_CFG["duck_ramp_sec"])
            duck_db  = float(PRECUE_CFG["duck_db"])
            if eff_pre >= ramp_sec + 0.1:
                a_seg = _apply_precue_duck(a_seg, duck_db, ramp_sec, eff_pre, sr)

        effect_type = choose_effect(energy_jump, score2, bpm_diff, style, step_index=i)
        if effect_type:
            position = EFFECT_POSITION_MAP.get(effect_type, "between")
            try:
                a_seg, b_seg = apply_effect_to_transition(
                    a_seg, b_seg, effect_type, sr, position)
                n_effects_applied += 1
            except Exception as exc:
                log(f"  [effect ERR] step {i+1}: {exc}")

        trans = crossfade_v615(style, a_seg, b_seg, fade_sec, sr, profile)
        add_piece(trans.astype(np.float32), "ola")  # trans→next via OLA

        if i < n_steps - 1:
            nrow = route_df.iloc[i + 1].to_dict()
            if str(row["B_path"]) == str(nrow["A_path"]):
                body_start = get_cursor(str(row["B_path"]))
                body_end   = exit_t_adjusted[i + 1] - pre_rolls[i + 1] * rate_b
                if body_end - body_start > 1.0:
                    body = _read_interval(row["B_path"], body_start, body_end, rate_b, sr)
                    body = _apply_lufs_gain(body, row["B_path"])
                    if body.shape[1] > 0:
                        set_last_join("ola")
                        add_piece(body, "ola")
                        record_seg("body", row["B_path"], b_title,
                                   body_start, body_end, body.shape[1] / sr, rate_b)
                        set_cursor(str(row["B_path"]), body_end)

    # Outro
    rl        = route_df.iloc[-1].to_dict()
    rate_last = float(rate_map[str(rl["B_path"])])
    outro_start = get_cursor(str(rl["B_path"]))
    outro = _read_exact(rl["B_path"], outro_start, 15.0, rate_last, sr)
    outro = _apply_lufs_gain(outro, rl["B_path"])
    if outro.shape[1] > 0:
        add_piece(outro, "ola")       # last piece, join_after unused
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
    dur_sec = mix.shape[1] / sr

    cs_df   = pd.DataFrame(cont_segs) if cont_segs else pd.DataFrame()
    n_rw    = int((cs_df["rewind_sec"] > 0.05).sum()) if not cs_df.empty else -1
    cont_ok = (n_rw == 0)

    log(f"  base mix: dur={dur_sec:.0f}s  effects:{n_effects_applied}/{n_steps}  "
        f"drop:{n_drop_applied}/{n_steps}  cont:{'PASS' if cont_ok else 'FAIL'}")

    return {
        "mix": mix, "sr": sr, "dur_sec": dur_sec,
        "cont_ok": cont_ok,
        "n_effects": n_effects_applied, "n_steps": n_steps,
        "n_drop": n_drop_applied,
        "n_lufs": n_lufs_applied, "n_tracks": len(all_paths),
        "n_beat_locked": n_beat_locked, "n_vocal_pause": n_vocal_pause,
        "beat_lock_log": beat_lock_log,
        "vocal_pause_log": vocal_pause_log,
        "arc_log": arc_log,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    log("=" * 60)
    log(f"run_enhanced_render  seed={ANCHOR_SEED}  factor={SLOWED_FACTOR}")
    log(f"  enhancements: LUFS={TARGET_LUFS}, beat_lock, vocal_pause, arc={ARC_SHAPE}")
    log("=" * 60)

    struct_map = load_structure_map(STRUCT_MAP_CSV)
    log(f"  struct map: {len(struct_map)} tracks")
    log(f"  ffmpeg: {bool(shutil.which('ffmpeg'))}")
    log(f"  scipy: {SCIPY_AVAILABLE}  pyloudnorm: {PYLN_AVAILABLE}")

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

    # Render enhanced base mix
    result = render_enhanced(bundle, struct_map, render_cfg_main)
    mix = result["mix"]
    sr  = result["sr"]

    # Apply Schroeder reverb — medium only
    rev_tag = "medium"
    room_size = REVERB_PRESETS[rev_tag]["room_size"]
    wet       = REVERB_PRESETS[rev_tag]["wet"]
    log(f"\n  --- reverb_{rev_tag}  room_size={room_size}  wet={wet} ---")
    rev_mix = apply_reverb(mix, sr, room_size=room_size, wet=wet)

    out_wav = OUT_RENDERS / f"{PREFIX}_v2_seed{ANCHOR_SEED}.wav"
    sf.write(out_wav, rev_mix.T, sr)
    wav_mb  = out_wav.stat().st_size / 1024 / 1024
    dur_sec = rev_mix.shape[1] / sr
    log(f"  saved: {out_wav.name}  {wav_mb:.1f} MB  {dur_sec:.0f}s")

    # Summary CSV
    summary = {
        "variant": f"enhanced_slowed_{BASE_TAG}_reverb_{rev_tag}",
        "target_lufs": TARGET_LUFS,
        "lufs_applied": f"{result['n_lufs']}/{result['n_tracks']}",
        "beat_locked": f"{result['n_beat_locked']}/{result['n_steps']}",
        "vocal_pause": f"{result['n_vocal_pause']}/{result['n_steps']}",
        "arc_shape": ARC_SHAPE,
        "room_size": room_size, "wet": wet,
        "dur_sec": round(dur_sec, 1), "wav_mb": round(wav_mb, 1),
        "cont_ok": "PASS" if result["cont_ok"] else "FAIL",
        "out_wav": out_wav.name,
    }
    summary_csv = OUT_TABLES / f"{PREFIX}_summary_seed{ANCHOR_SEED}.csv"
    pd.DataFrame([summary]).to_csv(summary_csv, index=False, encoding="utf-8")
    log(f"\n  summary CSV: {summary_csv.name}")

    # Detailed log CSVs
    bl_csv = OUT_TABLES / f"{PREFIX}_beat_lock_seed{ANCHOR_SEED}.csv"
    pd.DataFrame(result["beat_lock_log"]).to_csv(bl_csv, index=False)
    vp_csv = OUT_TABLES / f"{PREFIX}_vocal_pause_seed{ANCHOR_SEED}.csv"
    pd.DataFrame(result["vocal_pause_log"]).to_csv(vp_csv, index=False)
    arc_csv = OUT_TABLES / f"{PREFIX}_arc_seed{ANCHOR_SEED}.csv"
    pd.DataFrame(result["arc_log"]).to_csv(arc_csv, index=False)

    # Report
    rpt_path = OUT_REPORTS / f"{PREFIX}_report_seed{ANCHOR_SEED}.md"
    with open(rpt_path, "w", encoding="utf-8") as f:
        f.write(f"# Enhanced Render Report — seed={ANCHOR_SEED}\n\n")
        f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"**Base:** slowed_{BASE_TAG}  SLOWED_FACTOR={SLOWED_FACTOR}\n")
        f.write(f"**Reverb:** Schroeder {rev_tag} (room={room_size}, wet={wet})\n")
        f.write(f"**Duration:** {dur_sec:.0f}s  ({wav_mb:.1f} MB)\n")
        f.write(f"**Continuity:** {'PASS' if result['cont_ok'] else 'FAIL'}\n\n")

        f.write("## Enhancements\n\n")
        f.write(f"| Feature | Applied | Detail |\n")
        f.write(f"|---------|---------|--------|\n")
        f.write(f"| LUFS normalization | {result['n_lufs']}/{result['n_tracks']} tracks "
                f"| target={TARGET_LUFS} LUFS |\n")
        f.write(f"| Beat-locked exits | {result['n_beat_locked']}/{result['n_steps']} steps "
                f"| window={BEAT_LOCK_WINDOW}s |\n")
        f.write(f"| Vocal pause | {result['n_vocal_pause']}/{result['n_steps']} steps "
                f"| thresh={VOCAL_PAUSE_THRESH}, window={VOCAL_PAUSE_WINDOW}s |\n")
        f.write(f"| Energy arc | {ARC_SHAPE} | {ARC_TARGETS[ARC_SHAPE]} |\n\n")

        f.write("## Beat-lock detail\n\n")
        f.write("| step | locked | exit_orig | exit_bl | delta |\n")
        f.write("|------|--------|-----------|---------|-------|\n")
        for bl in result["beat_lock_log"]:
            f.write(f"| {bl['step']} | {'Y' if bl['beat_locked'] else '-'} "
                    f"| {bl['exit_t_orig']:.2f} | {bl['exit_t_bl']:.2f} "
                    f"| {bl['delta_sec']:+.3f} |\n")

        f.write("\n## Vocal pause detail\n\n")
        f.write("| step | applied | exit_in | exit_out | delta |\n")
        f.write("|------|---------|---------|----------|-------|\n")
        for vp in result["vocal_pause_log"]:
            f.write(f"| {vp['step']} | {'Y' if vp['vocal_pause_applied'] else '-'} "
                    f"| {vp['exit_t_in']:.2f} | {vp['exit_t_out']:.2f} "
                    f"| {vp['delta_sec']:+.3f} |\n")

        f.write("\n## Energy arc detail\n\n")
        f.write("| step | arc_target | track_energy | bonus |\n")
        f.write("|------|------------|--------------|-------|\n")
        for a in result["arc_log"]:
            f.write(f"| {a['step']} | {a['arc_target']:.2f} "
                    f"| {a['track_energy']:.4f} | {a['arc_bonus']:+.4f} |\n")

        f.write(f"\n---\n\n*Generated automatically by run_enhanced_render.py*\n")

    log(f"  report: {rpt_path.name}")

    log(f"\n{'='*60}")
    log(f"DONE  enhanced render complete")
    log(f"  {out_wav.name}  {dur_sec:.0f}s  {wav_mb:.1f}MB")
    log(f"  LUFS: {result['n_lufs']}/{result['n_tracks']}  "
        f"beat_lock: {result['n_beat_locked']}/{result['n_steps']}  "
        f"vocal_pause: {result['n_vocal_pause']}/{result['n_steps']}  "
        f"arc: {ARC_SHAPE}")
    log(f"  continuity: {'PASS' if result['cont_ok'] else 'FAIL'}")
    log(f"{'='*60}")


if __name__ == "__main__":
    main()
