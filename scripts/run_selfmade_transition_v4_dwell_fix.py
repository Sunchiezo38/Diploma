"""
run_selfmade_transition_v4_dwell_fix.py

Добавляет minimum-dwell guard поверх cursor-based continuity (v3).

Проблема v3: 3 трека имеют body_sec = 0 (bridge-only tracks):
  - M4ND4RIN BE4TS PRODUCTION  raw_dwell=10.0s  — можно исправить рендер-патчем
  - Lee Tonya                  raw_dwell= 2.05s  — неустранимо на render-уровне
  - alt-J                      raw_dwell= 8.3s   — можно исправить рендер-патчем

Фикс: dwell-analysis pass пересчитывает per-transition post_roll / pre_roll.
Lee Tonya помечается bridge_only_track=True, unavoidable=True.

Читает E:\\Диплом, пишет в E:\\Диплом_Claude.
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

# ---------------------------------------------------------------------------
# Config — same analysis cache as v2/v3
# ---------------------------------------------------------------------------
LIMIT_TRACKS      = 60
MAX_SEC_ANALYSIS  = 90.0
ANCHOR_SEED       = 42
N_ROUTE_TRACKS    = 8
TOPN              = 15
MIN_KEEP          = 5
RETRIEVAL_K       = 120

PRE_ROLL_DEFAULT  = 6.0   # default per-transition A-side pre-roll (s)
POST_ROLL_DEFAULT = 6.0   # default per-transition B-side post-roll (s)
MIN_PRE_ROLL      = 1.0   # minimum allowed pre-roll (s)
MIN_POST_ROLL     = 2.0   # minimum allowed post-roll (s)
DESIRED_BODY_SEC  = 6.0   # target body heard (s)
MIN_BODY_SEC      = 4.0   # acceptable minimum body heard (s)

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v4"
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
# Transition policy (same as v2/v3 musical)
# ---------------------------------------------------------------------------
def choose_transition_policy_musical(row: dict, route_mode: str = "smooth",
                                     analyses: Optional[Dict] = None) -> dict:
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    chroma      = float(row.get("chroma_sim", 0.8))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))

    vocal_risk = False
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
    if score2 >= 1.35 and chroma >= 0.90 and key_d <= 1 and energy_jump < 0.04:
        return {"transition_type": "long_xfade", "fade_sec": 4.0,
                "reason": "high_score_club", "vocal_risk": vocal_risk}
    return {"transition_type": "short_xfade", "fade_sec": 3.0 if not vocal_risk else 3.5,
            "reason": "default_club", "vocal_risk": vocal_risk}


def choose_transition_policy_v1_ref(row: dict, route_mode: str = "smooth") -> dict:
    """v1 reference for diagnostics comparison."""
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    chroma      = float(row.get("chroma_sim", 0.8))
    timbre      = float(row.get("timbre_sim", 0.8))
    boundary    = float(row.get("boundary_bonus", 0.3))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    if energy_jump > 0.085:
        return {"transition_type": "cut", "fade_sec": 0.20}
    if stretch_dev > 0.04:
        if score2 >= 1.30 and energy_jump < 0.03 and key_d <= 1:
            return {"transition_type": "micro_xfade", "fade_sec": 1.20}
        return {"transition_type": "micro_xfade", "fade_sec": 1.00}
    if (score2 >= 1.35 and chroma >= 0.92 and timbre >= 0.92 and key_d <= 1
            and energy_jump < 0.03 and boundary >= 0.45):
        fs = 4.0 if route_mode == "club" else (6.0 if route_mode == "smooth" else 4.5)
        return {"transition_type": "long_xfade", "fade_sec": fs}
    fs = 4.2 if route_mode == "smooth" else (3.2 if route_mode == "rap" else 2.8)
    return {"transition_type": "short_xfade", "fade_sec": fs}


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------
def _read_exact(path: str, start_orig: float, heard_sec: float,
                rate: float, sr: int) -> np.ndarray:
    heard_sec = max(0.0, float(heard_sec))
    rate = max(1e-4, float(rate))
    if heard_sec <= 0:
        return np.zeros((2, 0), dtype=np.float32)
    orig_dur = heard_sec * rate + 0.25
    seg = dj.ffmpeg_read_segment(path, max(0.0, float(start_orig)), orig_dur, sr=sr, channels=2)
    seg_st = dj.time_stretch_best_effort(seg, rate=rate, sr=sr)
    need = int(round(heard_sec * sr))
    if seg_st.shape[1] < need:
        pad = np.zeros((seg_st.shape[0], need - seg_st.shape[1]), dtype=np.float32)
        seg_st = np.concatenate([seg_st, pad], axis=1)
    return seg_st[:, :need].astype(np.float32)


def _read_interval(path: str, start_orig: float, end_orig: float,
                   rate: float, sr: int) -> np.ndarray:
    rate = max(1e-4, float(rate))
    start_orig = max(0.0, float(start_orig))
    end_orig   = max(start_orig, float(end_orig))
    orig_dur   = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6:
        return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    return dj.time_stretch_best_effort(seg, rate=rate, sr=sr).astype(np.float32)


# ---------------------------------------------------------------------------
# Dwell analysis — computes per-transition pre_roll / post_roll
# ---------------------------------------------------------------------------
def dwell_analysis(
    route_df: pd.DataFrame,
    policies: List[dict],
    rate_map: Dict[str, float],
) -> Tuple[List[float], List[float], List[dict]]:
    """
    For each bridge track (B[i] == A[i+1]) try to give it a body segment >= MIN_BODY_SEC.
    Returns:
        pre_rolls:  list[float] length n_transitions
        post_rolls: list[float] length n_transitions
        dwell_diag: list[dict]  — one row per bridge track
    """
    n = len(route_df)
    pre_rolls  = [PRE_ROLL_DEFAULT]  * n
    post_rolls = [POST_ROLL_DEFAULT] * n
    dwell_diag: List[dict] = []

    for i in range(n - 1):
        row_i   = route_df.iloc[i].to_dict()
        row_ip1 = route_df.iloc[i + 1].to_dict()
        if str(row_i["B_path"]) != str(row_ip1["A_path"]):
            continue   # not a bridge track

        B_path   = str(row_i["B_path"])
        B_title  = Path(B_path).name
        entry_t  = float(row_i["entry_t"])
        next_exit_t = float(row_ip1["exit_t"])
        rate_b   = float(rate_map[B_path])
        fade_i   = float(policies[i]["fade_sec"])   # B-side fade at entry

        raw_dwell = next_exit_t - entry_t

        # ---- compute body with DEFAULT settings ----
        def _body_heard(post_r: float, pre_r_next: float) -> float:
            body_start = entry_t + (post_r + fade_i) * rate_b
            body_end   = next_exit_t - pre_r_next * rate_b
            return max(0.0, (body_end - body_start) / rate_b)

        body_default = _body_heard(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT)

        if body_default >= MIN_BODY_SEC:
            # Already OK with defaults
            body_sec = body_default
            dwell_pass  = True
            bridge_only = False
            reason = "ok_with_defaults"
            used_post = POST_ROLL_DEFAULT
            used_pre  = PRE_ROLL_DEFAULT
        else:
            # Check if fixable: use MIN settings and try to hit DESIRED_BODY_SEC
            body_min = _body_heard(MIN_POST_ROLL, MIN_PRE_ROLL)

            if body_min <= 0.5:
                # Fundamentally unavoidable — route-level fix needed
                body_sec    = body_min
                dwell_pass  = False
                bridge_only = True
                reason      = f"unavoidable_bridge_raw_dwell={raw_dwell:.2f}s"
                used_post   = POST_ROLL_DEFAULT  # leave defaults
                used_pre    = PRE_ROLL_DEFAULT
            else:
                # Binary search for post_roll that gives DESIRED_BODY_SEC
                # body = (next_exit - pre_r_next*rate - entry - (post_r + fade_i)*rate) / rate
                # = raw_dwell/rate - pre_r_next - post_r - fade_i
                # Solve: post_r = raw_dwell/rate - pre_r_next - fade_i - DESIRED_BODY
                target = DESIRED_BODY_SEC
                desired_post = raw_dwell / rate_b - MIN_PRE_ROLL - fade_i - target
                desired_post = max(MIN_POST_ROLL, min(POST_ROLL_DEFAULT, desired_post))
                body_with_desired = _body_heard(desired_post, MIN_PRE_ROLL)

                if body_with_desired >= MIN_BODY_SEC:
                    used_post = desired_post
                    used_pre  = MIN_PRE_ROLL
                    body_sec  = body_with_desired
                    dwell_pass  = body_sec >= MIN_BODY_SEC
                    bridge_only = body_sec < 1.0
                    reason = (f"adjusted_post={desired_post:.1f}s_pre_next={MIN_PRE_ROLL:.1f}s"
                              f"_body={body_sec:.1f}s")
                else:
                    # Best we can do with minimum settings
                    used_post = MIN_POST_ROLL
                    used_pre  = MIN_PRE_ROLL
                    body_sec  = body_min
                    dwell_pass  = body_sec >= MIN_BODY_SEC
                    bridge_only = body_sec < 1.0
                    reason = (f"min_settings_body={body_sec:.1f}s_"
                              f"(target={MIN_BODY_SEC:.0f}s_unachievable)")

            # Apply adjustments
            post_rolls[i]   = used_post
            pre_rolls[i + 1] = used_pre

        body_min_val = _body_heard(MIN_POST_ROLL, MIN_PRE_ROLL)
        dwell_diag.append({
            "step":                     i + 1,
            "track_title":              B_title[:40],
            "track_path":               B_path,
            "entry_t":                  round(entry_t, 3),
            "next_exit_t":              round(next_exit_t, 3),
            "raw_dwell_sec":            round(raw_dwell, 3),
            "body_sec_default":         round(_body_heard(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT), 2),
            "body_sec":                 round(body_sec, 2),
            "post_roll_used":           round(used_post, 2),
            "pre_roll_next_used":       round(used_pre, 2),
            "bridge_only_track":        bridge_only,
            "unavoidable":              (body_min_val <= 0.5),
            "min_dwell_target_sec":     MIN_BODY_SEC,
            "dwell_pass":               dwell_pass,
            "reason":                   reason,
        })

    return pre_rolls, post_rolls, dwell_diag


# ---------------------------------------------------------------------------
# V4 Render — cursor-based continuity + per-transition pre/post roll
# ---------------------------------------------------------------------------
def render_v4(
    route_df: pd.DataFrame,
    render_cfg,
    out_wav: Path,
    pre_rolls: List[float],
    post_rolls: List[float],
    policies: List[dict],
    route_mode: str = "smooth",
    intro_heard_sec: float = 25.0,
    outro_heard_sec: float = 15.0,
    gap_sec: float = 0.02,
    analyses: Optional[Dict] = None,
) -> Tuple[Path, pd.DataFrame, pd.DataFrame, List[dict], List[dict]]:
    """
    Cursor-based render with per-transition pre_roll / post_roll.
    Maintains continuity invariant: original-time intervals strictly non-decreasing per path.
    """
    if len(route_df) == 0:
        raise ValueError("route_df is empty")

    sr          = int(render_cfg.sr)
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))

    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    cursors: Dict[str, float] = {}

    def get_cursor(p: str) -> float:
        return cursors.get(str(p), 0.0)

    def set_cursor(p: str, orig_end: float) -> None:
        cursors[str(p)] = max(cursors.get(str(p), 0.0), orig_end)

    pieces: List[np.ndarray] = []
    log_rows:  List[dict]    = []
    diag_rows: List[dict]    = []
    cont_segs: List[dict]    = []
    gap = np.zeros((2, int(round(gap_sec * sr))), dtype=np.float32)

    seg_step  = [0]
    track_prev: Dict[str, float] = {}

    def record_seg(kind, path, title, orig_start, orig_end, heard_sec_val, rate_val):
        seg_step[0] += 1
        p = str(path)
        prev_end = track_prev.get(p)
        if prev_end is None:
            mono_ok = True; overlap = 0.0; gap_prev = 0.0
        else:
            overlap  = max(0.0, prev_end - orig_start)
            gap_prev = max(0.0, orig_start - prev_end)
            mono_ok  = orig_start >= prev_end - 0.05
        track_prev[p] = orig_end
        cont_segs.append({
            "step":                               seg_step[0],
            "kind":                               kind,
            "track_path":                         p,
            "track_title":                        title[:40],
            "original_start_sec":                 round(orig_start, 3),
            "original_end_sec":                   round(orig_end,   3),
            "heard_sec":                          round(heard_sec_val, 3),
            "playback_rate":                      round(rate_val, 4),
            "monotonic_ok":                       mono_ok,
            "overlap_with_prev_same_track_sec":   round(overlap, 3),
            "rewind_sec":                         round(overlap, 3),
            "gap_from_prev_same_track_sec":       round(gap_prev, 3),
        })

    # --- INTRO ---
    r0       = route_df.iloc[0].to_dict()
    rate_a0  = float(rate_map[r0["A_path"]])
    pre0     = pre_rolls[0]
    intro_end   = max(0.0, float(r0["exit_t"]) - pre0 * rate_a0)
    intro_start = max(0.0, intro_end - intro_heard_sec * rate_a0)
    intro = _read_interval(r0["A_path"], intro_start, intro_end, rate_a0, sr)
    if intro.shape[1] > 0:
        pieces.append(intro); pieces.append(gap)
        h_intro = intro.shape[1] / sr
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

        pol_new = policies[i]
        pol_old = choose_transition_policy_v1_ref(row, route_mode=route_mode)
        fade_sec = float(pol_new["fade_sec"])

        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])

        # --- A-side: clamp to cursor ---
        cursor_a      = get_cursor(row["A_path"])
        ideal_a_start = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)

        if exit_t >= a_start:
            eff_pre = (exit_t - a_start) / rate_a
        else:
            eff_pre = 0.0

        a_heard    = eff_pre + fade_sec
        a_seg      = _read_exact(row["A_path"], a_start, a_heard, rate_a, sr)
        a_orig_end = a_start + a_heard * rate_a
        set_cursor(row["A_path"], a_orig_end)
        record_seg("trans_a", row["A_path"], a_title, a_start, a_orig_end, a_heard, rate_a)

        clamped = (a_start > ideal_a_start + 0.1)
        if clamped:
            log(f"  [cursor-clamp] step {i+1} A={a_title[:22]}: "
                f"ideal={ideal_a_start:.1f} clamped={a_start:.1f} eff_pre={eff_pre:.1f}s")

        # --- B-side: always fresh start at entry_t, using per-transition post_roll ---
        b_heard    = post_roll_i + fade_sec
        b_seg      = _read_exact(row["B_path"], entry_t, b_heard, rate_b, sr)
        b_orig_end = entry_t + b_heard * rate_b
        set_cursor(row["B_path"], b_orig_end)
        record_seg("trans_b", row["B_path"], b_title, entry_t, b_orig_end, b_heard, rate_b)

        # --- crossfade ---
        n_fade = int(round(fade_sec * sr))
        trans  = dj.equal_power_crossfade(a_seg, b_seg, n=n_fade).astype(np.float32)
        pieces.append(trans); pieces.append(gap)
        t_heard = trans.shape[1] / sr

        log_rows.append({
            "kind": "transition", "step": i + 1,
            "A_title": a_title, "B_title": b_title,
            "transition_type": pol_new["transition_type"],
            "fade_sec": fade_sec,
            "eff_pre_roll": round(eff_pre, 2),
            "post_roll_used": round(post_roll_i, 2),
            "rate_a": round(rate_a, 4), "rate_b": round(rate_b, 4),
            "energy_jump": row.get("energy_jump", np.nan),
            "key_distance": row.get("key_distance", np.nan),
            "stretch_ratio": row.get("stretch_ratio", np.nan),
            "heard_sec": round(t_heard, 2),
            "cursor_clamped": clamped,
        })

        diag_rows.append({
            "step": i + 1,
            "A_title": a_title, "B_title": b_title,
            "exit_t": round(exit_t, 2), "entry_t": round(entry_t, 2),
            "cursor_a_before": round(cursor_a, 2),
            "a_start_clamped": round(a_start, 2),
            "eff_pre_roll": round(eff_pre, 2),
            "post_roll_used": round(post_roll_i, 2),
            "old_transition_type": pol_old["transition_type"],
            "old_fade_sec":        pol_old["fade_sec"],
            "new_transition_type": pol_new["transition_type"],
            "new_fade_sec":        fade_sec,
            "reason": pol_new.get("reason", ""),
            "vocal_risk": pol_new.get("vocal_risk", False),
            "stretch_ratio": round(float(row.get("stretch_ratio", 1.0)), 4),
            "key_distance": row.get("key_distance", np.nan),
            "energy_jump": round(float(row.get("energy_jump", 0)), 4),
            "score2": round(float(row.get("score2", 0)), 4),
        })

        # --- BODY: start from cursor, end = next exit - next pre_roll ---
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if str(row["B_path"]) != str(next_row["A_path"]):
                continue

            body_start = get_cursor(row["B_path"])
            body_end   = float(next_row["exit_t"]) - pre_rolls[i + 1] * rate_b

            if body_end - body_start > 1.0:
                body = _read_interval(row["B_path"], body_start, body_end, rate_b, sr)
                if body.shape[1] > int(0.06 * sr):
                    n_sm = int(0.025 * sr)
                    fi = np.linspace(0.0, 1.0, n_sm, endpoint=False, dtype=np.float32)
                    fo = np.linspace(1.0, 0.0, n_sm, endpoint=False, dtype=np.float32)
                    body[:, :n_sm]  *= fi[None, :]
                    body[:, -n_sm:] *= fo[None, :]
                if body.shape[1] > 0:
                    pieces.append(body); pieces.append(gap)
                    b_h = body.shape[1] / sr
                    log_rows.append({
                        "kind": "body", "track": b_title,
                        "start_orig": round(body_start, 2),
                        "end_orig":   round(body_end, 2),
                        "playback_rate": round(rate_b, 4),
                        "heard_sec": round(b_h, 2),
                    })
                    record_seg("body", row["B_path"], b_title,
                               body_start, body_end, b_h, rate_b)
                    set_cursor(row["B_path"], body_end)
            else:
                log(f"  [no-body] step {i+1} B={b_title[:22]}: "
                    f"body_start={body_start:.1f} body_end={body_end:.1f} "
                    f"diff={body_end - body_start:.1f}s")

    # --- OUTRO ---
    rl         = route_df.iloc[-1].to_dict()
    rate_last  = float(rate_map[rl["B_path"]])
    last_title = Path(str(rl["B_path"])).name
    outro_start = get_cursor(rl["B_path"])
    outro = _read_exact(rl["B_path"], outro_start, outro_heard_sec, rate_last, sr)
    if outro.shape[1] > 0:
        pieces.append(outro)
        o_h = outro.shape[1] / sr
        outro_end = outro_start + outro_heard_sec * rate_last
        log_rows.append({"kind": "outro", "track": last_title,
                          "start_orig": round(outro_start, 2),
                          "playback_rate": round(rate_last, 4),
                          "heard_sec": round(o_h, 2)})
        record_seg("outro", rl["B_path"], last_title,
                   outro_start, outro_end, o_h, rate_last)

    mix  = np.concatenate([p for p in pieces if p.shape[1] > 0], axis=1)
    peak = float(np.max(np.abs(mix)) + 1e-9)
    mix  = (mix * (target_peak / peak)).astype(np.float32)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_wav, mix.T, sr)

    log_df   = pd.DataFrame(log_rows)
    rates_out = djc.compute_route_rates(route_df)
    return out_wav, log_df, rates_out, diag_rows, cont_segs


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log(f"  Reusing analysis cache: selfmade_v2_cache (max_sec=90s)")
log(f"  Dwell fix: min_body={MIN_BODY_SEC}s  min_pre={MIN_PRE_ROLL}s  min_post={MIN_POST_ROLL}s")

# ---------------------------------------------------------------------------
# STEP 1 — bundle (same cache as v2/v3)
# ---------------------------------------------------------------------------
log("=== STEP 1: load bundle (reuse v2 cache) ===")
bundle = None
render_cfg_v4 = None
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
    render_cfg_v4 = dj.RenderConfig(
        sr=44100, pre_roll_sec=PRE_ROLL_DEFAULT, post_roll_sec=POST_ROLL_DEFAULT,
        fade_sec=4.0, target_peak=0.98,
    )
    bundle = load_registry_bundle(
        dj=dj, dje=dje, project_dir=PROJECT_ROOT,
        analysis_cfg=analysis_cfg, bootstrap_cfg=smoke_cfg,
    )
    n_ok = len(bundle.ok_df)
    log(f"  ok_df: {n_ok}  datasets: {bundle.pool_df['dataset'].value_counts().to_dict()}")
    STATUS["bundle"] = f"OK ({n_ok}/60, self_made only, cache reused)"
except Exception:
    tb = traceback.format_exc()
    log(f"  FAIL:\n{tb}")
    STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 2 — anchor
# ---------------------------------------------------------------------------
log("=== STEP 2: anchor ===")
anchor = None
if bundle is not None and len(bundle.ok_df) > 0:
    try:
        anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
        log(f"  [{anchor.genre}] {anchor.title}  tempo={anchor.tempo:.1f}  energy={anchor.energy:.3f}")
        STATUS["anchor"] = f"OK: [{anchor.genre}] {anchor.title}"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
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
        log(f"  exit_t:  {[round(float(rdf.iloc[i]['exit_t']),1) for i in range(len(rdf))]}")
        log(f"  entry_t: {[round(float(rdf.iloc[i]['entry_t']),1) for i in range(len(rdf))]}")
        STATUS["route"] = f"OK ({len(rdf)} transitions, mode={artifacts.route_mode})"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["route"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 4 — policy preview
# ---------------------------------------------------------------------------
log("=== STEP 4: transition policies ===")
policies_list: List[dict] = []
if artifacts is not None:
    rdf = artifacts.route_df
    c_old: dict = {}
    c_new: dict = {}
    for _, row in rdf.iterrows():
        d = row.to_dict()
        t_o = choose_transition_policy_v1_ref(d, route_mode=artifacts.route_mode)
        t_n = choose_transition_policy_musical(d, route_mode=artifacts.route_mode,
                                               analyses=bundle.analyses if bundle else None)
        policies_list.append(t_n)
        c_old[t_o["transition_type"]] = c_old.get(t_o["transition_type"], 0) + 1
        c_new[t_n["transition_type"]] = c_new.get(t_n["transition_type"], 0) + 1
    log(f"  v1 policy: {c_old}")
    log(f"  v4 policy: {c_new}")

# ---------------------------------------------------------------------------
# STEP 5 — dwell analysis pass
# ---------------------------------------------------------------------------
log("=== STEP 5: dwell analysis ===")
pre_rolls_final:  List[float] = [PRE_ROLL_DEFAULT]  * (len(artifacts.route_df) if artifacts else 0)
post_rolls_final: List[float] = [POST_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
dwell_diag_rows:  List[dict]  = []

if artifacts is not None and len(policies_list) > 0:
    try:
        rates_df_pre = djc.compute_route_rates(artifacts.route_df)
        rate_map_pre = dict(zip(rates_df_pre["path"], rates_df_pre["playback_rate"]))

        pre_rolls_final, post_rolls_final, dwell_diag_rows = dwell_analysis(
            route_df=artifacts.route_df,
            policies=policies_list,
            rate_map=rate_map_pre,
        )

        n_bridge    = len(dwell_diag_rows)
        n_pass      = sum(1 for d in dwell_diag_rows if d["dwell_pass"])
        n_unavoid   = sum(1 for d in dwell_diag_rows if d["unavoidable"])
        n_body_zero = sum(1 for d in dwell_diag_rows if d["body_sec"] < 1.0)
        log(f"  bridge tracks found: {n_bridge}")
        log(f"  dwell_pass:          {n_pass}/{n_bridge}")
        log(f"  unavoidable bridges: {n_unavoid}")
        log(f"  body < 1s remaining: {n_body_zero}")
        for d in dwell_diag_rows:
            status_str = "PASS" if d["dwell_pass"] else ("UNAVOIDABLE" if d["unavoidable"] else "PARTIAL")
            log(f"    [{status_str}] {Path(d['track_path']).name[:28]}"
                f"  raw={d['raw_dwell_sec']:.1f}s"
                f"  body_default={d['body_sec_default']:.1f}s"
                f"  body_v4={d['body_sec']:.1f}s"
                f"  post={d['post_roll_used']:.1f}  pre_next={d['pre_roll_next_used']:.1f}")
        STATUS["dwell"] = f"OK ({n_pass}/{n_bridge} pass, {n_unavoid} unavoidable)"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["dwell"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["dwell"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 6 — CSV artifacts
# ---------------------------------------------------------------------------
log("=== STEP 6: save route CSVs ===")
if artifacts is not None:
    try:
        artifacts.route_df.to_csv(OUT_TABLES / f"{PREFIX}_route.csv", index=False, encoding="utf-8")
        artifacts.summary_df.to_csv(OUT_TABLES / f"{PREFIX}_summary.csv", index=False, encoding="utf-8")
        artifacts.candidates_df.to_csv(OUT_TABLES / f"{PREFIX}_candidates.csv", index=False, encoding="utf-8")
        if dwell_diag_rows:
            pd.DataFrame(dwell_diag_rows).to_csv(
                OUT_TABLES / f"{PREFIX}_dwell_diagnostics.csv", index=False, encoding="utf-8")
        STATUS["csv"] = "OK"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL: {tb.splitlines()[-1]}")
        STATUS["csv"] = "FAIL"
else:
    STATUS["csv"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 7 — render v4
# ---------------------------------------------------------------------------
log("=== STEP 7: render v4 (dwell-aware) ===")
wav_path = None
diag_rows_final: list = []
cont_segs_final: list = []

if not shutil.which("ffmpeg"):
    STATUS["wav"] = "BLOCKED: ffmpeg not found"
elif artifacts is None or len(artifacts.route_df) == 0:
    STATUS["wav"] = "SKIP: no route"
elif len(policies_list) == 0:
    STATUS["wav"] = "SKIP: no policies"
else:
    rdf = artifacts.route_df.copy()
    missing = {"exit_t", "entry_t", "A_path", "B_path", "stretch_ratio"} - set(rdf.columns)
    if missing:
        STATUS["wav"] = f"BLOCKED: missing cols {missing}"
    else:
        try:
            wav_out = OUT_RENDERS / f"{PREFIX}.wav"
            log(f"  rendering {len(rdf)} transitions -> {wav_out}")
            out_wav, log_df, rates_df, diag_rows_final, cont_segs_final = render_v4(
                route_df=rdf,
                render_cfg=render_cfg_v4,
                out_wav=wav_out,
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
            log(f"  WAV: {wav_mb:.1f} MB, ~{dur_sec:.0f}s")
            log(f"  body segments: {n_body}")

            log_df.to_csv(OUT_TABLES / f"{PREFIX}_render_log.csv", index=False, encoding="utf-8")
            rates_df.to_csv(OUT_TABLES / f"{PREFIX}_rates.csv", index=False, encoding="utf-8")
            if diag_rows_final:
                pd.DataFrame(diag_rows_final).to_csv(
                    OUT_TABLES / f"{PREFIX}_transition_diagnostics.csv",
                    index=False, encoding="utf-8")
            if cont_segs_final:
                pd.DataFrame(cont_segs_final).to_csv(
                    OUT_TABLES / f"{PREFIX}_continuity_segments.csv",
                    index=False, encoding="utf-8")
            wav_path = out_wav
            STATUS["wav"] = f"OK ({wav_mb:.1f} MB, ~{dur_sec:.0f}s)"
        except Exception:
            tb = traceback.format_exc()
            log(f"  FAIL:\n{tb}")
            STATUS["wav"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 8 — acceptance checks
# ---------------------------------------------------------------------------
log("=== STEP 8: acceptance checks ===")
n_rewinds = 0
n_false_mono = 0
if cont_segs_final:
    cs_df = pd.DataFrame(cont_segs_final)
    n_false_mono = int((cs_df["monotonic_ok"] == False).sum())
    n_rewinds    = int((cs_df["rewind_sec"] > 0.05).sum())
    n_body_segs  = int((cs_df["kind"] == "body").sum())
    log(f"  total segments:     {len(cs_df)}")
    log(f"  monotonic_ok=False: {n_false_mono}")
    log(f"  rewind_sec > 0.05s: {n_rewinds}")
    log(f"  body segments:      {n_body_segs}")
    if n_rewinds == 0 and n_false_mono == 0:
        log("  CONTINUITY: PASS")
        STATUS["continuity"] = "PASS"
    else:
        log(f"  CONTINUITY: FAIL ({n_rewinds} rewinds, {n_false_mono} non-monotonic)")
        STATUS["continuity"] = f"FAIL ({n_rewinds} rewinds)"

if dwell_diag_rows:
    dd_df = pd.DataFrame(dwell_diag_rows)
    n_pass    = int(dd_df["dwell_pass"].sum())
    n_bridges = len(dd_df)
    n_unavoid = int(dd_df["unavoidable"].sum())
    n_bo_true = int(dd_df["bridge_only_track"].sum())
    n_bo_body = int((dd_df["body_sec"] < 1.0).sum())
    log(f"  bridge tracks:      {n_bridges}")
    log(f"  dwell_pass:         {n_pass}/{n_bridges}")
    log(f"  bridge_only_track:  {n_bo_true}")
    log(f"  unavoidable bridge: {n_unavoid}")
    log(f"  body < 1s:          {n_bo_body}")
    STATUS["dwell_checks"] = f"OK ({n_pass}/{n_bridges} pass, {n_unavoid} unavoidable)"

# ---------------------------------------------------------------------------
# STEP 9 — сохрани статус и отчёт
# ---------------------------------------------------------------------------
log("=== STEP 9: save report ===")


def _overall() -> str:
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals):
        return "PARTIAL"
    if all(v.startswith("OK") or v == "PASS" for v in vals):
        return "READY"
    return "PARTIAL"


overall = _overall()
ts      = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

report_lines = [
    f"# {PREFIX}_report\n",
    f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
    "## Dwell fix summary\n",
    "| Трек | raw_dwell | body_v3 | body_v4 | bridge_only | reason |",
    "|------|-----------|---------|---------|-------------|--------|",
]
for d in dwell_diag_rows:
    report_lines.append(
        f"| {Path(d['track_path']).name[:24]} "
        f"| {d['raw_dwell_sec']:.1f}s "
        f"| {d['body_sec_default']:.1f}s "
        f"| {d['body_sec']:.1f}s "
        f"| {d['bridge_only_track']} "
        f"| {d['reason'][:40]} |"
    )

report_lines += [
    "", "## Статус\n", "| Шаг | Статус |", "|-----|--------|",
]
for k, v in STATUS.items():
    report_lines.append(f"| {k} | {v} |")

if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    report_lines += [
        "", "## Route\n",
        f"| Переходов | {len(rdf)} |  route_mode | {artifacts.route_mode} |",
    ]
    tracks = [str(rdf.iloc[0]["A_path"])]
    if "B_path" in rdf.columns:
        tracks.extend(rdf["B_path"].astype(str).tolist())
    report_lines += ["", "### Треки\n"]
    for ii, t in enumerate(tracks, 1):
        report_lines.append(f"{ii}. `{Path(t).name}`")

if diag_rows_final:
    report_lines += [
        "", "## Transition diagnostics\n",
        "| # | A | B | old | new | eff_pre | post_used | reason |",
        "|---|---|---|-----|-----|---------|-----------|--------|",
    ]
    for d in diag_rows_final:
        report_lines.append(
            f"| {d['step']} | {d['A_title'][:16]} | {d['B_title'][:16]} "
            f"| {d['old_transition_type']}/{d['old_fade_sec']}s "
            f"| {d['new_transition_type']}/{d['new_fade_sec']}s "
            f"| {d['eff_pre_roll']}s "
            f"| {d['post_roll_used']}s "
            f"| {d['reason']} |"
        )

report_md = "\n".join(report_lines)
try:
    (OUT_REPORTS / f"{PREFIX}_report.md").write_text(report_md, encoding="utf-8")
    (OUT_REPORTS / f"{PREFIX}_runtime_log.md").write_text("\n".join(LOG), encoding="utf-8")
    pd.DataFrame([{"key": k, "value": v} for k, v in STATUS.items()]).to_csv(
        OUT_TABLES / f"{PREFIX}_status.csv", index=False, encoding="utf-8")
    log("  report/runtime_log/status saved")
except Exception:
    log(f"  WARN: could not save report: {traceback.format_exc().splitlines()[-1]}")

# ---------------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print(f"  SELFMADE TRANSITION V4: {overall}")
print("=" * 60)
print(f"  + bundle        : {STATUS.get('bundle', '-')}")
print(f"  + anchor        : {STATUS.get('anchor', '-')}")
print(f"  + route         : {STATUS.get('route', '-')}")
print(f"  + dwell         : {STATUS.get('dwell', '-')}")
print(f"  + csv           : {STATUS.get('csv', '-')}")
print(f"  + wav           : {STATUS.get('wav', '-')}")
print(f"  + continuity    : {STATUS.get('continuity', '-')}")
print(f"  + dwell_checks  : {STATUS.get('dwell_checks', '-')}")
print()
for d in dwell_diag_rows:
    flag = "PASS" if d["dwell_pass"] else ("UNAVOID" if d["unavoidable"] else "PARTIAL")
    try:
        print(f"    [{flag}] {Path(d['track_path']).name[:30]}"
              f"  body_v3={d['body_sec_default']:.1f}s -> body_v4={d['body_sec']:.1f}s")
    except UnicodeEncodeError:
        name_safe = Path(d['track_path']).name.encode('ascii', errors='replace').decode()
        print(f"    [{flag}] {name_safe[:30]}"
              f"  body_v3={d['body_sec_default']:.1f}s -> body_v4={d['body_sec']:.1f}s")
print()
for f in [
    OUT_TABLES  / f"{PREFIX}_route.csv",
    OUT_TABLES  / f"{PREFIX}_transition_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_dwell_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_continuity_segments.csv",
    OUT_TABLES  / f"{PREFIX}_render_log.csv",
    OUT_TABLES  / f"{PREFIX}_status.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
    wav_path or (OUT_RENDERS / f"{PREFIX}.wav"),
]:
    exists = Path(f).exists() if f else False
    mark   = "+" if exists else "x"
    try:
        print(f"    {mark} {f}")
    except UnicodeEncodeError:
        print(f"    {mark} {str(f).encode('ascii', errors='replace').decode()}")
