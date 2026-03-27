"""
run_selfmade_transition_aware_smoke.py — self-made, transition-aware v2.

Ключевые отличия от baseline smoke:
  - max_sec_analysis = 90s (exit candidates из 42-90s, не из 0-45s)
  - pre_roll = 6s, post_roll = 6s (вместо 12/12) → body между переходами
  - музыкальная политика переходов: no cut в smooth-режиме, длинные xfade
  - vocal_risk эвристика через harmonic_ratio
  - transition diagnostics CSV с old vs new comparison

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
from typing import Dict, List, Optional

# ---------------------------------------------------------------------------
# sys.path
# ---------------------------------------------------------------------------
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
# Параметры
# ---------------------------------------------------------------------------
LIMIT_TRACKS      = 60
MAX_SEC_ANALYSIS  = 90.0        # ключевое изменение: 90s вместо 45s
ANCHOR_SEED       = 42
N_ROUTE_TRACKS    = 8
TOPN              = 15
MIN_KEEP          = 5
RETRIEVAL_K       = 120

SELF_MADE_INDEX   = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"

OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"
PREFIX      = "selfmade_transition_v2"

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
# Музыкальная политика переходов (v2, встроена в скрипт)
# ---------------------------------------------------------------------------

def choose_transition_policy_musical(
    row: dict,
    route_mode: str = "smooth",
    analyses: Optional[Dict[str, dict]] = None,
) -> dict:
    """
    Улучшенная политика переходов.
    Изменения vs choose_transition_policy_v4:
      - micro_xfade: stretch_dev > 0.12 (было 0.04)
      - cut: energy_jump > 0.20 (было 0.085); в smooth-режиме cut ЗАПРЕЩЁН
      - smooth: long_xfade 6-8s при хорошем score; short_xfade 4-5s иначе
      - vocal_risk (harmonic_ratio > 0.60): +2s к fade
    """
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    chroma      = float(row.get("chroma_sim", 0.8))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))

    # vocal_risk: если analyses доступен — смотрим harmonic_ratio трека A
    vocal_risk = False
    if analyses is not None:
        a_path = row.get("A_path", "")
        hr = analyses.get(str(a_path), {}).get("harmonic_ratio", 0.4)
        vocal_risk = float(hr) > 0.60

    # Severe tempo mismatch → micro_xfade (threshold 12%, не 4%)
    if stretch_dev > 0.12:
        fade = 3.0 if vocal_risk else 2.0
        return {"transition_type": "micro_xfade", "fade_sec": fade,
                "reason": "tempo_mismatch_12pct", "vocal_risk": vocal_risk}

    # Smooth / chill / rap: НИКОГДА не cut
    if route_mode in ("smooth", "rap", "chill"):
        if score2 >= 1.20 and key_d <= 2 and energy_jump < 0.07:
            fade = 8.0 if not vocal_risk else 6.0
            return {"transition_type": "long_xfade", "fade_sec": fade,
                    "reason": "high_score_smooth", "vocal_risk": vocal_risk}
        fade = 5.0 if not vocal_risk else 4.0
        return {"transition_type": "short_xfade", "fade_sec": fade,
                "reason": "default_smooth", "vocal_risk": vocal_risk}

    # Club / energy: cut только при очень резком прыжке
    if energy_jump > 0.20:
        return {"transition_type": "cut", "fade_sec": 0.25,
                "reason": "extreme_energy_jump", "vocal_risk": vocal_risk}

    if score2 >= 1.35 and chroma >= 0.90 and key_d <= 1 and energy_jump < 0.04:
        return {"transition_type": "long_xfade", "fade_sec": 4.0,
                "reason": "high_score_club", "vocal_risk": vocal_risk}

    fade = 3.0 if not vocal_risk else 3.5
    return {"transition_type": "short_xfade", "fade_sec": fade,
            "reason": "default_club", "vocal_risk": vocal_risk}


def choose_transition_policy_v4_local(row: dict, route_mode: str = "smooth") -> dict:
    """Копия оригинальной v4 для сравнения в diagnostics."""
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
    if (score2 >= 1.35 and chroma >= 0.92 and timbre >= 0.92
            and key_d <= 1 and energy_jump < 0.03 and boundary >= 0.45):
        return {"transition_type": "long_xfade",
                "fade_sec": 4.0 if route_mode == "club" else (6.0 if route_mode == "smooth" else 4.5)}
    if route_mode == "smooth":
        return {"transition_type": "short_xfade", "fade_sec": 4.2}
    if route_mode == "rap":
        return {"transition_type": "short_xfade", "fade_sec": 3.2}
    return {"transition_type": "short_xfade", "fade_sec": 2.8}


# ---------------------------------------------------------------------------
# Кастомный рендер с musical policy
# ---------------------------------------------------------------------------

def _read_and_stretch_exact(path: str, start_orig: float, heard_sec: float, rate: float, sr: int) -> np.ndarray:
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


def _read_interval_stretch(path: str, start_orig: float, end_orig: float, rate: float, sr: int) -> np.ndarray:
    rate = max(1e-4, float(rate))
    start_orig = max(0.0, float(start_orig))
    end_orig = max(start_orig, float(end_orig))
    orig_dur = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6:
        return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    return dj.time_stretch_best_effort(seg, rate=rate, sr=sr).astype(np.float32)


def render_musical_mix(
    route_df: pd.DataFrame,
    render_cfg,
    out_wav: Path,
    route_mode: str = "smooth",
    intro_heard_sec: float = 25.0,
    outro_heard_sec: float = 15.0,
    gap_sec: float = 0.02,
    analyses: Optional[Dict[str, dict]] = None,
) -> tuple[Path, pd.DataFrame, pd.DataFrame, list[dict]]:
    """
    Кастомный рендер с musical transition policy v2.
    pre_roll/post_roll из render_cfg (должны быть 6s).
    """
    if len(route_df) == 0:
        raise ValueError("route_df is empty")

    sr         = int(render_cfg.sr)
    pre_roll   = float(render_cfg.pre_roll_sec)   # 6s
    post_roll  = float(render_cfg.post_roll_sec)  # 6s
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))

    rates_df = djc.compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    pieces: List[np.ndarray] = []
    log_rows: List[dict] = []
    diag_rows: List[dict] = []
    gap = np.zeros((2, int(round(gap_sec * sr))), dtype=np.float32)

    # --- intro ---
    r0 = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[r0["A_path"]])
    intro_end_orig   = max(0.0, float(r0["exit_t"]) - pre_roll * rate_a0)
    intro_start_orig = max(0.0, intro_end_orig - intro_heard_sec * rate_a0)
    intro = _read_interval_stretch(r0["A_path"], intro_start_orig, intro_end_orig, rate_a0, sr)
    if intro.shape[1] > 0:
        pieces.append(intro)
        pieces.append(gap)
        log_rows.append({
            "kind": "intro", "track": r0.get("A_title", Path(str(r0["A_path"])).name),
            "start_orig": round(intro_start_orig, 2), "end_orig": round(intro_end_orig, 2),
            "playback_rate": round(rate_a0, 4), "heard_sec": round(intro.shape[1] / sr, 2),
        })

    # --- transitions + bodies ---
    for i in range(len(route_df)):
        row      = route_df.iloc[i].to_dict()
        rate_a   = float(rate_map[row["A_path"]])
        rate_b   = float(rate_map[row["B_path"]])

        # musical policy v2
        pol_new  = choose_transition_policy_musical(row, route_mode=route_mode, analyses=analyses)
        pol_old  = choose_transition_policy_v4_local(row, route_mode=route_mode)

        fade_sec = float(pol_new["fade_sec"])
        local_cfg = replace(render_cfg, fade_sec=fade_sec)

        # transition crossfade
        a_seg = _read_and_stretch_exact(
            row["A_path"],
            max(0.0, float(row["exit_t"]) - pre_roll * rate_a),
            pre_roll + fade_sec,
            rate_a, sr,
        )
        b_seg = _read_and_stretch_exact(
            row["B_path"],
            max(0.0, float(row["entry_t"])),
            post_roll + fade_sec,
            rate_b, sr,
        )
        n_fade = int(round(fade_sec * sr))
        trans  = dj.equal_power_crossfade(a_seg, b_seg, n=n_fade).astype(np.float32)

        pieces.append(trans)
        pieces.append(gap)

        t_type = pol_new["transition_type"]
        log_rows.append({
            "kind": "transition", "step": i + 1,
            "A_title": row.get("A_title", Path(str(row["A_path"])).name),
            "B_title": row.get("B_title", Path(str(row["B_path"])).name),
            "transition_type": t_type, "fade_sec": fade_sec,
            "rate_a": round(rate_a, 4), "rate_b": round(rate_b, 4),
            "energy_jump": row.get("energy_jump", np.nan),
            "key_distance": row.get("key_distance", np.nan),
            "stretch_ratio": row.get("stretch_ratio", np.nan),
            "heard_sec": round(trans.shape[1] / sr, 2),
        })

        # diagnostics: old vs new
        diag_rows.append({
            "step": i + 1,
            "A_title": row.get("A_title", Path(str(row["A_path"])).name),
            "B_title": row.get("B_title", Path(str(row["B_path"])).name),
            "exit_t": round(float(row["exit_t"]), 2),
            "entry_t": round(float(row["entry_t"]), 2),
            "old_transition_type": pol_old["transition_type"],
            "old_fade_sec": pol_old["fade_sec"],
            "new_transition_type": pol_new["transition_type"],
            "new_fade_sec": pol_new["fade_sec"],
            "reason": pol_new.get("reason", ""),
            "vocal_risk": pol_new.get("vocal_risk", False),
            "stretch_ratio": round(float(row.get("stretch_ratio", 1.0)), 4),
            "key_distance": row.get("key_distance", np.nan),
            "energy_jump": round(float(row.get("energy_jump", 0)), 4),
            "score2": round(float(row.get("score2", 0)), 4),
            "chroma_sim": round(float(row.get("chroma_sim", 0)), 4),
        })

        # body of B until next transition pre-roll
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if row["B_path"] != next_row["A_path"]:
                continue
            body_start = float(row["entry_t"]) + post_roll * rate_b
            body_end   = float(next_row["exit_t"]) - pre_roll * rate_b
            if body_end - body_start > 1.0:
                body = _read_interval_stretch(row["B_path"], body_start, body_end, rate_b, sr)
                if body.shape[1] > int(0.06 * sr):
                    n_sm = int(0.025 * sr)
                    fi = np.linspace(0.0, 1.0, n_sm, endpoint=False, dtype=np.float32)
                    fo = np.linspace(1.0, 0.0, n_sm, endpoint=False, dtype=np.float32)
                    body[:, :n_sm]  *= fi[None, :]
                    body[:, -n_sm:] *= fo[None, :]
                if body.shape[1] > 0:
                    pieces.append(body)
                    pieces.append(gap)
                    log_rows.append({
                        "kind": "body",
                        "track": row.get("B_title", Path(str(row["B_path"])).name),
                        "start_orig": round(body_start, 2),
                        "end_orig": round(body_end, 2),
                        "playback_rate": round(rate_b, 4),
                        "heard_sec": round(body.shape[1] / sr, 2),
                    })

    # --- outro ---
    rl = route_df.iloc[-1].to_dict()
    rate_last = float(rate_map[rl["B_path"]])
    outro_start = float(rl["entry_t"]) + post_roll * rate_last
    outro = _read_and_stretch_exact(rl["B_path"], outro_start, outro_heard_sec, rate_last, sr)
    if outro.shape[1] > 0:
        pieces.append(outro)
        log_rows.append({
            "kind": "outro", "track": rl.get("B_title", Path(str(rl["B_path"])).name),
            "start_orig": round(outro_start, 2), "playback_rate": round(rate_last, 4),
            "heard_sec": round(outro.shape[1] / sr, 2),
        })

    mix = np.concatenate([p for p in pieces if p.shape[1] > 0], axis=1)
    peak = float(np.max(np.abs(mix)) + 1e-9)
    mix  = (mix * (target_peak / peak)).astype(np.float32)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_wav, mix.T, sr)

    log_df   = pd.DataFrame(log_rows)
    rates_df_out = djc.compute_route_rates(route_df)
    return out_wav, log_df, rates_df_out, diag_rows


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log(f"  max_sec_analysis: {MAX_SEC_ANALYSIS}s  (v1 was 45s)")
log(f"  pre_roll/post_roll: 6s/6s  (v1 was 12s/12s)")

# ---------------------------------------------------------------------------
# STEP 1 — bundle
# ---------------------------------------------------------------------------
log("=== STEP 1: load_registry_bundle ===")

bundle = None
try:
    smoke_cfg = RegistryBootstrapConfig(
        cache_dir_relative=Path("data") / "registry" / "selfmade_v2_cache",
        out_dir_relative=Path("data") / "registry" / "selfmade_v2_outputs",
        prefer_self_made=True,
        self_made_only=True,
        self_made_index_path=SELF_MADE_INDEX,
        selfmade_genres=[],
        limit_tracks=LIMIT_TRACKS,
        reuse_cache=True,
    )
    analysis_cfg = dj.AnalysisConfig(
        sr_analysis=22050,
        max_sec_analysis=MAX_SEC_ANALYSIS,
        fade_sec=8.0,
        candidate_window_sec=48.0,
        local_context_sec=6.0,
    )
    render_cfg_v2 = dj.RenderConfig(
        sr=44100,
        pre_roll_sec=6.0,
        post_roll_sec=6.0,
        fade_sec=4.0,
        target_peak=0.98,
    )
    bundle = load_registry_bundle(
        dj=dj, dje=dje,
        project_dir=PROJECT_ROOT,
        analysis_cfg=analysis_cfg,
        bootstrap_cfg=smoke_cfg,
    )
    n_pool = len(bundle.pool_df)
    n_ok   = len(bundle.ok_df)
    log(f"  pool_df: {n_pool} треков  ok_df: {n_ok}")
    ds = bundle.pool_df["dataset"].value_counts().to_dict() if "dataset" in bundle.pool_df.columns else {}
    log(f"  datasets: {ds}")
    STATUS["bundle"] = f"OK ({n_ok}/{n_pool}, self_made only)"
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
        log(f"  [{anchor.genre}] {anchor.title}")
        log(f"  dataset: {anchor.row.get('dataset','n/a')}  tempo: {anchor.tempo:.1f}  energy: {anchor.energy:.3f}")
        STATUS["anchor"] = f"OK: [{anchor.genre}] {anchor.title}"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["anchor"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["anchor"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 3 — baseline route
# ---------------------------------------------------------------------------
log("=== STEP 3: run_selected_anchor_baseline ===")

artifacts = None
if anchor is not None and bundle is not None:
    try:
        artifacts = run_selected_anchor_baseline(
            dj=dj, dje=dje, djc=djc,
            bundle=bundle, anchor=anchor, djm=djm,
            n_tracks=N_ROUTE_TRACKS,
            topn=TOPN, min_keep=MIN_KEEP, retrieval_k=RETRIEVAL_K,
        )
        rdf = artifacts.route_df
        log(f"  route_len:  {len(rdf)} переходов")
        log(f"  route_mode: {artifacts.route_mode}")
        if len(rdf) > 0 and "score2" in rdf.columns:
            log(f"  mean_score2: {rdf['score2'].mean():.4f}")
        log(f"  exit_t values:  {[round(float(rdf.iloc[i]['exit_t']),1) for i in range(len(rdf))]}")
        log(f"  entry_t values: {[round(float(rdf.iloc[i]['entry_t']),1) for i in range(len(rdf))]}")
        STATUS["route"] = f"OK ({len(rdf)} переходов, mode={artifacts.route_mode})"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["route"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 4 — transition policy preview + diagnostics
# ---------------------------------------------------------------------------
log("=== STEP 4: transition policy preview ===")

diag_rows_preview: list[dict] = []
if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    route_mode = artifacts.route_mode
    counts_old: dict[str, int] = {}
    counts_new: dict[str, int] = {}
    for _, row in rdf.iterrows():
        d = row.to_dict()
        pol_old = choose_transition_policy_v4_local(d, route_mode=route_mode)
        pol_new = choose_transition_policy_musical(d, route_mode=route_mode,
                                                    analyses=bundle.analyses if bundle else None)
        t_old = pol_old["transition_type"]
        t_new = pol_new["transition_type"]
        counts_old[t_old] = counts_old.get(t_old, 0) + 1
        counts_new[t_new] = counts_new.get(t_new, 0) + 1
    log(f"  old policy types: {counts_old}")
    log(f"  new policy types: {counts_new}")

# ---------------------------------------------------------------------------
# STEP 5 — CSV
# ---------------------------------------------------------------------------
log("=== STEP 5: save CSV artifacts ===")

if artifacts is not None:
    try:
        artifacts.route_df.to_csv(OUT_TABLES / f"{PREFIX}_route.csv", index=False, encoding="utf-8")
        artifacts.summary_df.to_csv(OUT_TABLES / f"{PREFIX}_summary.csv", index=False, encoding="utf-8")
        artifacts.candidates_df.to_csv(OUT_TABLES / f"{PREFIX}_candidates.csv", index=False, encoding="utf-8")
        log(f"  route/summary/candidates saved")
        STATUS["csv"] = "OK"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["csv"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    STATUS["csv"] = "SKIP"

# ---------------------------------------------------------------------------
# STEP 6 — render
# ---------------------------------------------------------------------------
log("=== STEP 6: WAV render (musical v2) ===")

wav_path = None
diag_rows_final: list[dict] = []

if not shutil.which("ffmpeg"):
    STATUS["wav"] = "BLOCKED: ffmpeg not found"
elif artifacts is None or len(artifacts.route_df) == 0:
    STATUS["wav"] = "SKIP: no route"
else:
    rdf = artifacts.route_df.copy()
    required = {"exit_t", "entry_t", "A_path", "B_path", "stretch_ratio"}
    missing  = required - set(rdf.columns)
    if missing:
        STATUS["wav"] = f"BLOCKED: missing cols {missing}"
    else:
        try:
            wav_out = OUT_RENDERS / f"{PREFIX}.wav"
            log(f"  rendering {len(rdf)} transitions -> {wav_out}")
            out_wav, log_df, rates_df, diag_rows_final = render_musical_mix(
                route_df=rdf,
                render_cfg=render_cfg_v2,
                out_wav=wav_out,
                route_mode=artifacts.route_mode,
                intro_heard_sec=25.0,
                outro_heard_sec=15.0,
                analyses=bundle.analyses if bundle else None,
            )
            wav_size_mb = out_wav.stat().st_size / 1024 / 1024
            dur_sec = float(log_df["heard_sec"].sum()) if "heard_sec" in log_df.columns else 0
            log(f"  WAV: {wav_size_mb:.1f} MB, ~{dur_sec:.0f}s")

            # body segments in log
            n_body = int((log_df["kind"] == "body").sum()) if "kind" in log_df.columns else 0
            log(f"  body segments rendered: {n_body}")

            log_df.to_csv(OUT_TABLES / f"{PREFIX}_render_log.csv", index=False, encoding="utf-8")
            rates_df.to_csv(OUT_TABLES / f"{PREFIX}_rates.csv", index=False, encoding="utf-8")

            # transition diagnostics CSV
            if diag_rows_final:
                pd.DataFrame(diag_rows_final).to_csv(
                    OUT_TABLES / f"{PREFIX}_transition_diagnostics.csv",
                    index=False, encoding="utf-8",
                )
            wav_path = out_wav
            STATUS["wav"] = f"OK ({wav_size_mb:.1f} MB, ~{dur_sec:.0f}s)"
        except Exception:
            tb = traceback.format_exc()
            log(f"  FAIL:\n{tb}")
            STATUS["wav"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# STEP 7 — отчёт
# ---------------------------------------------------------------------------
log("=== STEP 7: save report ===")


def _overall() -> str:
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals):
        return "PARTIAL"
    if all(v.startswith("OK") for v in vals):
        return "READY"
    return "PARTIAL"


overall = _overall()
ts = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

# report.md
report_lines: list[str] = [
    f"# {PREFIX}_report\n",
    f"**Дата:** {ts}  ",
    f"**Статус:** `{overall}`  ",
    f"**Elapsed:** {elapsed:.0f}s\n",
    "## Ключевые параметры v2\n",
    "| Параметр | v1 (baseline) | v2 (transition-aware) |",
    "|----------|--------------|----------------------|",
    "| max_sec_analysis | 45s | **90s** |",
    "| pre_roll / post_roll | 12s / 12s | **6s / 6s** |",
    "| cut threshold (energy_jump) | 0.085 | **0.20** |",
    "| micro_xfade threshold (stretch_dev) | 0.04 | **0.12** |",
    "| smooth mode cut allowed | yes | **no** |",
    "| long_xfade in smooth | 6s (rare) | **6-8s (common)** |",
    "| intro_heard_sec | 10s | **25s** |",
    "",
    "## Статус\n",
    "| Шаг | Статус |",
    "|-----|--------|",
]
for k, v in STATUS.items():
    report_lines.append(f"| {k} | {v} |")

if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    report_lines += [
        "",
        "## Route\n",
        f"| Метрика | Значение |",
        f"|---------|---------|",
        f"| Переходов | {len(rdf)} |",
        f"| route_mode | {artifacts.route_mode} |",
    ]
    for col, lbl in [("score2","mean score2"),("energy_jump","mean energy_jump"),
                     ("key_distance","mean key_distance"),("stretch_ratio","mean stretch_ratio")]:
        if col in rdf.columns:
            report_lines.append(f"| {lbl} | {float(pd.to_numeric(rdf[col],errors='coerce').mean()):.4f} |")

    report_lines += ["", "### Треки маршрута\n"]
    tracks: list[str] = []
    if "A_path" in rdf.columns:
        tracks.append(str(rdf.iloc[0]["A_path"]))
    if "B_path" in rdf.columns:
        tracks.extend(rdf["B_path"].astype(str).tolist())
    for i, t in enumerate(tracks, 1):
        report_lines.append(f"{i}. `{Path(t).name}`")

if diag_rows_final:
    report_lines += ["", "## Transition diagnostics\n",
                     "| # | A | B | old | new | fade | reason | vocal_risk |",
                     "|---|---|---|-----|-----|------|--------|------------|"]
    for d in diag_rows_final:
        report_lines.append(
            f"| {d['step']} | {d['A_title'][:20]} | {d['B_title'][:20]} "
            f"| {d['old_transition_type']}/{d['old_fade_sec']}s "
            f"| {d['new_transition_type']}/{d['new_fade_sec']}s "
            f"| {d['new_fade_sec']}s | {d['reason']} | {d['vocal_risk']} |"
        )

if wav_path is not None:
    report_lines += ["", f"## WAV\n- `{wav_path}`  ({wav_path.stat().st_size/1024/1024:.1f} MB)"]

report_lines += ["", "## Лог\n", "```", *LOG, "```", f"\n---\n*{ts}*\n"]
(OUT_REPORTS / f"{PREFIX}_report.md").write_text("\n".join(report_lines), encoding="utf-8")

# runtime_log.md
rt_lines = [
    f"# {PREFIX}_runtime_log\n",
    f"**Дата:** {ts}  **Итог:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
    "## Статус\n",
]
for k, v in STATUS.items():
    rt_lines.append(f"- **{k}**: {v}")
if diag_rows_final:
    rt_lines += ["", "## Transition policy: old vs new\n",
                 "| step | old_type | old_fade | new_type | new_fade | reason |",
                 "|------|----------|----------|----------|----------|--------|"]
    for d in diag_rows_final:
        rt_lines.append(
            f"| {d['step']} | {d['old_transition_type']} | {d['old_fade_sec']}s "
            f"| {d['new_transition_type']} | {d['new_fade_sec']}s | {d['reason']} |"
        )
rt_lines += ["", "## Лог", "```", *LOG, "```", f"\n---\n*{ts}*\n"]
(OUT_REPORTS / f"{PREFIX}_runtime_log.md").write_text("\n".join(rt_lines), encoding="utf-8")

# status CSV
with open(OUT_TABLES / f"{PREFIX}_status.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["step", "status"])
    for k, v in STATUS.items():
        w.writerow([k, v])

log(f"  report/runtime_log/status saved")

# ---------------------------------------------------------------------------
# Финальный вывод
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print(f"  SELFMADE TRANSITION V2: {overall}")
print("=" * 60)
for k, v in STATUS.items():
    icon = "+" if v.startswith("OK") else ("~" if v.startswith("SKIP") else "x")
    print(f"  {icon} {k:10s}: {v}")
print()
print(f"  Artifacts:")
for p in [
    OUT_TABLES  / f"{PREFIX}_route.csv",
    OUT_TABLES  / f"{PREFIX}_summary.csv",
    OUT_TABLES  / f"{PREFIX}_candidates.csv",
    OUT_TABLES  / f"{PREFIX}_status.csv",
    OUT_TABLES  / f"{PREFIX}_transition_diagnostics.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    icon = "+" if p.exists() else "x"
    print(f"    {icon} {p.relative_to(PROJECT_ROOT)}")
if wav_path:
    print(f"    + {wav_path.relative_to(PROJECT_ROOT)}")
print()
