"""
preflight_core.py — проверка готовности перенесённого ядра dj_route.

Запуск:
    python scripts/preflight_core.py

Сохраняет:
    reports/preflight_core_report.md
    outputs/tables/preflight_core_status.csv
"""
from __future__ import annotations

import csv
import importlib
import sys
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Корень проекта — два уровня выше этого файла (scripts/ -> project_root)
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT))

REPORTS_DIR = PROJECT_ROOT / "reports"
TABLES_DIR  = PROJECT_ROOT / "outputs" / "tables"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
TABLES_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Структура результата
# ---------------------------------------------------------------------------

@dataclass
class Check:
    section: str
    name: str
    status: str       # OK / WARN / FAIL
    detail: str = ""


Results: list[Check] = []


def ok(section: str, name: str, detail: str = "") -> None:
    Results.append(Check(section, name, "OK", detail))


def warn(section: str, name: str, detail: str = "") -> None:
    Results.append(Check(section, name, "WARN", detail))


def fail(section: str, name: str, detail: str = "") -> None:
    Results.append(Check(section, name, "FAIL", detail))


# ---------------------------------------------------------------------------
# A. Пути из paths.py
# ---------------------------------------------------------------------------

def check_paths() -> None:
    section = "A.paths"
    try:
        import paths as P
        targets = {
            "PROJECT_ROOT":  P.PROJECT_ROOT,
            "SOURCE_ROOT":   P.SOURCE_ROOT,
            "DATA_DIR":      P.DATA_DIR,
            "LIBRARY_DB":    P.LIBRARY_DB,
            "SELF_MADE_DIR": P.SELF_MADE_DIR,
            "REGISTRY_DIR":  P.REGISTRY_DIR,
            "SOURCE_NB_DIR": P.SOURCE_NB_DIR,
        }
        for name, path in targets.items():
            if path.exists():
                ok(section, name, str(path))
            else:
                fail(section, name, f"NOT FOUND: {path}")
    except Exception as e:
        fail(section, "paths.py import", str(e))


# ---------------------------------------------------------------------------
# B. Папки и запись в новом контуре
# ---------------------------------------------------------------------------

def check_writable_dirs() -> None:
    section = "B.dirs"
    dirs = [
        PROJECT_ROOT / "outputs",
        PROJECT_ROOT / "outputs" / "cache",
        PROJECT_ROOT / "outputs" / "renders",
        PROJECT_ROOT / "outputs" / "tables",
        PROJECT_ROOT / "reports",
        PROJECT_ROOT / "docs",
    ]
    for d in dirs:
        rel = d.relative_to(PROJECT_ROOT)
        if not d.exists():
            fail(section, str(rel), "directory missing")
            continue
        probe = d / ".preflight_write_probe"
        try:
            probe.write_text("ok")
            probe.unlink()
            ok(section, str(rel), "exists + writable")
        except Exception as e:
            warn(section, str(rel), f"exists but not writable: {e}")


# ---------------------------------------------------------------------------
# C. Импорт модулей dj_route
# ---------------------------------------------------------------------------

def check_imports() -> None:
    section = "C.imports"
    modules = [
        "dj_route.config",
        "dj_route.presets",
        "dj_route.schemas",
        "dj_route.outputs",
        "dj_route.context",
        "dj_route.anchors",
        "dj_route.bootstrap",
        "dj_route.structure",
    ]
    for mod in modules:
        try:
            importlib.import_module(mod)
            ok(section, mod)
        except Exception as e:
            fail(section, mod, str(e))


# ---------------------------------------------------------------------------
# D. Проверки bootstrap
# ---------------------------------------------------------------------------

def check_bootstrap() -> None:
    section = "D.bootstrap"
    try:
        from dj_route.bootstrap import RegistryBootstrapConfig, resolve_registry_paths
        ok(section, "RegistryBootstrapConfig import")

        cfg = RegistryBootstrapConfig()
        db = cfg.db_relative
        ok(section, "db_relative value", str(db))

        if Path(db).is_absolute():
            ok(section, "db_relative is_absolute", "True")
        else:
            warn(section, "db_relative is_absolute", f"False — relative path: {db}")

        if Path(db).exists():
            ok(section, "db_relative exists", str(db))
        else:
            fail(section, "db_relative exists", f"NOT FOUND: {db}")

        try:
            import paths as P
            paths_obj = resolve_registry_paths(P.PROJECT_ROOT)
            ok(section, "resolve_registry_paths(PROJECT_ROOT)", f"db={paths_obj.db_path}")
        except Exception as e:
            fail(section, "resolve_registry_paths(PROJECT_ROOT)", str(e))

    except Exception as e:
        fail(section, "bootstrap general", traceback.format_exc(limit=3))


# ---------------------------------------------------------------------------
# E. Проверки structure
# ---------------------------------------------------------------------------

def check_structure() -> None:
    section = "E.structure"
    try:
        import numpy as np
        from dj_route.structure import StructureService

        svc = StructureService(out_dir=str(PROJECT_ROOT / "outputs" / "cache"))
        ok(section, "StructureService init", f"cfg keys={list(svc.cfg.keys())[:4]}…")
        ok(section, "cache dirs created",
           f"struct={svc.cache_paths.struct_dir.exists()}, vocal={svc.cache_paths.vocal_dir.exists()}")

        v = StructureService._safe_cosine(np.array([1.0, 0, 0]), np.array([1.0, 0, 0]))
        ok(section, "_safe_cosine([1,0,0],[1,0,0])", str(v))

        v0 = StructureService._safe_cosine(np.zeros(3), np.array([1.0, 0, 0]))
        ok(section, "_safe_cosine(zeros,…)", str(v0))

        arr = StructureService._norm01([0.0, 5.0, 10.0])
        ok(section, "_norm01([0,5,10])", str(arr.tolist()))

        row = {"stretch_ratio": 1.0, "energy_jump": 0.0, "key_distance": 0,
               "score2": 0.5, "vocal_overlap_risk": 0.1}
        policy, fade = StructureService.choose_transition_policy_v2(row)
        ok(section, "choose_transition_policy_v2 (normal)", f"{policy}, fade={fade}")

        row_hot = {"stretch_ratio": 1.0, "energy_jump": 0.15, "key_distance": 0,
                   "score2": 0.5, "vocal_overlap_risk": 0.85}
        policy2, fade2 = StructureService.choose_transition_policy_v2(row_hot)
        ok(section, "choose_transition_policy_v2 (high vocal)", f"{policy2}, fade={fade2}")

    except Exception as e:
        fail(section, "structure general", traceback.format_exc(limit=3))


# ---------------------------------------------------------------------------
# F. Окружение
# ---------------------------------------------------------------------------

def check_env() -> None:
    section = "F.env"
    ok(section, "python", sys.version.split()[0])
    for pkg in ["numpy", "pandas", "librosa", "scipy", "soundfile"]:
        try:
            m = importlib.import_module(pkg)
            ok(section, pkg, getattr(m, "__version__", "?"))
        except ImportError as e:
            fail(section, pkg, str(e))


# ---------------------------------------------------------------------------
# Запуск и сохранение
# ---------------------------------------------------------------------------

def run_all() -> None:
    check_paths()
    check_writable_dirs()
    check_imports()
    check_bootstrap()
    check_structure()
    check_env()


def overall_status() -> tuple[str, list[str]]:
    blockers = [f"{r.section}/{r.name}: {r.detail}" for r in Results if r.status == "FAIL"]
    if blockers:
        return "BLOCKED", blockers
    warnings = [r for r in Results if r.status == "WARN"]
    if warnings:
        return "PARTIAL", []
    return "READY", []


def save_csv() -> Path:
    path = TABLES_DIR / "preflight_core_status.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "name", "status", "detail"])
        for r in Results:
            w.writerow([r.section, r.name, r.status, r.detail])
    return path


def save_report(status: str, blockers: list[str]) -> Path:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines: list[str] = []
    lines.append(f"# preflight_core — отчёт\n")
    lines.append(f"**Дата:** {ts}  ")
    lines.append(f"**Статус:** `{status}`\n")

    if blockers:
        lines.append("## Блокеры\n")
        for b in blockers:
            lines.append(f"- {b}")
        lines.append("")

    # Группируем по секциям
    sections: dict[str, list[Check]] = {}
    for r in Results:
        sections.setdefault(r.section, []).append(r)

    LABELS = {
        "A.paths":     "A. Пути из paths.py",
        "B.dirs":      "B. Папки и запись",
        "C.imports":   "C. Импорт модулей",
        "D.bootstrap": "D. Bootstrap",
        "E.structure": "E. StructureService",
        "F.env":       "F. Окружение",
    }

    for sec_key, checks in sections.items():
        lines.append(f"\n## {LABELS.get(sec_key, sec_key)}\n")
        lines.append("| Проверка | Статус | Детали |")
        lines.append("|----------|--------|--------|")
        for c in checks:
            icon = {"OK": "✓", "WARN": "⚠", "FAIL": "✗"}.get(c.status, c.status)
            lines.append(f"| {c.name} | {icon} {c.status} | {c.detail} |")

    lines.append(f"\n---\n*Сгенерировано: {ts}*\n")

    path = REPORTS_DIR / "preflight_core_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def print_summary(status: str, blockers: list[str]) -> None:
    total = len(Results)
    n_ok   = sum(1 for r in Results if r.status == "OK")
    n_warn = sum(1 for r in Results if r.status == "WARN")
    n_fail = sum(1 for r in Results if r.status == "FAIL")
    print(f"\n{'='*55}")
    print(f"  PREFLIGHT STATUS: {status}")
    print(f"  OK={n_ok}  WARN={n_warn}  FAIL={n_fail}  TOTAL={total}")
    if blockers:
        print("  BLOCKERS:")
        for b in blockers:
            print(f"    - {b}")
    print(f"{'='*55}\n")


if __name__ == "__main__":
    print(f"[preflight_core] running from {PROJECT_ROOT}\n")
    run_all()
    status, blockers = overall_status()
    csv_path    = save_csv()
    report_path = save_report(status, blockers)
    print_summary(status, blockers)
    print(f"  CSV:    {csv_path}")
    print(f"  Report: {report_path}\n")
