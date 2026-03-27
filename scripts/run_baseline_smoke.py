"""
run_baseline_smoke.py — первый реальный baseline smoke run в новом контуре.

Читает данные из E:\Диплом (read-only) через paths.py.
Пишет всё в E:\Диплом_Claude.

Артефакты:
  outputs/tables/baseline_smoke_route.csv
  outputs/tables/baseline_smoke_summary.csv
  outputs/tables/baseline_smoke_candidates.csv
  reports/baseline_smoke_report.md
  outputs/renders/baseline_smoke.wav  (если ffmpeg доступен)
"""
from __future__ import annotations

import sys
import shutil
import traceback
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# sys.path setup — должен быть первым
# ---------------------------------------------------------------------------
_ROOT = Path(__file__).resolve().parent.parent          # E:\Диплом_Claude
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "scripts"))
sys.path.insert(0, str(_ROOT))

# ---------------------------------------------------------------------------
# Импорты
# ---------------------------------------------------------------------------
import numpy as np
import pandas as pd

from paths import PROJECT_ROOT, SOURCE_ROOT, LIBRARY_DB, REGISTRY_DIR

from dj_route.bootstrap import RegistryBootstrapConfig, load_registry_bundle
from dj_route.anchors   import resolve_anchor
from dj_route.baseline  import run_selected_anchor_baseline, summarize_route_basic
from dj_route.outputs   import save_route_artifacts

import route_dj_core     as dj
import dj_experiments    as dje
import dj_metrics        as djm
import dj_continuous_route as djc

# ---------------------------------------------------------------------------
# Параметры smoke run
# ---------------------------------------------------------------------------
LIMIT_TRACKS      = 80
MAX_SEC_ANALYSIS  = 60.0      # анализируем только первые 60 с трека
ANCHOR_SEED       = 42
N_ROUTE_TRACKS    = 8
TOPN              = 15
MIN_KEEP          = 5
RETRIEVAL_K       = 160

OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"

for d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    d.mkdir(parents=True, exist_ok=True)

LOG: list[str] = []
STATUS: dict[str, str] = {}


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG.append(line)


# ---------------------------------------------------------------------------
# Step 1 — загрузка bundle
# ---------------------------------------------------------------------------
log("=== STEP 1: load_registry_bundle ===")
log(f"  LIBRARY_DB  = {LIBRARY_DB}  exists={LIBRARY_DB.exists()}")
log(f"  prefer_self_made = False  (smoke: только DB)")
log(f"  limit_tracks = {LIMIT_TRACKS}  max_sec_analysis = {MAX_SEC_ANALYSIS}s")

bundle = None
try:
    smoke_cfg = RegistryBootstrapConfig(
        prefer_self_made=False,
        limit_tracks=LIMIT_TRACKS,
        reuse_cache=True,
        save_pool_csv=True,
        save_meta_csv=True,
    )
    smoke_analysis_cfg = dj.AnalysisConfig(
        sr_analysis=22050,
        max_sec_analysis=MAX_SEC_ANALYSIS,
        fade_sec=8.0,
        candidate_window_sec=48.0,
        local_context_sec=6.0,
    )
    bundle = load_registry_bundle(
        dj=dj,
        dje=dje,
        project_dir=PROJECT_ROOT,
        analysis_cfg=smoke_analysis_cfg,
        bootstrap_cfg=smoke_cfg,
    )
    n_pool = len(bundle.pool_df)
    n_ok   = len(bundle.ok_df)
    log(f"  pool_df: {n_pool} треков")
    log(f"  ok_df:   {n_ok} треков (без ошибок анализа)")
    log(f"  cache:   {bundle.paths.an_pkl}")
    STATUS["bundle"] = f"OK ({n_ok}/{n_pool} треков)"
except Exception:
    tb = traceback.format_exc()
    log(f"  FAIL:\n{tb}")
    STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# Step 2 — выбор anchor
# ---------------------------------------------------------------------------
log("=== STEP 2: anchor selection ===")

anchor = None
if bundle is not None and len(bundle.ok_df) > 0:
    try:
        anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
        log(f"  anchor: [{anchor.genre}] {anchor.title}")
        log(f"  path:   {anchor.path}")
        log(f"  tempo:  {anchor.tempo:.1f}  energy: {anchor.energy:.3f}")
        STATUS["anchor"] = f"OK: [{anchor.genre}] {anchor.title}"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["anchor"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    log("  SKIP — bundle not available или ok_df пуст")
    STATUS["anchor"] = "SKIP"

# ---------------------------------------------------------------------------
# Step 3 — baseline route
# ---------------------------------------------------------------------------
log("=== STEP 3: run_selected_anchor_baseline ===")

artifacts = None
if anchor is not None and bundle is not None:
    try:
        artifacts = run_selected_anchor_baseline(
            dj=dj,
            dje=dje,
            djc=djc,
            bundle=bundle,
            anchor=anchor,
            djm=djm,
            n_tracks=N_ROUTE_TRACKS,
            topn=TOPN,
            min_keep=MIN_KEEP,
            retrieval_k=RETRIEVAL_K,
        )
        n_route = len(artifacts.route_df)
        n_cand  = len(artifacts.candidates_df)
        log(f"  route_len:    {n_route} переходов")
        log(f"  candidates:   {n_cand}")
        log(f"  route_mode:   {artifacts.route_mode}")
        if n_route > 0 and "score2" in artifacts.route_df.columns:
            log(f"  mean_score2:  {artifacts.route_df['score2'].mean():.4f}")
        STATUS["route"] = f"OK ({n_route} переходов, mode={artifacts.route_mode})"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    log("  SKIP — anchor или bundle недоступны")
    STATUS["route"] = "SKIP"

# ---------------------------------------------------------------------------
# Step 4 — сохраняем CSV-артефакты
# ---------------------------------------------------------------------------
log("=== STEP 4: save CSV artifacts ===")

if artifacts is not None:
    try:
        # route
        route_path = OUT_TABLES / "baseline_smoke_route.csv"
        artifacts.route_df.to_csv(route_path, index=False, encoding="utf-8")
        log(f"  route CSV:      {route_path}  ({len(artifacts.route_df)} строк)")

        # summary
        summary_path = OUT_TABLES / "baseline_smoke_summary.csv"
        artifacts.summary_df.to_csv(summary_path, index=False, encoding="utf-8")
        log(f"  summary CSV:    {summary_path}")

        # candidates
        cand_path = OUT_TABLES / "baseline_smoke_candidates.csv"
        artifacts.candidates_df.to_csv(cand_path, index=False, encoding="utf-8")
        log(f"  candidates CSV: {cand_path}  ({len(artifacts.candidates_df)} строк)")

        STATUS["csv"] = "OK"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["csv"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    log("  SKIP — нет artifacts")
    STATUS["csv"] = "SKIP"

# ---------------------------------------------------------------------------
# Step 5 (E) — WAV render
# ---------------------------------------------------------------------------
log("=== STEP 5: WAV render ===")

wav_path = None
ffmpeg_ok = bool(shutil.which("ffmpeg"))
log(f"  ffmpeg available: {ffmpeg_ok}")

if not ffmpeg_ok:
    log("  BLOCKER: ffmpeg не найден в PATH")
    STATUS["wav"] = "BLOCKED: ffmpeg not found"
elif artifacts is None or len(artifacts.route_df) == 0:
    log("  SKIP — нет route_df")
    STATUS["wav"] = "SKIP: no route"
else:
    route_df = artifacts.route_df.copy()
    required_cols = {"exit_t", "entry_t", "A_path", "B_path", "stretch_ratio"}
    missing = required_cols - set(route_df.columns)
    if missing:
        log(f"  BLOCKER: отсутствуют колонки {missing}")
        STATUS["wav"] = f"BLOCKED: missing cols {missing}"
    else:
        try:
            render_cfg = dj.RenderConfig(
                sr=44100,
                pre_roll_sec=12.0,     # shorter for smoke
                post_roll_sec=12.0,
                fade_sec=4.0,
                target_peak=0.98,
            )
            wav_out = OUT_RENDERS / "baseline_smoke.wav"
            log(f"  rendering {len(route_df)} transitions -> {wav_out}")
            out_wav, log_df, rates_df = djc.render_continuous_route_mix(
                dj=dj,
                route_df=route_df,
                render_cfg=render_cfg,
                out_wav=wav_out,
                route_mode=artifacts.route_mode,
                intro_heard_sec=10.0,
                outro_heard_sec=10.0,
            )
            wav_size_mb = out_wav.stat().st_size / 1024 / 1024
            dur_sec = log_df["heard_sec"].sum() if "heard_sec" in log_df.columns else 0
            log(f"  WAV saved: {out_wav}  ({wav_size_mb:.1f} MB, ~{dur_sec:.0f}s)")
            wav_path = out_wav

            # log
            log_csv = OUT_TABLES / "baseline_smoke_render_log.csv"
            log_df.to_csv(log_csv, index=False, encoding="utf-8")
            rates_df.to_csv(OUT_TABLES / "baseline_smoke_rates.csv", index=False, encoding="utf-8")
            log(f"  render log: {log_csv}")
            STATUS["wav"] = f"OK ({wav_size_mb:.1f} MB, ~{dur_sec:.0f}s)"
        except Exception:
            tb = traceback.format_exc()
            log(f"  FAIL:\n{tb}")
            STATUS["wav"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# Step 6 — отчёт
# ---------------------------------------------------------------------------
log("=== STEP 6: save report ===")

def _overall() -> str:
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") or v.startswith("BLOCKED") for v in vals):
        return "PARTIAL"
    if all(v.startswith("OK") for v in vals):
        return "READY"
    return "PARTIAL"

overall = _overall()
ts = datetime.now().strftime("%Y-%m-%d %H:%M")

report_lines: list[str] = [
    "# baseline_smoke_report\n",
    f"**Дата:** {ts}  ",
    f"**Статус:** `{overall}`\n",
    "## Параметры\n",
    f"| Параметр | Значение |",
    f"|----------|---------|",
    f"| limit_tracks | {LIMIT_TRACKS} |",
    f"| max_sec_analysis | {MAX_SEC_ANALYSIS}s |",
    f"| anchor_seed | {ANCHOR_SEED} |",
    f"| n_route_tracks | {N_ROUTE_TRACKS} |",
    f"| prefer_self_made | False |",
    f"| LIBRARY_DB | {LIBRARY_DB} |",
    "",
    "## Статус шагов\n",
    "| Шаг | Статус |",
    "|-----|--------|",
]
for k, v in STATUS.items():
    icon = "✓" if v.startswith("OK") else ("⚠" if v == "SKIP" else "✗")
    report_lines.append(f"| {k} | {icon} {v} |")

if anchor is not None:
    report_lines += [
        "",
        "## Anchor\n",
        f"- Жанр: `{anchor.genre}`",
        f"- Трек: `{anchor.title}`",
        f"- Путь: `{anchor.path}`",
        f"- Tempo: {anchor.tempo:.1f} BPM  Energy: {anchor.energy:.3f}",
    ]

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
    for col, label in [("score2","mean score2"),("energy_jump","mean energy_jump"),
                       ("key_distance","mean key_distance"),("stretch_ratio","mean stretch_ratio")]:
        if col in rdf.columns:
            report_lines.append(f"| {label} | {float(pd.to_numeric(rdf[col],errors='coerce').mean()):.4f} |")

    report_lines += ["", "### Треки в маршруте\n"]
    tracks: list[str] = []
    if "A_path" in rdf.columns:
        tracks.append(str(rdf.iloc[0]["A_path"]))
    if "B_path" in rdf.columns:
        tracks.extend(rdf["B_path"].astype(str).tolist())
    for i, t in enumerate(tracks, 1):
        report_lines.append(f"{i}. `{Path(t).name}`")

if wav_path is not None:
    report_lines += [
        "",
        f"## WAV\n",
        f"- Путь: `{wav_path}`",
        f"- Размер: {wav_path.stat().st_size / 1024 / 1024:.1f} MB",
    ]

report_lines += [
    "",
    "## Лог\n",
    "```",
    *LOG,
    "```",
    f"\n---\n*Сгенерировано: {ts}*\n",
]

report_path = OUT_REPORTS / "baseline_smoke_report.md"
report_path.write_text("\n".join(report_lines), encoding="utf-8")
log(f"  report: {report_path}")

# status CSV
import csv
status_path = OUT_TABLES / "baseline_smoke_status.csv"
with open(status_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["step", "status"])
    for k, v in STATUS.items():
        w.writerow([k, v])
log(f"  status CSV: {status_path}")

# ---------------------------------------------------------------------------
# Финальный вывод
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print(f"  BASELINE SMOKE RUN: {overall}")
print("=" * 60)
for k, v in STATUS.items():
    icon = "+" if v.startswith("OK") else ("~" if v == "SKIP" else "x")
    print(f"  {icon} {k:12s}: {v}")
print()
print(f"  Artifacts in {PROJECT_ROOT}:")
for p in [
    OUT_TABLES  / "baseline_smoke_route.csv",
    OUT_TABLES  / "baseline_smoke_summary.csv",
    OUT_TABLES  / "baseline_smoke_candidates.csv",
    OUT_TABLES  / "baseline_smoke_status.csv",
    OUT_REPORTS / "baseline_smoke_report.md",
]:
    exists = "+" if p.exists() else "x"
    print(f"    {exists} {p.relative_to(PROJECT_ROOT)}")
if wav_path:
    print(f"    + {wav_path.relative_to(PROJECT_ROOT)}")
print()
