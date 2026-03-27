"""
run_selfmade_baseline_smoke.py — self-made only baseline smoke run.

Загружает треки ТОЛЬКО из self-made индекса (E:\Диплом\data\registry\...),
никакие library.db / unmixdb / fma треки не используются.

Читает данные из E:\Диплом (read-only) через paths.py.
Пишет всё в E:\Диплом_Claude.

Артефакты:
  outputs/tables/selfmade_baseline_smoke_route.csv
  outputs/tables/selfmade_baseline_smoke_summary.csv
  outputs/tables/selfmade_baseline_smoke_candidates.csv
  outputs/tables/selfmade_baseline_smoke_status.csv
  reports/selfmade_baseline_smoke_report.md
  reports/selfmade_baseline_smoke_runtime_log.md
  outputs/renders/selfmade_baseline_smoke.wav  (если ffmpeg доступен)
"""
from __future__ import annotations

import csv
import sys
import shutil
import traceback
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# sys.path setup — первым
# ---------------------------------------------------------------------------
_ROOT = Path(__file__).resolve().parent.parent          # E:\Диплом_Claude
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "scripts"))
sys.path.insert(0, str(_ROOT))

# ---------------------------------------------------------------------------
# Импорты
# ---------------------------------------------------------------------------
import pandas as pd

from paths import PROJECT_ROOT, SOURCE_ROOT, LIBRARY_DB, REGISTRY_DIR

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
LIMIT_TRACKS     = 60          # умеренно, чтобы холодный анализ прошёл быстро
MAX_SEC_ANALYSIS = 45.0        # секунды первого сегмента трека на анализ
ANCHOR_SEED      = 42          # детерминированный выбор
N_ROUTE_TRACKS   = 8
TOPN             = 15
MIN_KEEP         = 5
RETRIEVAL_K      = 120

# self-made index из архива
SELF_MADE_INDEX  = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"

# выходные директории
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_RENDERS = PROJECT_ROOT / "outputs" / "renders"
OUT_REPORTS = PROJECT_ROOT / "reports"

for _d in [OUT_TABLES, OUT_RENDERS, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Логирование
# ---------------------------------------------------------------------------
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
# Предварительная проверка
# ---------------------------------------------------------------------------
log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log(f"  LIBRARY_DB:      {LIBRARY_DB}  exists={LIBRARY_DB.exists()}")

if not SELF_MADE_INDEX.exists():
    log("  BLOCKER: self_made index не найден!")
    STATUS["precheck"] = f"BLOCKED: {SELF_MADE_INDEX} not found"
else:
    import pandas as _pd_check
    _idx = _pd_check.read_csv(SELF_MADE_INDEX)
    _idx["_exists"] = _idx["path"].apply(lambda p: Path(str(p)).exists())
    _total = len(_idx)
    _exist = int(_idx["_exists"].sum())
    log(f"  index: {_total} треков, из них существуют: {_exist}")
    log(f"  genres: {dict(_idx['genre'].value_counts())}")
    STATUS["precheck"] = f"OK ({_exist}/{_total} файлов доступны)"
    del _idx, _pd_check, _total, _exist

# ---------------------------------------------------------------------------
# Step 1 — загрузка bundle (self-made only)
# ---------------------------------------------------------------------------
log("=== STEP 1: load_registry_bundle (self-made only) ===")
log(f"  self_made_only = True  |  selfmade_genres = [] (все жанры)")
log(f"  limit_tracks = {LIMIT_TRACKS}  max_sec_analysis = {MAX_SEC_ANALYSIS}s")
log(f"  SELF_MADE_INDEX = {SELF_MADE_INDEX}")

bundle = None
try:
    smoke_cfg = RegistryBootstrapConfig(
        cache_dir_relative=Path("data") / "registry" / "selfmade_smoke_v1_cache",
        out_dir_relative=Path("data") / "registry" / "selfmade_smoke_v1_outputs",
        prefer_self_made=True,
        self_made_only=True,
        self_made_index_path=SELF_MADE_INDEX,
        selfmade_genres=[],             # без фильтрации по жанру — берём все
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

    # Проверка: все ли треки self_made?
    if "dataset" in bundle.pool_df.columns:
        ds_counts = bundle.pool_df["dataset"].value_counts().to_dict()
        log(f"  datasets in pool: {ds_counts}")
        non_sm = {k: v for k, v in ds_counts.items() if k != "self_made"}
        if non_sm:
            log(f"  WARNING: в пуле есть не-self_made треки: {non_sm}")
        else:
            log(f"  OK: все треки self_made")
    STATUS["bundle"] = f"OK ({n_ok}/{n_pool} треков, self_made only)"

except Exception:
    tb = traceback.format_exc()
    log(f"  FAIL:\n{tb}")
    STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# Step 2 — anchor (из self-made пула)
# ---------------------------------------------------------------------------
log("=== STEP 2: anchor selection ===")

anchor = None
if bundle is not None and len(bundle.ok_df) > 0:
    try:
        anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
        log(f"  anchor:  [{anchor.genre}] {anchor.title}")
        log(f"  path:    {anchor.path}")
        log(f"  dataset: {anchor.row.get('dataset', 'n/a')}")
        log(f"  tempo:   {anchor.tempo:.1f}  energy: {anchor.energy:.3f}")
        # Проверка: anchor точно self_made?
        ds_anchor = str(anchor.row.get("dataset", "unknown"))
        if ds_anchor != "self_made":
            log(f"  WARNING: anchor dataset = '{ds_anchor}', ожидался 'self_made'!")
            STATUS["anchor"] = f"WARN (dataset={ds_anchor}): {anchor.title}"
        else:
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
        log(f"  route_len:  {n_route} переходов")
        log(f"  candidates: {n_cand}")
        log(f"  route_mode: {artifacts.route_mode}")
        if n_route > 0 and "score2" in artifacts.route_df.columns:
            log(f"  mean_score2: {artifacts.route_df['score2'].mean():.4f}")
        STATUS["route"] = f"OK ({n_route} переходов, mode={artifacts.route_mode})"
    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    log("  SKIP — anchor или bundle недоступны")
    STATUS["route"] = "SKIP"

# ---------------------------------------------------------------------------
# Step 4 — CSV артефакты
# ---------------------------------------------------------------------------
log("=== STEP 4: save CSV artifacts ===")

if artifacts is not None:
    try:
        route_path = OUT_TABLES / "selfmade_baseline_smoke_route.csv"
        artifacts.route_df.to_csv(route_path, index=False, encoding="utf-8")
        log(f"  route CSV:      {route_path}  ({len(artifacts.route_df)} строк)")

        summary_path = OUT_TABLES / "selfmade_baseline_smoke_summary.csv"
        artifacts.summary_df.to_csv(summary_path, index=False, encoding="utf-8")
        log(f"  summary CSV:    {summary_path}")

        cand_path = OUT_TABLES / "selfmade_baseline_smoke_candidates.csv"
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
# Step 5 (G) — диагностика: проверка dataset/genre в route
# ---------------------------------------------------------------------------
log("=== STEP 5: dataset diagnostics ===")

diag_ok = True
if bundle is not None and artifacts is not None:
    try:
        rdf = artifacts.route_df

        # Первые 3 пути из пула
        pool_paths = bundle.pool_df["path"].head(3).tolist()
        log("  pool (first 3 paths):")
        for p in pool_paths:
            log(f"    {p}")

        # Первые 3 пути из route
        route_paths: list[str] = []
        if "A_path" in rdf.columns:
            route_paths.append(str(rdf.iloc[0]["A_path"]))
        if "B_path" in rdf.columns:
            route_paths.extend(rdf["B_path"].astype(str).tolist())
        log("  route (first 3 paths):")
        for p in route_paths[:3]:
            log(f"    {p}")

        # dataset / genre для route
        if "A_path" in rdf.columns and "B_path" in rdf.columns:
            all_route_paths = [str(rdf.iloc[0]["A_path"])] + rdf["B_path"].astype(str).tolist()
            route_pool = bundle.pool_df[bundle.pool_df["path"].isin(all_route_paths)]
            if "dataset" in route_pool.columns:
                ds_route = route_pool["dataset"].value_counts().to_dict()
                log(f"  datasets in route: {ds_route}")
                non_sm_route = {k: v for k, v in ds_route.items() if k != "self_made"}
                if non_sm_route:
                    log(f"  FAIL: в route есть не-self_made треки: {non_sm_route}")
                    STATUS["diag"] = f"FAIL: non-self_made in route: {non_sm_route}"
                    diag_ok = False
                else:
                    log(f"  OK: все треки в route — self_made")
                    STATUS["diag"] = "OK: all route tracks are self_made"
            else:
                log("  dataset column not in pool_df — skip check")
                STATUS["diag"] = "SKIP: no dataset column"
        else:
            log("  SKIP — A_path/B_path not in route_df")
            STATUS["diag"] = "SKIP: no path columns"

    except Exception:
        tb = traceback.format_exc()
        log(f"  FAIL:\n{tb}")
        STATUS["diag"] = f"FAIL: {tb.splitlines()[-1]}"
else:
    log("  SKIP — bundle или artifacts недоступны")
    STATUS["diag"] = "SKIP"

# ---------------------------------------------------------------------------
# Step 6 — WAV render
# ---------------------------------------------------------------------------
log("=== STEP 6: WAV render ===")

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
                pre_roll_sec=12.0,
                post_roll_sec=12.0,
                fade_sec=4.0,
                target_peak=0.98,
            )
            wav_out = OUT_RENDERS / "selfmade_baseline_smoke.wav"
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

            log_csv = OUT_TABLES / "selfmade_baseline_smoke_render_log.csv"
            log_df.to_csv(log_csv, index=False, encoding="utf-8")
            rates_df.to_csv(OUT_TABLES / "selfmade_baseline_smoke_rates.csv", index=False, encoding="utf-8")
            log(f"  render log: {log_csv}")
            STATUS["wav"] = f"OK ({wav_size_mb:.1f} MB, ~{dur_sec:.0f}s)"

        except Exception:
            tb = traceback.format_exc()
            log(f"  FAIL:\n{tb}")
            STATUS["wav"] = f"FAIL: {tb.splitlines()[-1]}"

# ---------------------------------------------------------------------------
# Step 7 — отчёт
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
    "# selfmade_baseline_smoke_report\n",
    f"**Дата:** {ts}  ",
    f"**Статус:** `{overall}`\n",
    "## Параметры\n",
    "| Параметр | Значение |",
    "|----------|---------|",
    f"| limit_tracks | {LIMIT_TRACKS} |",
    f"| max_sec_analysis | {MAX_SEC_ANALYSIS}s |",
    f"| anchor_seed | {ANCHOR_SEED} |",
    f"| n_route_tracks | {N_ROUTE_TRACKS} |",
    f"| self_made_only | True |",
    f"| selfmade_genres | [] (все) |",
    f"| SELF_MADE_INDEX | {SELF_MADE_INDEX} |",
    "",
    "## Статус шагов\n",
    "| Шаг | Статус |",
    "|-----|--------|",
]
for k, v in STATUS.items():
    icon = "OK" if v.startswith("OK") else ("WARN" if v.startswith("WARN") else ("SKIP" if v == "SKIP" else "FAIL"))
    report_lines.append(f"| {k} | {icon}: {v} |")

if anchor is not None:
    report_lines += [
        "",
        "## Anchor\n",
        f"- Жанр: `{anchor.genre}`",
        f"- Dataset: `{anchor.row.get('dataset', 'n/a')}`",
        f"- Трек: `{anchor.title}`",
        f"- Путь: `{anchor.path}`",
        f"- Tempo: {anchor.tempo:.1f} BPM  Energy: {anchor.energy:.3f}",
    ]

if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    report_lines += [
        "",
        "## Route\n",
        "| Метрика | Значение |",
        "|---------|---------|",
        f"| Переходов | {len(rdf)} |",
        f"| route_mode | {artifacts.route_mode} |",
    ]
    for col, label in [("score2", "mean score2"), ("energy_jump", "mean energy_jump"),
                       ("key_distance", "mean key_distance"), ("stretch_ratio", "mean stretch_ratio")]:
        if col in rdf.columns:
            report_lines.append(
                f"| {label} | {float(pd.to_numeric(rdf[col], errors='coerce').mean()):.4f} |"
            )

    # dataset column check
    if "dataset" in bundle.pool_df.columns:
        all_paths = []
        if "A_path" in rdf.columns:
            all_paths.append(str(rdf.iloc[0]["A_path"]))
        if "B_path" in rdf.columns:
            all_paths.extend(rdf["B_path"].astype(str).tolist())
        route_pool = bundle.pool_df[bundle.pool_df["path"].isin(all_paths)]
        ds_route = route_pool["dataset"].value_counts().to_dict()
        report_lines += [
            "",
            f"**Datasets в route:** {ds_route}",
        ]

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
        "## WAV\n",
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

report_path = OUT_REPORTS / "selfmade_baseline_smoke_report.md"
report_path.write_text("\n".join(report_lines), encoding="utf-8")
log(f"  report: {report_path}")

# runtime_log.md — тайминг и факты
elapsed_min = elapsed / 60
runtime_lines: list[str] = [
    "# selfmade_baseline_smoke_runtime_log\n",
    f"**Дата:** {ts}",
    f"**Итог:** `{overall}`",
    f"**Elapsed:** {elapsed:.0f}s (~{elapsed_min:.1f} мин)\n",
    "## Статус шагов\n",
    "| Шаг | Статус |",
    "|-----|--------|",
]
for k, v in STATUS.items():
    runtime_lines.append(f"| {k} | {v} |")

if artifacts is not None and len(artifacts.route_df) > 0:
    rdf = artifacts.route_df
    runtime_lines += [
        "",
        f"## Route summary",
        f"- route_len: {len(rdf)} переходов",
        f"- route_mode: {artifacts.route_mode}",
    ]
    if "score2" in rdf.columns:
        runtime_lines.append(f"- mean_score2: {rdf['score2'].mean():.4f}")

if wav_path is not None:
    runtime_lines.append(f"\n## WAV\n- {wav_path}  ({wav_path.stat().st_size/1024/1024:.1f} MB)")

runtime_lines += ["", "## Лог", "```", *LOG, "```", f"\n---\n*{ts}*\n"]

rtlog_path = OUT_REPORTS / "selfmade_baseline_smoke_runtime_log.md"
rtlog_path.write_text("\n".join(runtime_lines), encoding="utf-8")
log(f"  runtime log: {rtlog_path}")

# status CSV
status_path = OUT_TABLES / "selfmade_baseline_smoke_status.csv"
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
print(f"  SELFMADE BASELINE SMOKE: {overall}")
print("=" * 60)
for k, v in STATUS.items():
    icon = "+" if v.startswith("OK") else ("~" if v.startswith("SKIP") or v.startswith("WARN") else "x")
    print(f"  {icon} {k:12s}: {v}")
print()
print(f"  Artifacts in {PROJECT_ROOT}:")
for p in [
    OUT_TABLES  / "selfmade_baseline_smoke_route.csv",
    OUT_TABLES  / "selfmade_baseline_smoke_summary.csv",
    OUT_TABLES  / "selfmade_baseline_smoke_candidates.csv",
    OUT_TABLES  / "selfmade_baseline_smoke_status.csv",
    OUT_REPORTS / "selfmade_baseline_smoke_report.md",
    OUT_REPORTS / "selfmade_baseline_smoke_runtime_log.md",
]:
    icon = "+" if p.exists() else "x"
    print(f"    {icon} {p.relative_to(PROJECT_ROOT)}")
if wav_path:
    print(f"    + {wav_path.relative_to(PROJECT_ROOT)}")
print()
