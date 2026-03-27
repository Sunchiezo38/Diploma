"""
run_selfmade_transition_v6_dj_styles.py

Добавляет DJ-стили переходов поверх v5 (OLA seam fix).

Стили (render-layer only):
  phrase_fade        — мягкий косинусный S-curve, +1s к fade, вместо равномощного
  filter_fade        — B входит через HPF-sweep (highs first, открывается к басу)
  bass_swap          — раздельный кроссфейд: мид/хай сначала, бас — в середине фейда
  single_phrase_blend — расширенный косинус +2s, для высококачественных переходов
  cut_on_one         — не используется в smooth/chill (заглушка)

Логика выбора:
  - stretch_dev > 0.12 (tempo mismatch)           → filter_fade
  - key_distance == 0.0 AND energy_jump > 0.10    → bass_swap
  - score2 >= 1.20, key_dist<=2, energy_jump<0.05 → single_phrase_blend (если не clamped)
  - всё остальное smooth/chill                    → phrase_fade

Наследует: continuity (v3), dwell (v4), OLA seam stitch (v5).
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

BASS_CUTOFF_HZ    = 200    # LP/HP split для bass_swap
FILTER_CUTOFF_START = 1500 # HPF стартовый cutoff для filter_fade (Hz)
FILTER_CUTOFF_END   = 60   # куда открывается HPF sweep (Hz)

STYLE_FADE_DELTA = {
    "phrase_fade":         1.0,
    "filter_fade":         0.0,
    "bass_swap":           2.0,
    "single_phrase_blend": 2.0,
    "cut_on_one":          0.0,
}
STYLE_FADE_MAX = {
    "phrase_fade":         7.0,
    "filter_fade":         6.0,
    "bass_swap":           7.0,
    "single_phrase_blend": 9.0,
    "cut_on_one":          0.5,
}

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v6"
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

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
# Transition policies (same musical policy as v2-v5)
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
    chroma      = float(row.get("chroma_sim", 0.8))
    timbre      = float(row.get("timbre_sim", 0.8))
    boundary    = float(row.get("boundary_bonus", 0.3))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    if energy_jump > 0.085: return {"transition_type": "cut", "fade_sec": 0.20}
    if stretch_dev > 0.04:
        if score2 >= 1.30 and energy_jump < 0.03 and key_d <= 1:
            return {"transition_type": "micro_xfade", "fade_sec": 1.20}
        return {"transition_type": "micro_xfade", "fade_sec": 1.00}
    if (score2 >= 1.35 and chroma >= 0.92 and timbre >= 0.92 and key_d <= 1
            and energy_jump < 0.03 and boundary >= 0.45):
        fs = 4.0 if route_mode == "club" else (6.0 if route_mode == "smooth" else 4.5)
        return {"transition_type": "long_xfade", "fade_sec": fs}
    fs = 4.2 if route_mode == "smooth" else 3.2
    return {"transition_type": "short_xfade", "fade_sec": fs}


# ---------------------------------------------------------------------------
# DJ style selector
# ---------------------------------------------------------------------------
def choose_transition_style(
    row: dict,
    policy: dict,
    route_mode: str,
    eff_pre: float,
) -> Tuple[str, str]:
    """
    Returns (style_name, reason).
    """
    stretch     = float(row.get("stretch_ratio", 1.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    key_dist    = float(row.get("key_distance", 1.0))
    energy_jump = float(row.get("energy_jump", 0.0))
    score2      = float(row.get("score2", 0.0))
    vocal_risk  = bool(policy.get("vocal_risk", False))

    # Constraint: very short effective pre-roll = cursor-clamped, can't do fancy
    if eff_pre < 2.0:
        return ("phrase_fade",
                f"constrained_eff_pre={eff_pre:.1f}s_cursor_clamped")

    # Non-smooth modes could use cut_on_one, but our mode is always smooth
    if route_mode not in ("smooth", "chill", "rap"):
        if energy_jump > 0.15 and not vocal_risk:
            return ("cut_on_one", "high_energy_non_smooth")

    # bass_swap: same key (key_dist=0) + significant energy jump
    if key_dist == 0.0 and energy_jump > 0.10:
        return ("bass_swap",
                f"same_key(dist=0)_energy_jump={energy_jump:.3f}>0.10")

    # filter_fade: noticeable tempo mismatch (masks phase confusion)
    if stretch_dev > 0.12:
        return ("filter_fade",
                f"tempo_mismatch_stretch_dev={stretch_dev:.3f}>0.12")

    # single_phrase_blend: high quality, clean, smooth
    if score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05:
        return ("single_phrase_blend",
                f"high_score2={score2:.3f}_clean_key={key_dist:.0f}")

    # default for smooth/chill
    return ("phrase_fade",
            f"default_smooth_score2={score2:.3f}")


# ---------------------------------------------------------------------------
# Dwell analysis (from v4, unchanged)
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
        B_path   = str(row_i["B_path"])
        B_title  = Path(B_path).name
        entry_t  = float(row_i["entry_t"])
        next_exit_t = float(row_ip1["exit_t"])
        rate_b   = float(rate_map[B_path])
        fade_i   = float(policies[i]["fade_sec"])
        raw_dwell = next_exit_t - entry_t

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
            post_rolls[i]    = used_post
            pre_rolls[i + 1] = used_pre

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
    rate = max(1e-4, float(rate))
    start_orig = max(0.0, float(start_orig))
    end_orig   = max(start_orig, float(end_orig))
    orig_dur   = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6: return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    return dj.time_stretch_best_effort(seg, rate=rate, sr=sr).astype(np.float32)


# ---------------------------------------------------------------------------
# OLA stitch (v5 seam fix)
# ---------------------------------------------------------------------------
def _ola_join(seg_a, seg_b, n_ola):
    n = min(n_ola, seg_a.shape[1], seg_b.shape[1])
    if n <= 0: return np.concatenate([seg_a, seg_b], axis=1)
    t = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    fo = np.cos(t); fi = np.sin(t)
    ov = seg_a[:, -n:] * fo[None, :] + seg_b[:, :n] * fi[None, :]
    return np.concatenate([seg_a[:, :-n], ov, seg_b[:, n:]], axis=1)


# ---------------------------------------------------------------------------
# Filter utilities (for filter_fade and bass_swap)
# ---------------------------------------------------------------------------
def _apply_hpf(audio: np.ndarray, cutoff_hz: float, sr: int, order: int = 2) -> np.ndarray:
    if not SCIPY_AVAILABLE or cutoff_hz <= 10:
        return audio
    nyq = sr / 2.0
    fc  = float(np.clip(cutoff_hz / nyq, 1e-4, 0.9999))
    sos = butter(order, fc, btype="high", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


def _apply_lpf(audio: np.ndarray, cutoff_hz: float, sr: int, order: int = 2) -> np.ndarray:
    if not SCIPY_AVAILABLE or cutoff_hz >= (sr / 2 - 10):
        return audio
    nyq = sr / 2.0
    fc  = float(np.clip(cutoff_hz / nyq, 1e-4, 0.9999))
    sos = butter(order, fc, btype="low", output="sos")
    return sosfilt(sos, audio.astype(np.float64), axis=1).astype(np.float32)


# ---------------------------------------------------------------------------
# DJ-style crossfade functions
# ---------------------------------------------------------------------------
def _cosine_s_xfade(a_seg: np.ndarray, b_seg: np.ndarray, n_fade: int) -> np.ndarray:
    """
    phrase_fade / single_phrase_blend:
    Мягкий S-curve (Hann/cosine) кроссфейд.
    fo = 0.5*(1+cos(pi*t))  [1→0 медленно]
    fi = 0.5*(1-cos(pi*t))  [0→1 медленно]
    Более музыкальный вход/выход, чем равномощный.
    """
    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0:
        return np.concatenate([a_seg, b_seg], axis=1)
    t  = np.linspace(0.0, 1.0, n, dtype=np.float32)
    fo = 0.5 * (1.0 + np.cos(np.pi * t))
    fi = 0.5 * (1.0 - np.cos(np.pi * t))
    cross = a_seg[:, La-n:] * fo[None, :] + b_seg[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def _filter_fade_xfade(
    a_seg: np.ndarray, b_seg: np.ndarray, n_fade: int,
    sr: int, cutoff_start: float = FILTER_CUTOFF_START,
) -> np.ndarray:
    """
    filter_fade: B входит через HPF (только верха), который линейно открывается до полного спектра.
    Маскирует фазовую несвязность при tempo mismatch.
    Fade A: стандартный равномощный.
    Fade B: от HPF@cutoff_start до full spectrum.
    """
    if not SCIPY_AVAILABLE:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)

    # HPF версия B (только верха)
    b_hpf = _apply_hpf(b_seg, cutoff_start, sr, order=2)

    # В fade-регионе B_modified плавно переходит от HPF к full
    b_mod = b_seg.copy()
    n_eff = min(n_fade, b_seg.shape[1])
    t_filt = np.linspace(1.0, 0.0, n_eff, dtype=np.float32)  # 1=HPF, 0=full
    b_mod[:, :n_eff] = (b_hpf[:, :n_eff] * t_filt[None, :] +
                         b_seg[:, :n_eff] * (1.0 - t_filt)[None, :])

    # A side: стандартный equal-power
    La = a_seg.shape[1]
    n  = min(n_fade, La, b_mod.shape[1])
    t2 = np.linspace(0.0, np.pi / 2, n, dtype=np.float32)
    fo = np.cos(t2); fi = np.sin(t2)
    cross = a_seg[:, La-n:] * fo[None, :] + b_mod[:, :n] * fi[None, :]
    return np.concatenate([a_seg[:, :La-n], cross, b_mod[:, n:]], axis=1)


def _bass_swap_xfade(
    a_seg: np.ndarray, b_seg: np.ndarray, n_fade: int,
    sr: int, bass_cutoff: float = BASS_CUTOFF_HZ,
) -> np.ndarray:
    """
    bass_swap:
    - Mids/highs: равномощный кроссфейд на всём fade-окне (B highs enters first)
    - Bass: A bass держится первые 50% fade, затем плавно уступает B bass
    Работает лучше всего при key_dist=0 (те же ноты в басу).
    """
    if not SCIPY_AVAILABLE:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)

    a_lo = _apply_lpf(a_seg, bass_cutoff, sr)
    a_hi = _apply_hpf(a_seg, bass_cutoff, sr)
    b_lo = _apply_lpf(b_seg, bass_cutoff, sr)
    b_hi = _apply_hpf(b_seg, bass_cutoff, sr)

    La, Lb = a_seg.shape[1], b_seg.shape[1]
    n = min(n_fade, La, Lb)
    if n <= 0:
        return np.concatenate([a_seg, b_seg], axis=1)

    t = np.linspace(0.0, 1.0, n, dtype=np.float32)

    # Mids/highs: equal-power кроссфейд (B highs comes in first)
    a_hi_c = np.cos(t * np.pi / 2)
    b_hi_c = np.sin(t * np.pi / 2)

    # Bass: A держится, B входит в конце fade
    # t < 0.5: A_bass=1, B_bass=0
    # t 0.5→1: A_bass: 1→0 (cos), B_bass: 0→1 (sin)
    t2       = np.clip((t - 0.5) * 2.0, 0.0, 1.0)
    a_bass_c = np.cos(t2 * np.pi / 2)
    b_bass_c = np.sin(t2 * np.pi / 2)

    cross = (a_hi[:, La-n:] * a_hi_c[None, :] +
             a_lo[:, La-n:] * a_bass_c[None, :] +
             b_hi[:, :n]    * b_hi_c[None, :] +
             b_lo[:, :n]    * b_bass_c[None, :])

    return np.concatenate([a_seg[:, :La-n], cross, b_seg[:, n:]], axis=1)


def crossfade_by_style(
    style: str,
    a_seg: np.ndarray, b_seg: np.ndarray,
    fade_sec: float, sr: int,
) -> np.ndarray:
    """Dispatcher: вызывает нужную функцию кроссфейда по стилю."""
    n_fade = int(round(fade_sec * sr))
    if style == "phrase_fade":
        return _cosine_s_xfade(a_seg, b_seg, n_fade)
    elif style == "single_phrase_blend":
        return _cosine_s_xfade(a_seg, b_seg, n_fade)
    elif style == "filter_fade":
        return _filter_fade_xfade(a_seg, b_seg, n_fade, sr)
    elif style == "bass_swap":
        return _bass_swap_xfade(a_seg, b_seg, n_fade, sr)
    elif style == "cut_on_one":
        # Hard cut: minimal fade 20ms to prevent click
        n_tiny = min(int(0.02 * sr), a_seg.shape[1], b_seg.shape[1])
        t = np.linspace(0, np.pi/2, n_tiny, dtype=np.float32)
        fo = np.cos(t); fi = np.sin(t)
        La = a_seg.shape[1]
        cross = a_seg[:, La-n_tiny:] * fo[None, :] + b_seg[:, :n_tiny] * fi[None, :]
        return np.concatenate([a_seg[:, :La-n_tiny], cross, b_seg[:, n_tiny:]], axis=1)
    else:
        return dj.equal_power_crossfade(a_seg, b_seg, n=n_fade)


# ---------------------------------------------------------------------------
# V6 Render
# ---------------------------------------------------------------------------
def render_v6(
    route_df: pd.DataFrame,
    render_cfg,
    out_wav: Path,
    pre_rolls: List[float],
    post_rolls: List[float],
    policies: List[dict],
    route_mode: str = "smooth",
    intro_heard_sec: float = 25.0,
    outro_heard_sec: float = 15.0,
    ola_stitch_sec: float = OLA_STITCH_SEC,
    analyses: Optional[Dict] = None,
) -> Tuple[Path, pd.DataFrame, pd.DataFrame, List[dict], List[dict], List[dict], List[dict]]:
    """
    Returns: (out_wav, log_df, rates_df, diag_rows, cont_segs, seam_diag, style_diag)
    """
    if len(route_df) == 0:
        raise ValueError("route_df is empty")

    sr          = int(render_cfg.sr)
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))
    n_ola       = int(round(ola_stitch_sec * sr))
    gap         = np.zeros((2, int(round(0.02 * sr))), dtype=np.float32)

    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    cursors: Dict[str, float] = {}
    def get_cursor(p):  return cursors.get(str(p), 0.0)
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
                          "start_orig": round(intro_start,2), "end_orig": round(intro_end,2),
                          "playback_rate": round(rate_a0,4), "heard_sec": round(h_intro,2)})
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

        pol_new  = policies[i]
        pol_old  = choose_transition_policy_v1_ref(row, route_mode=route_mode)
        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])

        # --- A-side: clamp to cursor ---
        cursor_a      = get_cursor(row["A_path"])
        ideal_a_start = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)
        eff_pre = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0

        # --- Choose DJ style (needs eff_pre to check cursor-clamp constraint) ---
        style, style_reason = choose_transition_style(
            row=row, policy=pol_new, route_mode=route_mode, eff_pre=eff_pre)

        # Compute final fade_sec: base + style delta, capped at style max
        base_fade = float(pol_new["fade_sec"])
        fade_sec  = min(base_fade + STYLE_FADE_DELTA.get(style, 0.0),
                        STYLE_FADE_MAX.get(style, 9.0))

        clamped = (a_start > ideal_a_start + 0.1)
        if clamped:
            log(f"  [cursor-clamp] step {i+1} A={a_title[:20]}: "
                f"ideal={ideal_a_start:.1f} clamped={a_start:.1f} eff_pre={eff_pre:.1f}s "
                f"[{style}]")

        a_heard    = eff_pre + fade_sec
        a_seg      = _read_exact(row["A_path"], a_start, a_heard, rate_a, sr)
        a_orig_end = a_start + a_heard * rate_a
        set_cursor(row["A_path"], a_orig_end)
        record_seg("trans_a", row["A_path"], a_title, a_start, a_orig_end, a_heard, rate_a)

        # --- B-side ---
        b_heard    = post_roll_i + fade_sec
        b_seg      = _read_exact(row["B_path"], entry_t, b_heard, rate_b, sr)
        b_orig_end = entry_t + b_heard * rate_b
        set_cursor(row["B_path"], b_orig_end)
        record_seg("trans_b", row["B_path"], b_title, entry_t, b_orig_end, b_heard, rate_b)

        # --- DJ-style crossfade ---
        trans = crossfade_by_style(style, a_seg, b_seg, fade_sec, sr).astype(np.float32)
        add_piece(trans, "gap")
        t_heard = trans.shape[1] / sr

        # Log style diagnostics
        style_diag.append({
            "step": i + 1,
            "A_title": a_title[:30], "B_title": b_title[:30],
            "chosen_style": style, "reason": style_reason,
            "fade_sec_base": round(base_fade, 2),
            "fade_sec_used": round(fade_sec, 2),
            "pre_roll_used": round(pre_roll_i, 2),
            "post_roll_used": round(post_roll_i, 2),
            "has_bass_swap":    style == "bass_swap",
            "has_filter_sweep": style == "filter_fade",
            "has_cut_on_one":   style == "cut_on_one",
            "scipy_active":     SCIPY_AVAILABLE,
            "energy_jump":      round(float(row.get("energy_jump", 0)), 4),
            "key_distance":     row.get("key_distance", np.nan),
            "stretch_ratio":    round(float(row.get("stretch_ratio", 1)), 4),
            "score2":           round(float(row.get("score2", 0)), 4),
            "vocal_risk":       pol_new.get("vocal_risk", False),
            "cursor_clamped":   clamped,
            "eff_pre_roll":     round(eff_pre, 2),
            "expected_risk":    "low" if style in ("phrase_fade","single_phrase_blend") else "medium",
            "note": (
                "S-curve cosine fade, softer entry/exit" if style == "phrase_fade" else
                "HPF sweep: B enters as highs-only, filter opens" if style == "filter_fade" else
                "Bass held by A; B mids/highs enter first, bass swaps in second half" if style == "bass_swap" else
                "Extended S-curve blend, longest overlap, most musical" if style == "single_phrase_blend" else
                "Hard cut on downbeat (not used in smooth/chill)" if style == "cut_on_one" else "")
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
            "stretch_ratio": row.get("stretch_ratio", np.nan),
            "heard_sec": round(t_heard, 2),
            "cursor_clamped": clamped,
        })
        diag_rows.append({
            "step": i+1, "A_title": a_title, "B_title": b_title,
            "exit_t": round(exit_t,2), "entry_t": round(entry_t,2),
            "cursor_a_before": round(cursor_a,2), "a_start_clamped": round(a_start,2),
            "eff_pre_roll": round(eff_pre,2), "post_roll_used": round(post_roll_i,2),
            "chosen_style": style, "style_reason": style_reason,
            "old_transition_type": pol_old["transition_type"],
            "old_fade_sec": pol_old["fade_sec"],
            "new_transition_type": pol_new["transition_type"],
            "new_fade_sec": round(fade_sec, 2),
            "reason": pol_new.get("reason",""),
            "vocal_risk": pol_new.get("vocal_risk", False),
            "stretch_ratio": round(float(row.get("stretch_ratio",1)),4),
            "key_distance": row.get("key_distance", np.nan),
            "energy_jump": round(float(row.get("energy_jump",0)),4),
            "score2": round(float(row.get("score2",0)),4),
        })

        # --- BODY ---
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i+1].to_dict()
            if str(row["B_path"]) != str(next_row["A_path"]):
                continue
            body_start = get_cursor(row["B_path"])
            body_end   = float(next_row["exit_t"]) - pre_rolls[i+1] * rate_b
            if body_end - body_start > 1.0:
                body = _read_interval(row["B_path"], body_start, body_end, rate_b, sr)
                if body.shape[1] > 0:
                    body_h = body.shape[1] / sr
                    # V5 OLA seam fix: no edge fades, OLA stitch instead of gap
                    set_last_join("ola")
                    seam_diag.append({
                        "seam_type": "trans_b_to_body", "step": i+1,
                        "track_path": str(row["B_path"]), "track_title": b_title[:40],
                        "orig_position": round(body_start, 3),
                        "transition_style": style, "ola_stitch_ms": ola_stitch_sec * 1000,
                        "seam_risk": "high" if post_roll_i <= 3.0 else "medium",
                    })
                    add_piece(body, "ola")
                    seam_diag.append({
                        "seam_type": "body_to_trans_a", "step": i+1,
                        "track_path": str(row["B_path"]), "track_title": b_title[:40],
                        "orig_position": round(body_end, 3),
                        "transition_style": style, "ola_stitch_ms": ola_stitch_sec * 1000,
                        "seam_risk": "high" if body_h <= 3.0 else "medium",
                    })
                    log_rows.append({"kind": "body", "track": b_title,
                                      "start_orig": round(body_start,2),
                                      "end_orig": round(body_end,2),
                                      "playback_rate": round(rate_b,4),
                                      "heard_sec": round(body_h,2)})
                    record_seg("body", row["B_path"], b_title,
                               body_start, body_end, body_h, rate_b)
                    set_cursor(row["B_path"], body_end)
            else:
                log(f"  [no-body] step {i+1} B={b_title[:20]}: diff={body_end-body_start:.1f}s")

    # --- OUTRO ---
    rl = route_df.iloc[-1].to_dict(); rate_last = float(rate_map[rl["B_path"]])
    last_title = Path(str(rl["B_path"])).name
    outro_start = get_cursor(rl["B_path"])
    outro = _read_exact(rl["B_path"], outro_start, outro_heard_sec, rate_last, sr)
    if outro.shape[1] > 0:
        o_h = outro.shape[1] / sr
        outro_end = outro_start + outro_heard_sec * rate_last
        add_piece(outro, "gap")
        log_rows.append({"kind": "outro", "track": last_title,
                          "start_orig": round(outro_start,2),
                          "playback_rate": round(rate_last,4), "heard_sec": round(o_h,2)})
        record_seg("outro", rl["B_path"], last_title, outro_start, outro_end, o_h, rate_last)

    # --- Assemble mix ---
    result = pieces_meta[0]["audio"]
    for k in range(1, len(pieces_meta)):
        audio_k = pieces_meta[k]["audio"]
        join    = pieces_meta[k-1]["join_after"]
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
    return out_wav, log_df, djc.compute_route_rates(route_df), diag_rows, cont_segs, seam_diag, style_diag


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log(f"  scipy available: {SCIPY_AVAILABLE}")
log("  DJ styles: phrase_fade | filter_fade | bass_swap | single_phrase_blend")

# STEP 1 — bundle
log("=== STEP 1: bundle ===")
bundle = None; render_cfg_v6 = None
try:
    smoke_cfg = RegistryBootstrapConfig(
        cache_dir_relative=Path("data")/"registry"/"selfmade_v2_cache",
        out_dir_relative=Path("data")/"registry"/"selfmade_v2_outputs",
        prefer_self_made=True, self_made_only=True,
        self_made_index_path=SELF_MADE_INDEX,
        selfmade_genres=[], limit_tracks=LIMIT_TRACKS, reuse_cache=True,
    )
    analysis_cfg = dj.AnalysisConfig(
        sr_analysis=22050, max_sec_analysis=MAX_SEC_ANALYSIS,
        fade_sec=8.0, candidate_window_sec=48.0, local_context_sec=6.0,
    )
    render_cfg_v6 = dj.RenderConfig(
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

# STEP 2 — anchor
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

# STEP 3 — route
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
        log(f"  exit_t:  {[round(float(rdf.iloc[i]['exit_t']),1) for i in range(len(rdf))]}")
        log(f"  entry_t: {[round(float(rdf.iloc[i]['entry_t']),1) for i in range(len(rdf))]}")
        STATUS["route"] = f"OK ({len(rdf)} transitions, mode={artifacts.route_mode})"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["route"] = "SKIP"

# STEP 4 — policies
log("=== STEP 4: policies ===")
policies_list: List[dict] = []
if artifacts is not None:
    for _, row in artifacts.route_df.iterrows():
        d = row.to_dict()
        policies_list.append(choose_transition_policy_musical(
            d, route_mode=artifacts.route_mode,
            analyses=bundle.analyses if bundle else None))

# STEP 5 — dwell analysis
log("=== STEP 5: dwell analysis ===")
pre_rolls_final:  List[float] = [PRE_ROLL_DEFAULT]  * (len(artifacts.route_df) if artifacts else 0)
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

# STEP 6 — save route CSVs
log("=== STEP 6: save route CSVs ===")
if artifacts is not None:
    try:
        artifacts.route_df.to_csv(OUT_TABLES/f"{PREFIX}_route.csv", index=False, encoding="utf-8")
        artifacts.summary_df.to_csv(OUT_TABLES/f"{PREFIX}_summary.csv", index=False, encoding="utf-8")
        artifacts.candidates_df.to_csv(OUT_TABLES/f"{PREFIX}_candidates.csv", index=False, encoding="utf-8")
        if dwell_diag_rows:
            pd.DataFrame(dwell_diag_rows).to_csv(
                OUT_TABLES/f"{PREFIX}_dwell_diagnostics.csv", index=False, encoding="utf-8")
        STATUS["csv"] = "OK"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL: {tb.splitlines()[-1]}")
        STATUS["csv"] = "FAIL"

# STEP 7 — render v6
log("=== STEP 7: render v6 (DJ styles) ===")
wav_path = None
diag_rows_f: list = []; cont_segs_f: list = []
seam_diag_f: list = []; style_diag_f: list = []

if not shutil.which("ffmpeg"):
    STATUS["wav"] = "BLOCKED: ffmpeg not found"
elif artifacts is None or len(artifacts.route_df) == 0 or len(policies_list) == 0:
    STATUS["wav"] = "SKIP"
else:
    rdf = artifacts.route_df.copy()
    missing = {"exit_t", "entry_t", "A_path", "B_path"} - set(rdf.columns)
    if missing:
        STATUS["wav"] = f"BLOCKED: missing cols {missing}"
    else:
        try:
            wav_out = OUT_RENDERS / f"{PREFIX}.wav"
            log(f"  rendering {len(rdf)} transitions -> {wav_out}")
            (out_wav, log_df, rates_df,
             diag_rows_f, cont_segs_f, seam_diag_f, style_diag_f) = render_v6(
                route_df=rdf, render_cfg=render_cfg_v6, out_wav=wav_out,
                pre_rolls=pre_rolls_final, post_rolls=post_rolls_final,
                policies=policies_list, route_mode=artifacts.route_mode,
                intro_heard_sec=25.0, outro_heard_sec=15.0,
                analyses=bundle.analyses if bundle else None,
            )
            wav_mb  = out_wav.stat().st_size / 1024 / 1024
            dur_sec = float(log_df["heard_sec"].sum()) if "heard_sec" in log_df.columns else 0
            n_body  = int((log_df["kind"] == "body").sum()) if "kind" in log_df.columns else 0
            log(f"  WAV: {wav_mb:.1f} MB, ~{dur_sec:.0f}s  body: {n_body}")
            for sd in style_diag_f:
                try:
                    log(f"  [{sd['chosen_style']:<22}] step {sd['step']} "
                        f"{sd['A_title'][:16]} -> {sd['B_title'][:16]}"
                        f"  fade={sd['fade_sec_used']:.1f}s")
                except UnicodeEncodeError:
                    pass

            log_df.to_csv(OUT_TABLES/f"{PREFIX}_render_log.csv", index=False, encoding="utf-8")
            rates_df.to_csv(OUT_TABLES/f"{PREFIX}_rates.csv", index=False, encoding="utf-8")
            if diag_rows_f:
                pd.DataFrame(diag_rows_f).to_csv(
                    OUT_TABLES/f"{PREFIX}_transition_diagnostics.csv", index=False, encoding="utf-8")
            if cont_segs_f:
                pd.DataFrame(cont_segs_f).to_csv(
                    OUT_TABLES/f"{PREFIX}_continuity_segments.csv", index=False, encoding="utf-8")
            if seam_diag_f:
                pd.DataFrame(seam_diag_f).to_csv(
                    OUT_TABLES/f"{PREFIX}_seam_diagnostics.csv", index=False, encoding="utf-8")
            if style_diag_f:
                pd.DataFrame(style_diag_f).to_csv(
                    OUT_TABLES/f"{PREFIX}_style_diagnostics.csv", index=False, encoding="utf-8")
            wav_path = out_wav
            STATUS["wav"] = f"OK ({wav_mb:.1f} MB, ~{dur_sec:.0f}s)"
        except Exception:
            tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
            STATUS["wav"] = f"FAIL: {tb.splitlines()[-1]}"

# STEP 8 — acceptance checks
log("=== STEP 8: acceptance checks ===")
if cont_segs_f:
    cs = pd.DataFrame(cont_segs_f)
    n_fm = int((cs["monotonic_ok"] == False).sum())
    n_rw = int((cs["rewind_sec"] > 0.05).sum())
    n_bs = int((cs["kind"] == "body").sum())
    log(f"  total segments: {len(cs)}  body: {n_bs}")
    log(f"  monotonic_ok=False: {n_fm}  rewind>0.05s: {n_rw}")
    STATUS["continuity"] = "PASS" if n_rw == 0 and n_fm == 0 else f"FAIL ({n_rw} rewinds)"
    log(f"  CONTINUITY: {STATUS['continuity']}")

if dwell_diag_rows:
    dd = pd.DataFrame(dwell_diag_rows)
    np_ = int(dd["dwell_pass"].sum()); nb = len(dd)
    nu  = int(dd["unavoidable"].sum())
    STATUS["dwell_checks"] = f"OK ({np_}/{nb} pass, {nu} unavoidable)"
    log(f"  DWELL: {STATUS['dwell_checks']}")

if seam_diag_f:
    n_seams = len(seam_diag_f)
    STATUS["seam_fix"] = f"OK ({n_seams} OLA stitches)"
    log(f"  SEAM FIX: {STATUS['seam_fix']}")

if style_diag_f:
    sd = pd.DataFrame(style_diag_f)
    counts = sd["chosen_style"].value_counts().to_dict()
    STATUS["styles"] = f"OK {counts}"
    log(f"  STYLES: {counts}")

# STEP 9 — report
log("=== STEP 9: save report ===")


def _overall():
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals): return "PARTIAL"
    if all(v.startswith("OK") or v == "PASS" for v in vals): return "READY"
    return "PARTIAL"


overall = _overall()
ts      = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

rep = [f"# {PREFIX}_report\n",
       f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
       f"**scipy:** {'available' if SCIPY_AVAILABLE else 'MISSING — filter styles fallback to equal_power'}\n",
       "## Style assignments\n",
       "| step | A | B | style | fade_base | fade_used | reason |",
       "|------|---|---|-------|-----------|-----------|--------|"]
for sd in style_diag_f:
    rep.append(f"| {sd['step']} | {sd['A_title'][:16]} | {sd['B_title'][:16]} "
               f"| **{sd['chosen_style']}** | {sd['fade_sec_base']}s | {sd['fade_sec_used']}s "
               f"| {sd['reason'][:40]} |")

rep += ["", "## Status\n", "| key | value |", "|-----|-------|"]
for k, v in STATUS.items():
    rep.append(f"| {k} | {v} |")

if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    tracks = [str(rdf.iloc[0]["A_path"])]
    tracks.extend(rdf["B_path"].astype(str).tolist())
    rep += ["", "## Tracks\n"]
    for ii, t in enumerate(tracks, 1):
        rep.append(f"{ii}. `{Path(t).name}`")

rep += ["", "## Style notes\n",
        "- **phrase_fade**: cosine S-curve (Hann) crossfade — softer, more musical entry/exit than linear",
        "- **filter_fade**: B enters as highs-only (HPF@1500Hz), sweeps to full spectrum during fade",
        "- **bass_swap**: B mids/highs enter first (equal-power), A bass stays until fade midpoint, then swaps",
        "- **single_phrase_blend**: same S-curve as phrase_fade but +2s longer — most musical/slowest transition"]

try:
    (OUT_REPORTS/f"{PREFIX}_report.md").write_text("\n".join(rep), encoding="utf-8")
    (OUT_REPORTS/f"{PREFIX}_runtime_log.md").write_text("\n".join(LOG), encoding="utf-8")
    pd.DataFrame([{"key":k,"value":v} for k,v in STATUS.items()]).to_csv(
        OUT_TABLES/f"{PREFIX}_status.csv", index=False, encoding="utf-8")
    log("  report/runtime_log/status saved")
except Exception:
    log(f"  WARN: {traceback.format_exc().splitlines()[-1]}")

print()
print("="*60)
print(f"  SELFMADE TRANSITION V6: {overall}")
print("="*60)
for k, v in STATUS.items():
    try: print(f"  + {k:<18}: {v}")
    except: pass
print()
if style_diag_f:
    print("  DJ style assignments:")
    for sd in style_diag_f:
        try:
            print(f"    step {sd['step']}  [{sd['chosen_style']:<22}]  "
                  f"fade {sd['fade_sec_base']:.0f}s->{sd['fade_sec_used']:.0f}s  "
                  f"[{sd['A_title'][:15]} -> {sd['B_title'][:15]}]")
        except UnicodeEncodeError:
            print(f"    step {sd['step']}  [{sd['chosen_style']}]")
print()
for f in [
    OUT_TABLES/f"{PREFIX}_route.csv",
    OUT_TABLES/f"{PREFIX}_style_diagnostics.csv",
    OUT_TABLES/f"{PREFIX}_transition_diagnostics.csv",
    OUT_TABLES/f"{PREFIX}_dwell_diagnostics.csv",
    OUT_TABLES/f"{PREFIX}_continuity_segments.csv",
    OUT_TABLES/f"{PREFIX}_seam_diagnostics.csv",
    OUT_TABLES/f"{PREFIX}_render_log.csv",
    OUT_TABLES/f"{PREFIX}_status.csv",
    OUT_REPORTS/f"{PREFIX}_report.md",
    OUT_REPORTS/f"{PREFIX}_runtime_log.md",
    wav_path or (OUT_RENDERS/f"{PREFIX}.wav"),
]:
    exists = Path(f).exists() if f else False
    try:
        print(f"    {'+'if exists else 'x'} {f}")
    except UnicodeEncodeError:
        print(f"    {'+'if exists else 'x'} {str(f).encode('ascii','replace').decode()}")
