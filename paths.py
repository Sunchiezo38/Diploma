"""
Централизованные пути проекта.

Правило:
  - SOURCE_ROOT  — исходный (архивный) проект E:\Диплом   — только для чтения
  - PROJECT_ROOT — рабочий контур           E:\Диплом_Claude — сюда пишем всё новое
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Корни
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent          # E:\Диплом_Claude
SOURCE_ROOT  = Path(r"E:\Диплом")                       # архив — только чтение!

# ---------------------------------------------------------------------------
# Внешние пути (из SOURCE_ROOT — не копируем, обращаемся напрямую)
# ---------------------------------------------------------------------------

DATA_DIR      = SOURCE_ROOT / "data"                    # E:\Диплом\data
LIBRARY_DB    = DATA_DIR / "library.db"                 # E:\Диплом\data\library.db
SELF_MADE_DIR = DATA_DIR / "self_made"                  # E:\Диплом\data\self_made
REGISTRY_DIR  = DATA_DIR / "registry"                   # E:\Диплом\data\registry
SOURCE_NB_DIR = SOURCE_ROOT / "notebooks"               # E:\Диплом\notebooks

# ---------------------------------------------------------------------------
# Внутренние пути рабочего контура (PROJECT_ROOT)
# ---------------------------------------------------------------------------

SRC_DIR       = PROJECT_ROOT / "src"
SCRIPTS_DIR   = PROJECT_ROOT / "scripts"
CONFIGS_DIR   = PROJECT_ROOT / "configs"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
OUTPUTS_DIR   = PROJECT_ROOT / "outputs"
CACHE_DIR     = OUTPUTS_DIR  / "cache"
RENDERS_DIR   = OUTPUTS_DIR  / "renders"
TABLES_DIR    = OUTPUTS_DIR  / "tables"
REPORTS_DIR   = PROJECT_ROOT / "reports"
DOCS_DIR      = PROJECT_ROOT / "docs"

# ---------------------------------------------------------------------------
# Быстрая проверка при импорте (опциональная)
# ---------------------------------------------------------------------------

def check_external_paths() -> None:
    """Проверяет доступность внешних путей и выводит статус."""
    targets = {
        "SOURCE_ROOT" : SOURCE_ROOT,
        "DATA_DIR"    : DATA_DIR,
        "LIBRARY_DB"  : LIBRARY_DB,
        "SELF_MADE_DIR": SELF_MADE_DIR,
        "REGISTRY_DIR": REGISTRY_DIR,
        "SOURCE_NB_DIR": SOURCE_NB_DIR,
    }
    for name, path in targets.items():
        status = "OK" if path.exists() else "MISSING"
        print(f"  [{status}] {name}: {path}")


if __name__ == "__main__":
    print("=== External paths ===")
    check_external_paths()
    print("\n=== Internal paths ===")
    for name, path in {
        "SRC_DIR"      : SRC_DIR,
        "SCRIPTS_DIR"  : SCRIPTS_DIR,
        "CONFIGS_DIR"  : CONFIGS_DIR,
        "NOTEBOOKS_DIR": NOTEBOOKS_DIR,
        "OUTPUTS_DIR"  : OUTPUTS_DIR,
        "CACHE_DIR"    : CACHE_DIR,
        "RENDERS_DIR"  : RENDERS_DIR,
        "TABLES_DIR"   : TABLES_DIR,
        "REPORTS_DIR"  : REPORTS_DIR,
        "DOCS_DIR"     : DOCS_DIR,
    }.items():
        status = "OK" if path.exists() else "MISSING"
        print(f"  [{status}] {name}: {path}")
