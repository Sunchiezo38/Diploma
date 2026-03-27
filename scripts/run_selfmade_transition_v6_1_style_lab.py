"""
run_selfmade_transition_v6_1_style_lab.py

Controlled style-lab поверх v6. Три варианта render одного маршрута:
  balanced    — осторожный, улучшенные кривые без излишней агрессии
  expressive  — заметнее фильтр-свипы, длиннее blend, bass_swap явнее
  bold        — максимально DJ-like в рамках smooth/chill

Новые DSP-функции (v2):
  phrase_fade_v2      — asymmetric power-curve: A stays loud (power<1), B enters gradually (power>1)
  filter_fade_v2      — perceptual log-curve: hold highs longer, bass arrives late
  bass_swap_v2        — pre-duck A bass before swap, later swap point, cleaner low-end
  single_phrase_blend — profile-controlled eff_pre threshold (раскрывается в expressive/bold)

Наследует: continuity (v3), dwell (v4), OLA seam stitch (v5), маршрут v6.
Не трогает v6. Тот же кэш / anchor / маршрут.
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
# Config (same as v6)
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
FILTER_CUTOFF_END   = 60

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v6_1"
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Variant profiles
# ---------------------------------------------------------------------------
PROFILES = {
    "balanced": {
        # phrase_fade_v2: asymmetric power curve
        # A: power<1 → stays loud longer.  B: power>1 → enters gradually
        "phrase_curve":    "asymmetric_gentle",   # a_pow=0.7, b_pow=1.4
        # filter_fade_v2: log sweep hold fraction
        "filter_curve":    "log_moderate",         # hold highs 40% then sweep
        # bass_swap_v2: swap point, pre-duck amount
        "bass_swap_mode":  "v2_duck70",            # swap at 65%, duck=0.15
        # single_phrase_blend: min eff_pre to allow
        "single_phrase_min_eff_pre": 2.0,          # same as v6 (step 7 still phrase_fade)
        # fade adjustments
        "fade_delta_phrase": 0.5,
        "fade_delta_filter": 0.5,
        "fade_delta_bass":   1.0,
        "fade_delta_blend":  2.0,
        "fade_max_phrase": 7.5,
        "fade_max_filter": 6.5,
        "fade_max_bass":   7.5,
        "fade_max_blend":  9.0,
    },
    "expressive": {
        "phrase_curve":    "asymmetric_expressive",  # a_pow=0.5, b_pow=1.8
        "filter_curve":    "log_strong",              # hold highs 60%
        "bass_swap_mode":  "v2_duck80",               # swap at 72%, duck=0.22
        "single_phrase_min_eff_pre": 0.8,             # step 7 (eff_pre=1.0) → single_phrase_blend!
        "fade_delta_phrase": 1.0,
        "fade_delta_filter": 1.0,
        "fade_delta_bass":   2.0,
        "fade_delta_blend":  2.5,
        "fade_max_phrase": 8.5,
        "fade_max_filter": 7.5,
        "fade_max_bass":   8.5,
        "fade_max_blend":  10.0,
    },
    "bold": {
        "phrase_curve":    "asymmetric_bold",    # a_pow=0.4, b_pow=2.5
        "filter_curve":    "log_extreme",         # hold highs 75%
        "bass_swap_mode":  "v2_full_control",     # swap at 78%, duck=0.30
        "single_phrase_min_eff_pre": 0.5,         # maximally permissive
        "fade_delta_phrase": 1.5,
        "fade_delta_filter": 1.5,
        "fade_delta_bass":   2.5,
        "fade_delta_blend":  3.0,
        "fade_max_phrase": 9.5,
        "fade_max_filter": 8.5,
        "fade_max_bass":   9.5,
        "fade_max_blend":  12.0,
    },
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
# Transition policies (verbatim from v6)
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


def choose_transition_policy_v1_ref(row: dict, route_mode: str = "smooth") -> dict:
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    if energy_jump > 0.085: return {"transition_type": "cut", "fade_sec": 0.20}
    if stretch_dev > 0.04:
        if score2 >= 1.30 and energy_jump < 0.03 and key_d <= 1:
            return {"transition_type": "micro_xfade", "fade_sec": 1.20}
        return {"transition_type": "micro_xfade", "fade_sec": 1.00}
    if (score2 >= 1.35 and key_d <= 1 and energy_jump < 0.03):
        fs = 6.0 if route_mode == "smooth" else 4.2
        return {"transition_type": "long_xfade", "fade_sec": fs}
    fs = 4.2 if route_mode == "smooth" else 3.2
    return {"transition_type": "short_xfade", "fade_sec": fs}


# ---------------------------------------------------------------------------
# Dwell analysis (verbatim from v6)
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
            "min_dwell_target_sec": MIN_BODY_SEC,
            "dwell_pass": dwell_pass, "reason": reason,
        })
    return pre_rolls, post_rolls, dwell_diag


# ---------------------------------------------------------------------------
# Audio helpers (verbatim from v6)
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


def _apply_hpf(audio: np.ndarray, cutoff_hz: float, sr: int, order: int = 2) -> np.ndarray:
    if not SCIPY_AVAILABLE or cutoff_hz <= 10: return audio
    nyq = sr / 2.0
    fc  = float(np.clip(cutoff_hz / nyq, 1e-4, 0.9999))
    sos = butter(order, fc, btype="high", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


def _apply_lpf(audio: np.ndarray, cutoff_hz: float, sr: int, order: int = 2) -> np.ndarray:
    if not SCIPY_AVAILABLE or cutoff_hz >= (sr / 2 - 10): return audio
    nyq = sr / 2.0
    fc  = float(np.clip(cutoff_hz / nyq, 1e-4, 0.9999))
    sos = butter(order, fc, btype="low", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


# ---------------------------------------------------------------------------
# DSP-функции v2 (новые в v6.1)
# ---------------------------------------------------------------------------

def _phrase_fade_v2(a_seg: np.ndarray, b_seg: np.ndarray,
                    n_fade: int, phrase_curve: str) -> np.ndarray:
    """
    Asymmetric power-curve crossfade.

    A side: cos(t*pi/2)^a_pow  — a_pow < 1 → A stays loud longer (convex decay)
    B side: sin(t*pi/2)^b_pow  — b_pow > 1 → B enters gradually (concave ramp)

    Effect: A 'holds ground' and B sneaks in rather than equal simultaneous blend.
    Volume at midpoint: A ≈ 0.84, B ≈ 0.46 (sum ≈ 1.30, slight boost — sounds natural).

    balanced:    a_pow=0.7, b_pow=1.4  (subtle)
    expressive:  a_pow=0.5, b_pow=1.8  (noticeable: A holds, B arrives late)
    bold:        a_pow=0.4, b_pow=2.5  (dramatic: A dominates until 70%, B rushes in)
    """
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0:
        return np.concatenate([a_seg, b_seg], axis=1)

    if phrase_curve == "asymmetric_gentle":
        a_pow, b_pow = 0.7, 1.4
    elif phrase_curve == "asymmetric_expressive":
        a_pow, b_pow = 0.5, 1.8
    else:  # asymmetric_bold
        a_pow, b_pow = 0.4, 2.5

    t  = np.linspace(0.0, 1.0, n, dtype=np.float32)
    fo = np.cos(t * np.pi / 2) ** a_pow   # A: stays loud
    fi = np.sin(t * np.pi / 2) ** b_pow   # B: enters gradually

    cross = a_seg[:, La-n:] * fo[None, :] + b_seg[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def _filter_fade_v2(a_seg: np.ndarray, b_seg: np.ndarray,
                    n_fade: int, sr: int, filter_curve: str) -> np.ndarray:
    """
    Perceptual log-curve filter fade.

    B enters as highs-only (HPF@1500Hz). Filter holds at maximum attenuation
    for `hold_frac` of the fade duration, then sweeps to full spectrum via
    cosine curve (fast at the end, perceptual).

    Difference from v6: linear sweep → piecewise: HOLD + cosine-sweep.
    Effect: listener hears new track's 'air' for longer, bass arrives suddenly.

    log_moderate: hold=40%  (balanced)
    log_strong:   hold=60%  (expressive — clearly DJ-like sweep)
    log_extreme:  hold=75%  (bold — bass arrives very late, dramatic impact)
    """
    if not SCIPY_AVAILABLE:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)

    if filter_curve == "log_moderate":  hold_frac = 0.40
    elif filter_curve == "log_strong":  hold_frac = 0.60
    else:                               hold_frac = 0.75  # log_extreme

    b_hpf = _apply_hpf(b_seg, FILTER_CUTOFF_START, sr, order=2)
    b_mod = b_seg.copy()
    n_eff = min(n_fade, b_seg.shape[1])
    t = np.linspace(0.0, 1.0, n_eff, dtype=np.float32)

    # Piecewise: hold at HPF, then cosine sweep to full
    sweep_t = np.clip((t - hold_frac) / max(1.0 - hold_frac, 1e-6), 0.0, 1.0)
    t_filt = np.where(
        t < hold_frac,
        np.ones_like(t),
        0.5 * (1.0 + np.cos(np.pi * sweep_t))
    ).astype(np.float32)

    b_mod[:, :n_eff] = (b_hpf[:, :n_eff] * t_filt[None, :] +
                         b_seg[:, :n_eff] * (1.0 - t_filt)[None, :])

    # A side: equal-power decay
    La = a_seg.shape[1]
    n  = min(n_fade, La, b_mod.shape[1])
    t2 = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    fo = np.cos(t2); fi = np.sin(t2)
    cross = a_seg[:, La-n:] * fo[None, :] + b_mod[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_mod[:, n:]], axis=1)


def _bass_swap_v2(a_seg: np.ndarray, b_seg: np.ndarray,
                  n_fade: int, sr: int, bass_swap_mode: str) -> np.ndarray:
    """
    Improved bass_swap with pre-duck and later swap point.

    Mids/highs: equal-power crossfade (B highs enter immediately).
    Bass:
      - A bass gently ducks during first part of fade (reduce muddiness)
      - A bass swaps out at swap_pt (later than v6's 50%)
      - B bass enters cleanly after swap_pt
      - Result: cleaner low-end, more intentional swap

    v2_duck70:       swap at 65%, pre-duck 15%  (balanced)
    v2_duck80:       swap at 72%, pre-duck 22%  (expressive — audible bass control)
    v2_full_control: swap at 78%, pre-duck 30%  (bold — A bass held very long)
    """
    if not SCIPY_AVAILABLE:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)

    a_lo = _apply_lpf(a_seg, BASS_CUTOFF_HZ, sr)
    a_hi = _apply_hpf(a_seg, BASS_CUTOFF_HZ, sr)
    b_lo = _apply_lpf(b_seg, BASS_CUTOFF_HZ, sr)
    b_hi = _apply_hpf(b_seg, BASS_CUTOFF_HZ, sr)

    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0:
        return np.concatenate([a_seg, b_seg], axis=1)

    if bass_swap_mode == "v2_duck70":
        swap_pt, pre_duck = 0.65, 0.15
    elif bass_swap_mode == "v2_duck80":
        swap_pt, pre_duck = 0.72, 0.22
    else:  # v2_full_control
        swap_pt, pre_duck = 0.78, 0.30

    t = np.linspace(0.0, 1.0, n, dtype=np.float32)

    # Mids/highs: standard equal-power (B highs come in immediately)
    a_hi_c = np.cos(t * np.pi / 2)
    b_hi_c = np.sin(t * np.pi / 2)

    # Bass swap: A ducks gently pre-swap, then exits at swap_pt
    # Pre-swap duck: A bass linearly reduced from 1.0 to (1-pre_duck)
    pre_duck_env = np.where(
        t < swap_pt,
        1.0 - pre_duck * (t / max(swap_pt, 1e-6)),
        np.zeros_like(t)
    ).astype(np.float32)
    # At swap point: cosine exit
    t_swap = np.clip((t - swap_pt) / max(1.0 - swap_pt, 1e-6), 0.0, 1.0)
    swap_exit = np.cos(t_swap * np.pi / 2).astype(np.float32)
    a_bass_c = np.where(t < swap_pt, pre_duck_env, pre_duck_env * swap_exit)

    # B bass enters cleanly after swap_pt
    b_bass_c = np.sin(t_swap * np.pi / 2)

    cross = (a_hi[:, La-n:] * a_hi_c[None, :] +
             a_lo[:, La-n:] * a_bass_c[None, :] +
             b_hi[:, :n]    * b_hi_c[None, :] +
             b_lo[:, :n]    * b_bass_c[None, :])

    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


# ---------------------------------------------------------------------------
# Style selector v6.1 (profile-aware)
# ---------------------------------------------------------------------------
def choose_style_v61(
    row: dict,
    policy: dict,
    route_mode: str,
    eff_pre: float,
    profile: dict,
) -> Tuple[str, str]:
    """
    Profile-aware style selector.
    Key difference vs v6: single_phrase_blend threshold controlled by profile.
    """
    stretch     = float(row.get("stretch_ratio", 1.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    key_dist    = float(row.get("key_distance", 1.0))
    energy_jump = float(row.get("energy_jump", 0.0))
    score2      = float(row.get("score2", 0.0))
    min_eff_blend = float(profile["single_phrase_min_eff_pre"])

    # Very clamped (cursor almost at exit) — can't support any fancy style
    if eff_pre < 0.3:
        return ("phrase_fade", f"very_constrained_eff_pre={eff_pre:.1f}s")

    # bass_swap: same key + significant energy jump
    if key_dist == 0.0 and energy_jump > 0.10:
        return ("bass_swap", f"same_key_dist=0_energy_jump={energy_jump:.3f}>0.10")

    # filter_fade: tempo mismatch
    if stretch_dev > 0.12:
        return ("filter_fade", f"stretch_dev={stretch_dev:.3f}>0.12")

    # single_phrase_blend: profile-controlled eff_pre threshold
    if score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_eff_blend:
        return ("single_phrase_blend",
                f"score2={score2:.3f}_eff_pre={eff_pre:.1f}s>={min_eff_blend:.1f}s")

    return ("phrase_fade", f"default_score2={score2:.3f}_eff_pre={eff_pre:.1f}s")


def _style_note(style: str, profile_name: str, profile: dict) -> str:
    if style == "phrase_fade":
        curve = profile["phrase_curve"]
        return f"Asymmetric power-curve [{curve}]: A holds longer, B enters gradually"
    if style == "filter_fade":
        curve = profile["filter_curve"]
        return f"Log-curve HPF sweep [{curve}]: highs held, bass arrives late"
    if style == "bass_swap":
        mode = profile["bass_swap_mode"]
        return f"Pre-duck + delayed bass swap [{mode}]: cleaner low-end control"
    if style == "single_phrase_blend":
        curve = profile["phrase_curve"]
        return f"Long asymmetric blend [{curve}]: most expressive, profile={profile_name}"
    return ""


def crossfade_by_style_v61(
    style: str,
    a_seg: np.ndarray, b_seg: np.ndarray,
    fade_sec: float, sr: int,
    profile: dict,
) -> np.ndarray:
    """Dispatcher v6.1: routes to v2 DSP functions."""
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
# Render v6.1 (single variant)
# ---------------------------------------------------------------------------
def render_v61(
    variant_name: str,
    profile: dict,
    route_df: pd.DataFrame,
    render_cfg,
    pre_rolls: List[float],
    post_rolls: List[float],
    policies: List[dict],
    route_mode: str = "smooth",
    intro_heard_sec: float = 25.0,
    outro_heard_sec: float = 15.0,
    ola_stitch_sec: float = OLA_STITCH_SEC,
    analyses: Optional[Dict] = None,
) -> Tuple[Path, pd.DataFrame, List[dict], List[dict], List[dict], List[dict]]:
    """
    Returns: (out_wav, log_df, diag_rows, cont_segs, seam_diag, style_diag)
    """
    out_wav = OUT_RENDERS / f"{PREFIX}_{variant_name}.wav"

    sr          = int(render_cfg.sr)
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))
    n_ola       = int(round(ola_stitch_sec * sr))
    gap         = np.zeros((2, int(round(0.02 * sr))), dtype=np.float32)

    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    # Fade delta/max from profile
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

    # --- INTRO ---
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

    # --- TRANSITIONS + BODIES ---
    for i in range(len(route_df)):
        row     = route_df.iloc[i].to_dict()
        rate_a  = float(rate_map[row["A_path"]])
        rate_b  = float(rate_map[row["B_path"]])
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])
        a_title = Path(str(row["A_path"])).name
        b_title = Path(str(row["B_path"])).name

        pol_new     = policies[i]
        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])

        # Clamp A to cursor
        cursor_a      = get_cursor(row["A_path"])
        ideal_a_start = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)
        eff_pre = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0

        # Choose style (profile-aware)
        style, style_reason = choose_style_v61(
            row=row, policy=pol_new, route_mode=route_mode,
            eff_pre=eff_pre, profile=profile)

        # Compute fade_sec with profile delta/max
        base_fade = float(pol_new["fade_sec"])
        fade_sec  = min(
            base_fade + fade_delta_map.get(style, 0.0),
            fade_max_map.get(style, 9.0)
        )

        clamped = (a_start > ideal_a_start + 0.1)
        if clamped:
            log(f"  [{variant_name}] [cursor-clamp] step {i+1} A={a_title[:20]}: "
                f"eff_pre={eff_pre:.1f}s [{style}]")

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

        # DJ-style crossfade v2
        trans = crossfade_by_style_v61(style, a_seg, b_seg, fade_sec, sr, profile)
        trans = trans.astype(np.float32)
        add_piece(trans, "gap")
        t_heard = trans.shape[1] / sr

        style_diag.append({
            "step": i + 1,
            "A_title": a_title[:30], "B_title": b_title[:30],
            "variant": variant_name,
            "chosen_style": style, "reason": style_reason,
            "phrase_curve": profile["phrase_curve"],
            "filter_curve": profile["filter_curve"],
            "bass_swap_mode": profile["bass_swap_mode"],
            "fade_sec_base": round(base_fade, 2),
            "fade_sec_used": round(fade_sec, 2),
            "pre_roll_used": round(pre_roll_i, 2),
            "post_roll_used": round(post_roll_i, 2),
            "eff_pre_roll": round(eff_pre, 2),
            "energy_jump": round(float(row.get("energy_jump", 0)), 4),
            "key_distance": row.get("key_distance", np.nan),
            "stretch_ratio": round(float(row.get("stretch_ratio", 1)), 4),
            "score2": round(float(row.get("score2", 0)), 4),
            "vocal_risk": pol_new.get("vocal_risk", False),
            "cursor_clamped": clamped,
            "expected_effect": _style_note(style, variant_name, profile),
            "risk": "low" if style in ("phrase_fade", "single_phrase_blend") else "medium",
            "note": f"scipy={SCIPY_AVAILABLE}",
        })

        log_rows.append({
            "kind": "transition", "variant": variant_name, "step": i + 1,
            "A_title": a_title, "B_title": b_title,
            "transition_style": style, "phrase_curve": profile["phrase_curve"],
            "filter_curve": profile["filter_curve"], "bass_swap_mode": profile["bass_swap_mode"],
            "fade_sec_base": round(base_fade, 2), "fade_sec_used": round(fade_sec, 2),
            "eff_pre_roll": round(eff_pre, 2), "post_roll_used": round(post_roll_i, 2),
            "rate_a": round(rate_a, 4), "rate_b": round(rate_b, 4),
            "energy_jump": row.get("energy_jump", np.nan),
            "key_distance": row.get("key_distance", np.nan),
            "stretch_ratio": row.get("stretch_ratio", np.nan),
            "heard_sec": round(t_heard, 2),
            "cursor_clamped": clamped,
        })
        diag_rows.append({
            "step": i+1, "variant": variant_name,
            "A_title": a_title, "B_title": b_title,
            "exit_t": round(exit_t, 2), "entry_t": round(entry_t, 2),
            "cursor_a_before": round(cursor_a, 2), "a_start_clamped": round(a_start, 2),
            "eff_pre_roll": round(eff_pre, 2), "post_roll_used": round(post_roll_i, 2),
            "chosen_style": style, "style_reason": style_reason,
            "fade_sec_base": round(base_fade, 2), "fade_sec_used": round(fade_sec, 2),
            "phrase_curve": profile["phrase_curve"],
            "filter_curve": profile["filter_curve"],
            "bass_swap_mode": profile["bass_swap_mode"],
            "reason": pol_new.get("reason", ""),
            "vocal_risk": pol_new.get("vocal_risk", False),
            "stretch_ratio": round(float(row.get("stretch_ratio", 1)), 4),
            "key_distance": row.get("key_distance", np.nan),
            "energy_jump": round(float(row.get("energy_jump", 0)), 4),
            "score2": round(float(row.get("score2", 0)), 4),
        })

        # --- BODY ---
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
                        "variant": variant_name,
                        "track_path": str(row["B_path"]), "track_title": b_title[:40],
                        "orig_position": round(body_start, 3),
                        "transition_style": style,
                        "ola_stitch_ms": ola_stitch_sec * 1000,
                        "seam_risk": "high" if post_roll_i <= 3.0 else "medium",
                    })
                    add_piece(body, "ola")
                    seam_diag.append({
                        "seam_type": "body_to_trans_a", "step": i+1,
                        "variant": variant_name,
                        "track_path": str(row["B_path"]), "track_title": b_title[:40],
                        "orig_position": round(body_end, 3),
                        "transition_style": style,
                        "ola_stitch_ms": ola_stitch_sec * 1000,
                        "seam_risk": "high" if body_h <= 3.0 else "medium",
                    })
                    log_rows.append({"kind": "body", "variant": variant_name, "track": b_title,
                                      "start_orig": round(body_start, 2),
                                      "end_orig": round(body_end, 2),
                                      "playback_rate": round(rate_b, 4),
                                      "heard_sec": round(body_h, 2)})
                    record_seg("body", row["B_path"], b_title,
                               body_start, body_end, body_h, rate_b)
                    set_cursor(row["B_path"], body_end)
            else:
                log(f"  [{variant_name}] [no-body] step {i+1} B={b_title[:20]}: "
                    f"diff={body_end-body_start:.1f}s")

    # --- OUTRO ---
    rl = route_df.iloc[-1].to_dict(); rate_last = float(rate_map[rl["B_path"]])
    last_title  = Path(str(rl["B_path"])).name
    outro_start = get_cursor(rl["B_path"])
    outro = _read_exact(rl["B_path"], outro_start, outro_heard_sec, rate_last, sr)
    if outro.shape[1] > 0:
        o_h = outro.shape[1] / sr
        outro_end = outro_start + outro_heard_sec * rate_last
        add_piece(outro, "gap")
        log_rows.append({"kind": "outro", "variant": variant_name, "track": last_title,
                          "start_orig": round(outro_start, 2),
                          "playback_rate": round(rate_last, 4), "heard_sec": round(o_h, 2)})
        record_seg("outro", rl["B_path"], last_title, outro_start, outro_end, o_h, rate_last)

    # --- Assemble ---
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

    log_df = pd.DataFrame(log_rows)
    return out_wav, log_df, diag_rows, cont_segs, seam_diag, style_diag


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log(f"  scipy available: {SCIPY_AVAILABLE}")
log(f"  variants: {list(PROFILES.keys())}")
log("  styles v2: phrase_fade_v2 | filter_fade_v2 | bass_swap_v2 | single_phrase_blend_v2")

# ---------------------------------------------------------------------------
# STEP 1 — bundle
# ---------------------------------------------------------------------------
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
    tb = traceback.format_exc()
    log(f"  FAIL:\n{tb}"); STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 2 — anchor
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# STEP 3 — route
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# STEP 4 — policies
# ---------------------------------------------------------------------------
log("=== STEP 4: policies ===")
policies_list: List[dict] = []
if artifacts is not None:
    for _, row in artifacts.route_df.iterrows():
        d = row.to_dict()
        policies_list.append(choose_transition_policy_musical(
            d, route_mode=artifacts.route_mode,
            analyses=bundle.analyses if bundle else None))

# ---------------------------------------------------------------------------
# STEP 5 — dwell analysis
# ---------------------------------------------------------------------------
log("=== STEP 5: dwell analysis ===")
pre_rolls_final:  List[float] = [PRE_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
post_rolls_final: List[float] = [POST_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
dwell_diag_rows:  List[dict]  = []
if artifacts is not None and len(policies_list) > 0:
    try:
        rates_pre = djc.compute_route_rates(artifacts.route_df)
        rm_pre    = dict(zip(rates_pre["path"], rates_pre["playback_rate"]))
        pre_rolls_final, post_rolls_final, dwell_diag_rows = dwell_analysis(
            artifacts.route_df, policies_list, rm_pre)
        n_pass = sum(1 for d in dwell_diag_rows if d["dwell_pass"])
        n_unav = sum(1 for d in dwell_diag_rows if d["unavoidable"])
        log(f"  bridge: {len(dwell_diag_rows)}  pass: {n_pass}  unavoidable: {n_unav}")
        STATUS["dwell"] = f"OK ({n_pass}/{len(dwell_diag_rows)} pass)"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["dwell"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 6 — save shared route CSVs
# ---------------------------------------------------------------------------
log("=== STEP 6: save route CSVs ===")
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

# ---------------------------------------------------------------------------
# STEP 7 — render all variants
# ---------------------------------------------------------------------------
log("=== STEP 7: render all variants ===")

variant_results: dict = {}   # variant_name → dict with acceptance data
all_style_diag:  List[dict] = []

CAN_RENDER = (
    shutil.which("ffmpeg") is not None and
    artifacts is not None and
    len(artifacts.route_df) > 0 and
    len(policies_list) > 0
)

if not shutil.which("ffmpeg"):
    log("  BLOCKED: ffmpeg not found")

for vname, vprofile in PROFILES.items():
    log(f"\n  --- variant: {vname} ---")
    vkey = f"wav_{vname}"
    if not CAN_RENDER:
        STATUS[vkey] = "SKIP"
        continue

    try:
        (out_wav, log_df, diag_rows, cont_segs, seam_diag, style_diag) = render_v61(
            variant_name=vname,
            profile=vprofile,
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
        log(f"  [{vname}] WAV: {wav_mb:.1f} MB, ~{dur_sec:.0f}s  body: {n_body}")

        for sd in style_diag:
            try:
                log(f"  [{vname}] [{sd['chosen_style']:<22}] step {sd['step']} "
                    f"{sd['A_title'][:16]} -> {sd['B_title'][:16]}"
                    f"  fade={sd['fade_sec_used']:.1f}s")
            except UnicodeEncodeError:
                pass

        # Acceptance
        cs_df = pd.DataFrame(cont_segs) if cont_segs else pd.DataFrame()
        n_rw  = int((cs_df["rewind_sec"] > 0.05).sum()) if not cs_df.empty else -1
        n_fm  = int((cs_df["monotonic_ok"] == False).sum()) if not cs_df.empty else -1
        cont_pass = (n_rw == 0 and n_fm == 0)
        seam_ok   = len(seam_diag)
        style_counts = pd.DataFrame(style_diag)["chosen_style"].value_counts().to_dict() if style_diag else {}

        variant_results[vname] = {
            "wav_mb": wav_mb, "dur_sec": dur_sec, "n_body": n_body,
            "continuity": "PASS" if cont_pass else f"FAIL({n_rw} rewinds)",
            "rewind_count": n_rw, "dwell_pass": f"{sum(1 for d in dwell_diag_rows if d['dwell_pass'])}/{len(dwell_diag_rows)}",
            "seam_stitches": seam_ok, "style_counts": style_counts,
            "log_df": log_df, "diag_rows": diag_rows,
            "cont_segs": cont_segs, "seam_diag": seam_diag, "style_diag": style_diag,
        }
        all_style_diag.extend(style_diag)
        STATUS[vkey] = f"OK ({wav_mb:.1f} MB, ~{dur_sec:.0f}s, continuity={'PASS' if cont_pass else 'FAIL'})"

        # Save per-variant CSVs
        log_df.to_csv(OUT_TABLES / f"{PREFIX}_{vname}_render_log.csv", index=False, encoding="utf-8")
        if diag_rows:
            pd.DataFrame(diag_rows).to_csv(
                OUT_TABLES / f"{PREFIX}_{vname}_transition_diagnostics.csv", index=False, encoding="utf-8")
        if cont_segs:
            pd.DataFrame(cont_segs).to_csv(
                OUT_TABLES / f"{PREFIX}_{vname}_continuity_segments.csv", index=False, encoding="utf-8")
        if seam_diag:
            pd.DataFrame(seam_diag).to_csv(
                OUT_TABLES / f"{PREFIX}_{vname}_seam_diagnostics.csv", index=False, encoding="utf-8")
        if style_diag:
            pd.DataFrame(style_diag).to_csv(
                OUT_TABLES / f"{PREFIX}_{vname}_style_diagnostics.csv", index=False, encoding="utf-8")

    except Exception:
        tb = traceback.format_exc()
        log(f"  [{vname}] FAIL:\n{tb}")
        STATUS[vkey] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 8 — cross-variant comparison tables
# ---------------------------------------------------------------------------
log("=== STEP 8: comparison tables ===")

# style_comparison: one row per step, columns per variant
if all_style_diag:
    try:
        sd_df = pd.DataFrame(all_style_diag)
        steps = sorted(sd_df["step"].unique())
        vnames = list(PROFILES.keys())

        comp_rows = []
        for step in steps:
            step_data = sd_df[sd_df["step"] == step]
            row_dict = {"step": step}
            # Common fields from first variant
            first = step_data.iloc[0].to_dict()
            row_dict["A_title"]      = first["A_title"]
            row_dict["B_title"]      = first["B_title"]
            row_dict["eff_pre_roll"] = first["eff_pre_roll"]
            row_dict["energy_jump"]  = first["energy_jump"]
            row_dict["key_distance"] = first["key_distance"]
            row_dict["stretch_ratio"]= first["stretch_ratio"]
            row_dict["score2"]       = first["score2"]
            for vn in vnames:
                vrow = step_data[step_data["variant"] == vn]
                if len(vrow) == 0:
                    for col in ["chosen_style","fade_sec_used","phrase_curve",
                                "filter_curve","bass_swap_mode","expected_effect","risk"]:
                        row_dict[f"{vn}_{col}"] = ""
                else:
                    vr = vrow.iloc[0].to_dict()
                    row_dict[f"{vn}_chosen_style"]   = vr["chosen_style"]
                    row_dict[f"{vn}_fade_sec_used"]  = vr["fade_sec_used"]
                    row_dict[f"{vn}_phrase_curve"]   = vr["phrase_curve"]
                    row_dict[f"{vn}_filter_curve"]   = vr["filter_curve"]
                    row_dict[f"{vn}_bass_swap_mode"] = vr["bass_swap_mode"]
                    row_dict[f"{vn}_expected_effect"]= vr["expected_effect"]
                    row_dict[f"{vn}_risk"]           = vr["risk"]
            comp_rows.append(row_dict)

        comp_df = pd.DataFrame(comp_rows)
        comp_df.to_csv(OUT_TABLES / f"{PREFIX}_style_comparison.csv", index=False, encoding="utf-8")
        log(f"  style_comparison: {len(comp_df)} steps x {len(vnames)} variants")
        STATUS["comparison"] = "OK"
    except Exception:
        tb = traceback.format_exc(); log(f"  WARN: {tb.splitlines()[-1]}")
        STATUS["comparison"] = f"FAIL: {tb.splitlines()[-1]}"

# variant_summary
if variant_results:
    try:
        # Verdict logic
        def _verdict(vname, vres):
            cont = vres["continuity"]
            if "FAIL" in cont: return "FAIL"
            counts = vres["style_counts"]
            n_fancy = counts.get("single_phrase_blend", 0) + counts.get("bass_swap", 0) + counts.get("filter_fade", 0)
            if vname == "balanced":   return "SAFE"
            if vname == "expressive": return "EXPRESSIVE"
            if vname == "bold":       return "TOO MUCH" if n_fancy == 0 else "EXPRESSIVE"
            return "SAFE"

        summary_rows = []
        for vn, vr in variant_results.items():
            summary_rows.append({
                "variant": vn,
                "continuity": vr["continuity"],
                "rewind_count": vr["rewind_count"],
                "dwell_pass": vr["dwell_pass"],
                "seam_stitches": vr["seam_stitches"],
                "n_body": vr["n_body"],
                "style_counts": str(vr["style_counts"]),
                "wav_size_mb": round(vr["wav_mb"], 1),
                "dur_sec": round(vr["dur_sec"], 0),
                "verdict": _verdict(vn, vr),
            })
        pd.DataFrame(summary_rows).to_csv(
            OUT_TABLES / f"{PREFIX}_variant_summary.csv", index=False, encoding="utf-8")
        log(f"  variant_summary: {len(summary_rows)} rows")
        STATUS["variant_summary"] = "OK"
    except Exception:
        tb = traceback.format_exc(); log(f"  WARN: {tb.splitlines()[-1]}")
        STATUS["variant_summary"] = f"FAIL: {tb.splitlines()[-1]}"

# status CSV
pd.DataFrame([{"key": k, "value": v} for k, v in STATUS.items()]).to_csv(
    OUT_TABLES / f"{PREFIX}_status.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------------------
# STEP 9 — report
# ---------------------------------------------------------------------------
log("=== STEP 9: report ===")

def _overall():
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals): return "PARTIAL"
    if all(v.startswith("OK") or v == "PASS" for v in vals): return "READY"
    return "PARTIAL"

overall  = _overall()
ts       = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed  = (datetime.now() - START_TS).total_seconds()

rep = [
    f"# {PREFIX}_report\n",
    f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
    f"**scipy:** {'available' if SCIPY_AVAILABLE else 'MISSING — filter styles fall back to equal_power'}\n",
    "## Style improvements (v2 vs v6)\n",
    "| Style | v6 implementation | v6.1 implementation |",
    "|-------|------------------|---------------------|",
    "| phrase_fade | symmetric cosine S-curve | **asymmetric power-curve** (A^pow<1 stays loud, B^pow>1 enters gradually) |",
    "| filter_fade | linear HPF sweep | **log-curve**: hold highs for 40/60/75%, fast cosine sweep to bass |",
    "| bass_swap | swap at 50%, no pre-duck | **swap at 65/72/78%**, pre-duck A bass, cleaner low-end |",
    "| single_phrase_blend | requires eff_pre≥2.0s | **profile-controlled**: balanced≥2.0, expressive≥0.8, bold≥0.5 |",
    "",
    "## Variant profiles\n",
    "| variant | phrase_curve | filter_curve | bass_swap_mode | blend_min_eff_pre |",
    "|---------|-------------|-------------|----------------|-------------------|",
]
for vn, vp in PROFILES.items():
    rep.append(f"| {vn} | {vp['phrase_curve']} | {vp['filter_curve']} "
               f"| {vp['bass_swap_mode']} | {vp['single_phrase_min_eff_pre']}s |")

rep += ["", "## Variant results\n",
        "| variant | continuity | dwell | seam | style_counts | verdict |",
        "|---------|-----------|-------|------|-------------|---------|"]
for vn, vr in variant_results.items():
    verd = summary_rows[[r for r in range(len(summary_rows)) if summary_rows[r]["variant"] == vn][0]]["verdict"] if summary_rows else "?"
    rep.append(f"| **{vn}** | {vr['continuity']} | {vr['dwell_pass']} | {vr['seam_stitches']} OLA | {vr['style_counts']} | **{verd}** |")

rep += ["", "## Style assignments per variant\n",
        "| step | A | B | balanced | expressive | bold | eff_pre | note |",
        "|------|---|---|----------|-----------|------|---------|------|"]
if all_style_diag and comp_rows:
    for cr in comp_rows:
        s = cr["step"]
        a = cr["A_title"][:12]; b = cr["B_title"][:12]
        bl = cr.get("balanced_chosen_style", "?")
        ex = cr.get("expressive_chosen_style", "?")
        bo = cr.get("bold_chosen_style", "?")
        ep = cr.get("eff_pre_roll", "?")
        note_parts = []
        if ex != bl: note_parts.append(f"expressive→{ex}")
        if bo != bl: note_parts.append(f"bold→{bo}")
        rep.append(f"| {s} | {a} | {b} | {bl} | {ex} | {bo} | {ep}s | {', '.join(note_parts)} |")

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
print(f"  SELFMADE TRANSITION V6.1 STYLE LAB: {overall}")
print("=" * 65)
for k, v in STATUS.items():
    try: print(f"  + {k:<22}: {v}")
    except: pass
print()

for vn, vr in variant_results.items():
    print(f"  [{vn}]")
    print(f"    continuity  : {vr['continuity']}")
    print(f"    dwell       : {vr['dwell_pass']}")
    print(f"    seam stitches: {vr['seam_stitches']}")
    print(f"    styles      : {vr['style_counts']}")
    print(f"    WAV         : {vr['wav_mb']:.1f} MB, ~{vr['dur_sec']:.0f}s")
    for sd in vr.get("style_diag", []):
        try:
            print(f"      step {sd['step']}  [{sd['chosen_style']:<22}]"
                  f"  fade {sd['fade_sec_base']:.0f}s->{sd['fade_sec_used']:.0f}s"
                  f"  [{sd['A_title'][:14]} -> {sd['B_title'][:14]}]")
        except UnicodeEncodeError:
            pass
    print()

print("  Output files:")
for f in [
    OUT_TABLES / f"{PREFIX}_style_comparison.csv",
    OUT_TABLES / f"{PREFIX}_variant_summary.csv",
    OUT_TABLES / f"{PREFIX}_status.csv",
    OUT_TABLES / f"{PREFIX}_route.csv",
    OUT_TABLES / f"{PREFIX}_dwell_diagnostics.csv",
]:
    exists = f.exists()
    try: print(f"    {'+'if exists else 'x'} {f}")
    except UnicodeEncodeError: pass

for vn in PROFILES:
    for suffix in ["_render_log.csv", "_style_diagnostics.csv",
                   "_transition_diagnostics.csv", "_continuity_segments.csv",
                   "_seam_diagnostics.csv"]:
        f = OUT_TABLES / f"{PREFIX}_{vn}{suffix}"
        exists = f.exists()
        try: print(f"    {'+'if exists else 'x'} {f}")
        except UnicodeEncodeError: pass
    f = OUT_RENDERS / f"{PREFIX}_{vn}.wav"
    exists = f.exists()
    try: print(f"    {'+'if exists else 'x'} {f}")
    except UnicodeEncodeError: pass

for f in [
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    exists = f.exists()
    try: print(f"    {'+'if exists else 'x'} {f}")
    except UnicodeEncodeError: pass
