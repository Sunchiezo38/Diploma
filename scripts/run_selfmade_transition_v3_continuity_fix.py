"""
run_selfmade_transition_v3_continuity_fix.py

Исправляет два continuity-бага v2:
  Bug 1: body_start = entry_t + post_roll*rate  (не учитывает fade_sec)
          Фикс: body_start = cursor[B] = entry_t + (post_roll + fade_sec)*rate
  Bug 2: consecutive transitions без body — A-side старт раньше, чем кончился B-side
          Фикс: cursor-clamp A-side старт, effective_pre_roll пересчитывается

Использует те же analysis/route (selfmade_v2_cache, seed=42), меняет только render.
Читает E:\Диплом, пишет в E:\Диплом_Claude.
"""
from __future__ import annotations

import csv
import sys
import shutil
import traceback
from dataclasses import replace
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
# Config — same as v2 (reuse analysis cache)
# ---------------------------------------------------------------------------
LIMIT_TRACKS     = 60
MAX_SEC_ANALYSIS = 90.0
ANCHOR_SEED      = 42
N_ROUTE_TRACKS   = 8
TOPN             = 15
MIN_KEEP         = 5
RETRIEVAL_K      = 120
PRE_ROLL         = 6.0
POST_ROLL        = 6.0

SELF_MADE_INDEX  = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX           = "selfmade_transition_v3"
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

LOG: list[str] = []
STATUS: dict[str, str] = {}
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
# Transition policy (same as v2)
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


def choose_transition_policy_v4_ref(row: dict, route_mode: str = "smooth") -> dict:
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
# Audio helpers (local copies)
# ---------------------------------------------------------------------------
def _read_exact(path: str, start_orig: float, heard_sec: float, rate: float, sr: int) -> np.ndarray:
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


def _read_interval(path: str, start_orig: float, end_orig: float, rate: float, sr: int) -> np.ndarray:
    rate = max(1e-4, float(rate))
    start_orig = max(0.0, float(start_orig))
    end_orig = max(start_orig, float(end_orig))
    orig_dur = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6:
        return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    return dj.time_stretch_best_effort(seg, rate=rate, sr=sr).astype(np.float32)


# ---------------------------------------------------------------------------
# V3 Render — cursor-based continuity
# ---------------------------------------------------------------------------
def render_v3(
    route_df: pd.DataFrame,
    render_cfg,
    out_wav: Path,
    route_mode: str = "smooth",
    intro_heard_sec: float = 25.0,
    outro_heard_sec: float = 15.0,
    gap_sec: float = 0.02,
    analyses: Optional[Dict] = None,
) -> Tuple[Path, pd.DataFrame, pd.DataFrame, List[dict], List[dict]]:
    """
    Cursor-based render. Invariant: for each path, original-time intervals
    are strictly non-decreasing. No rewinds.
    """
    if len(route_df) == 0:
        raise ValueError("route_df is empty")

    sr          = int(render_cfg.sr)
    pre_roll    = float(render_cfg.pre_roll_sec)
    post_roll   = float(render_cfg.post_roll_sec)
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))

    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    # --- cursor state: last original position played per path ---
    cursors: Dict[str, float] = {}

    def get_cursor(p: str) -> float:
        return cursors.get(str(p), 0.0)

    def set_cursor(p: str, orig_end: float) -> None:
        cursors[str(p)] = max(cursors.get(str(p), 0.0), orig_end)

    pieces: List[np.ndarray] = []
    log_rows: List[dict]  = []
    diag_rows: List[dict] = []
    cont_segs: List[dict] = []   # continuity_segments CSV
    gap = np.zeros((2, int(round(gap_sec * sr))), dtype=np.float32)

    # --- helpers for continuity segment logging ---
    seg_step = [0]
    track_prev: Dict[str, float] = {}   # path -> prev_end

    def record_seg(kind: str, path: str, title: str,
                   orig_start: float, orig_end: float,
                   heard_sec_val: float, rate_val: float) -> None:
        seg_step[0] += 1
        p = str(path)
        prev_end = track_prev.get(p)
        if prev_end is None:
            mono_ok = True
            overlap = 0.0
            gap_prev = 0.0
        else:
            overlap  = max(0.0, prev_end - orig_start)
            gap_prev = max(0.0, orig_start - prev_end)
            mono_ok  = orig_start >= prev_end - 0.05   # 50ms tolerance
        track_prev[p] = orig_end
        cont_segs.append({
            "step": seg_step[0],
            "kind": kind,
            "track_path": p,
            "track_title": title[:40],
            "original_start_sec": round(orig_start, 3),
            "original_end_sec":   round(orig_end,   3),
            "heard_sec":          round(heard_sec_val, 3),
            "playback_rate":      round(rate_val, 4),
            "monotonic_ok":       mono_ok,
            "overlap_with_prev_same_track_sec": round(overlap, 3),
            "rewind_sec":         round(overlap, 3),
            "gap_from_prev_same_track_sec":     round(gap_prev, 3),
        })

    # --- INTRO ---
    r0     = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[r0["A_path"]])
    intro_end   = max(0.0, float(r0["exit_t"]) - pre_roll * rate_a0)
    intro_start = max(0.0, intro_end - intro_heard_sec * rate_a0)
    intro = _read_interval(r0["A_path"], intro_start, intro_end, rate_a0, sr)
    if intro.shape[1] > 0:
        pieces.append(intro)
        pieces.append(gap)
        h_intro = intro.shape[1] / sr
        log_rows.append({"kind": "intro",
                          "track": Path(str(r0["A_path"])).name,
                          "start_orig": round(intro_start, 2),
                          "end_orig":   round(intro_end, 2),
                          "playback_rate": round(rate_a0, 4),
                          "heard_sec": round(h_intro, 2)})
        record_seg("intro", r0["A_path"], Path(str(r0["A_path"])).name,
                   intro_start, intro_end, h_intro, rate_a0)
    set_cursor(r0["A_path"], intro_end)

    # --- TRANSITIONS + BODIES ---
    for i in range(len(route_df)):
        row    = route_df.iloc[i].to_dict()
        rate_a = float(rate_map[row["A_path"]])
        rate_b = float(rate_map[row["B_path"]])
        exit_t = float(row["exit_t"])
        entry_t = float(row["entry_t"])
        a_title = Path(str(row["A_path"])).name
        b_title = Path(str(row["B_path"])).name

        pol_new = choose_transition_policy_musical(row, route_mode=route_mode, analyses=analyses)
        pol_old = choose_transition_policy_v4_ref(row, route_mode=route_mode)
        fade_sec = float(pol_new["fade_sec"])

        # --- A-side: clamp to cursor ---
        cursor_a     = get_cursor(row["A_path"])
        ideal_a_start = max(0.0, exit_t - pre_roll * rate_a)
        a_start       = max(ideal_a_start, cursor_a)

        if exit_t >= a_start:
            eff_pre = (exit_t - a_start) / rate_a
        else:
            eff_pre = 0.0   # already past exit point

        a_heard   = eff_pre + fade_sec
        a_seg     = _read_exact(row["A_path"], a_start, a_heard, rate_a, sr)
        a_orig_end = a_start + a_heard * rate_a
        set_cursor(row["A_path"], a_orig_end)
        record_seg("trans_a", row["A_path"], a_title,
                   a_start, a_orig_end, a_heard, rate_a)

        clamped = (a_start > ideal_a_start + 0.1)
        if clamped:
            log(f"  [cursor-clamp] step {i+1} A={a_title[:25]}: "
                f"ideal={ideal_a_start:.1f} clamped={a_start:.1f} eff_pre={eff_pre:.1f}s")

        # --- B-side: always fresh start at entry_t ---
        b_heard   = post_roll + fade_sec
        b_seg     = _read_exact(row["B_path"], entry_t, b_heard, rate_b, sr)
        b_orig_end = entry_t + b_heard * rate_b
        set_cursor(row["B_path"], b_orig_end)
        record_seg("trans_b", row["B_path"], b_title,
                   entry_t, b_orig_end, b_heard, rate_b)

        # --- crossfade ---
        n_fade = int(round(fade_sec * sr))
        trans  = dj.equal_power_crossfade(a_seg, b_seg, n=n_fade).astype(np.float32)
        pieces.append(trans)
        pieces.append(gap)
        t_heard = trans.shape[1] / sr

        log_rows.append({
            "kind": "transition", "step": i + 1,
            "A_title": a_title, "B_title": b_title,
            "transition_type": pol_new["transition_type"],
            "fade_sec": fade_sec,
            "eff_pre_roll": round(eff_pre, 2),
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

        # --- BODY: start from cursor (not entry_t + post_roll*rate) ---
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if row["B_path"] != next_row["A_path"]:
                continue

            body_start = get_cursor(row["B_path"])   # FIX: was entry_t + post_roll*rate
            body_end   = float(next_row["exit_t"]) - pre_roll * rate_b

            if body_end - body_start > 1.0:
                body = _read_interval(row["B_path"], body_start, body_end, rate_b, sr)
                # 25 ms fade edges
                if body.shape[1] > int(0.06 * sr):
                    n_sm = int(0.025 * sr)
                    fi = np.linspace(0.0, 1.0, n_sm, endpoint=False, dtype=np.float32)
                    fo = np.linspace(1.0, 0.0, n_sm, endpoint=False, dtype=np.float32)
                    body[:, :n_sm]  *= fi[None, :]
                    body[:, -n_sm:] *= fo[None, :]
                if body.shape[1] > 0:
                    pieces.append(body)
                    pieces.append(gap)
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
                log(f"  [no-body] step {i+1} B={b_title[:25]}: "
                    f"body_start={body_start:.1f} body_end={body_end:.1f} diff={body_end-body_start:.1f}s")

    # --- OUTRO: start from cursor (FIX: was entry_t + post_roll*rate) ---
    rl = route_df.iloc[-1].to_dict()
    rate_last = float(rate_map[rl["B_path"]])
    last_title = Path(str(rl["B_path"])).name
    outro_start = get_cursor(rl["B_path"])   # FIX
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
log(f"  Continuity fix: cursor-based body/outro/consecutive-transition start")

# ---------------------------------------------------------------------------
# STEP 1 — bundle (same cache as v2)
# ---------------------------------------------------------------------------
log("=== STEP 1: load bundle (reuse v2 cache) ===")
bundle = None
render_cfg_v3 = None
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
    render_cfg_v3 = dj.RenderConfig(
        sr=44100, pre_roll_sec=PRE_ROLL, post_roll_sec=POST_ROLL,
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
# STEP 2 — anchor (same seed → same result as v2)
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
log("=== STEP 4: policy preview ===")
if artifacts is not None:
    rdf = artifacts.route_df
    c_old: dict = {}
    c_new: dict = {}
    for _, row in rdf.iterrows():
        d = row.to_dict()
        t_o = choose_transition_policy_v4_ref(d, route_mode=artifacts.route_mode)["transition_type"]
        t_n = choose_transition_policy_musical(d, route_mode=artifacts.route_mode,
                                               analyses=bundle.analyses if bundle else None)["transition_type"]
        c_old[t_o] = c_old.get(t_o, 0) + 1
        c_new[t_n] = c_new.get(t_n, 0) + 1
    log(f"  v1 policy: {c_old}")
    log(f"  v3 policy: {c_new}")

# ---------------------------------------------------------------------------
# STEP 5 — CSV artifacts
# ---------------------------------------------------------------------------
log("=== STEP 5: save CSV ===")
if artifacts is not None:
    try:
        artifacts.route_df.to_csv(OUT_TABLES / f"{PREFIX}_route.csv", index=False, encoding="utf-8")
        artifacts.summary_df.to_csv(OUT_TABLES / f"{PREFIX}_summary.csv", index=False, encoding="utf-8")
        artifacts.candidates_df.to_csv(OUT_TABLES / f"{PREFIX}_candidates.csv", index=False, encoding="utf-8")
        STATUS["csv"] = "OK"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL: {tb.splitlines()[-1]}")
        STATUS["csv"] = f"FAIL"
else:
    STATUS["csv"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 6 — render v3
# ---------------------------------------------------------------------------
log("=== STEP 6: render v3 (cursor-based) ===")
wav_path = None
diag_rows_final: list[dict] = []
cont_segs_final: list[dict] = []

if not shutil.which("ffmpeg"):
    STATUS["wav"] = "BLOCKED: ffmpeg not found"
elif artifacts is None or len(artifacts.route_df) == 0:
    STATUS["wav"] = "SKIP: no route"
else:
    rdf = artifacts.route_df.copy()
    missing = {"exit_t", "entry_t", "A_path", "B_path", "stretch_ratio"} - set(rdf.columns)
    if missing:
        STATUS["wav"] = f"BLOCKED: missing cols {missing}"
    else:
        try:
            wav_out = OUT_RENDERS / f"{PREFIX}.wav"
            log(f"  rendering {len(rdf)} transitions -> {wav_out}")
            out_wav, log_df, rates_df, diag_rows_final, cont_segs_final = render_v3(
                route_df=rdf, render_cfg=render_cfg_v3,
                out_wav=wav_out, route_mode=artifacts.route_mode,
                intro_heard_sec=25.0, outro_heard_sec=15.0,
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
# STEP 7 — acceptance checks
# ---------------------------------------------------------------------------
log("=== STEP 7: acceptance checks ===")
n_rewinds = 0
n_false_mono = 0
if cont_segs_final:
    cs_df = pd.DataFrame(cont_segs_final)
    n_false_mono = int((cs_df["monotonic_ok"] == False).sum())
    n_rewinds    = int((cs_df["rewind_sec"] > 0.05).sum())
    log(f"  total segments:     {len(cs_df)}")
    log(f"  monotonic_ok=False: {n_false_mono}")
    log(f"  rewind_sec > 0.05s: {n_rewinds}")
    n_body_segs = int((cs_df["kind"] == "body").sum())
    log(f"  body segments:      {n_body_segs}")
    if n_rewinds == 0 and n_false_mono == 0:
        log("  CONTINUITY: PASS - no rewinds, all monotonic")
        STATUS["continuity"] = "PASS"
    else:
        log(f"  CONTINUITY: FAIL - {n_rewinds} rewinds, {n_false_mono} non-monotonic")
        STATUS["continuity"] = f"FAIL ({n_rewinds} rewinds)"

# ---------------------------------------------------------------------------
# STEP 8 — отчёт
# ---------------------------------------------------------------------------
log("=== STEP 8: save report ===")


def _overall() -> str:
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals):
        return "PARTIAL"
    if all(v.startswith("OK") or v == "PASS" for v in vals):
        return "READY"
    return "PARTIAL"


overall = _overall()
ts = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

report_lines = [
    f"# {PREFIX}_report\n",
    f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
    "## Continuity fix summary\n",
    "| Bug | v2 | v3 fix |",
    "|-----|-----|--------|",
    "| body_start formula | `entry_t + post_roll*rate` | `cursor[B]` |",
    "| outro_start formula | `entry_t + post_roll*rate` | `cursor[last_B]` |",
    "| consecutive trans A-start | `exit_t - pre_roll*rate` | `max(ideal, cursor)` |",
    "",
    "## Статус\n", "| Шаг | Статус |", "|-----|--------|",
]
for k, v in STATUS.items():
    report_lines.append(f"| {k} | {v} |")

if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    report_lines += ["", "## Route\n",
                     f"| Переходов | {len(rdf)} |  route_mode | {artifacts.route_mode} |"]
    if "score2" in rdf.columns:
        report_lines.append(f"| mean_score2 | {rdf['score2'].mean():.4f} |  |  |")
    tracks = []
    if "A_path" in rdf.columns: tracks.append(str(rdf.iloc[0]["A_path"]))
    if "B_path" in rdf.columns: tracks.extend(rdf["B_path"].astype(str).tolist())
    report_lines += ["", "### Треки\n"]
    for ii, t in enumerate(tracks, 1):
        report_lines.append(f"{ii}. `{Path(t).name}`")

if diag_rows_final:
    report_lines += ["", "## Transition diagnostics\n",
                     "| # | A | B | old | new | eff_pre | reason | clamped |",
                     "|---|---|---|-----|-----|---------|--------|---------|"]
    for d in diag_rows_final:
        report_lines.append(
            f"| {d['step']} | {d['A_title'][:18]} | {d['B_title'][:18]} "
            f"| {d['old_transition_type']}/{d['old_fade_sec']}s "
            f"| {d['new_transition_type']}/{d['new_fade_sec']}s "
            f"| {d['eff_pre_roll']}s "
            f"| {d['reason']} "
            f"| {d['a_start_clamped'] > d['exit_t'] - 6*0.95 + 0.1} |"
        )

if cont_segs_final:
    report_lines += ["", "## Continuity segments\n",
                     "| step | kind | track | orig_start | orig_end | heard | mono_ok | rewind |",
                     "|------|------|-------|-----------|---------|-------|---------|--------|"]
    for s in cont_segs_final:
        report_lines.append(
            f"| {s['step']} | {s['kind']} | {s['track_title'][:22]} "
            f"| {s['original_start_sec']} | {s['original_end_sec']} "
            f"| {s['heard_sec']}s | {s['monotonic_ok']} | {s['rewind_sec']} |"
        )

report_lines += ["", "## Лог\n", "```", *LOG, "```", f"\n---\n*{ts}*\n"]
(OUT_REPORTS / f"{PREFIX}_report.md").write_text("\n".join(report_lines), encoding="utf-8")

# runtime_log.md
rt_lines = [f"# {PREFIX}_runtime_log\n",
            f"**Дата:** {ts}  **Итог:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
            "## Статус\n"]
for k, v in STATUS.items():
    rt_lines.append(f"- **{k}**: {v}")
if diag_rows_final:
    rt_lines += ["", "## v1 vs v3 transitions\n",
                 "| step | old_type | new_type | eff_pre | cursor_clamped |",
                 "|------|----------|----------|---------|----------------|"]
    for d in diag_rows_final:
        rt_lines.append(
            f"| {d['step']} | {d['old_transition_type']}/{d['old_fade_sec']}s "
            f"| {d['new_transition_type']}/{d['new_fade_sec']}s "
            f"| {d['eff_pre_roll']}s | {d['cursor_a_before'] > d['exit_t'] - 6 + 0.1} |"
        )
rt_lines += ["", "## Лог", "```", *LOG, "```", f"\n---\n*{ts}*\n"]
(OUT_REPORTS / f"{PREFIX}_runtime_log.md").write_text("\n".join(rt_lines), encoding="utf-8")

with open(OUT_TABLES / f"{PREFIX}_status.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["step", "status"])
    for k, v in STATUS.items():
        w.writerow([k, v])
log(f"  report/runtime_log/status saved")

# ---------------------------------------------------------------------------
# Вывод
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print(f"  SELFMADE TRANSITION V3: {overall}")
print("=" * 60)
for k, v in STATUS.items():
    icon = "+" if v.startswith("OK") or v == "PASS" else ("~" if v.startswith("SKIP") else "x")
    print(f"  {icon} {k:14s}: {v}")
print()
for p in [
    OUT_TABLES  / f"{PREFIX}_route.csv",
    OUT_TABLES  / f"{PREFIX}_transition_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_continuity_segments.csv",
    OUT_TABLES  / f"{PREFIX}_render_log.csv",
    OUT_TABLES  / f"{PREFIX}_status.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    print(f"    {'+'  if p.exists() else 'x'} {p.relative_to(PROJECT_ROOT)}")
if wav_path:
    print(f"    + {wav_path.relative_to(PROJECT_ROOT)}")
print()
