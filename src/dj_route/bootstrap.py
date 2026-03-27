from __future__ import annotations

import pickle
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from .context import NotebookRouteContext


def _load_paths_module():
    """Загружает paths.py из корня проекта (parents[2] от src/dj_route/)."""
    try:
        import importlib.util as _ilu
        _root = Path(__file__).resolve().parents[2]
        spec = _ilu.spec_from_file_location("paths", _root / "paths.py")
        if spec is None or spec.loader is None:
            return None
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod
    except Exception:
        return None


_PATHS = _load_paths_module()
_DEFAULT_DB_PATH: Path = getattr(_PATHS, "LIBRARY_DB", Path("data") / "library.db")

_DEFAULT_SELFMADE_INDEX: Path | None = None
if _PATHS is not None:
    _reg = getattr(_PATHS, "REGISTRY_DIR", None)
    if _reg is not None:
        _si = Path(_reg) / "self_made_inspect_v1" / "index_selfmade.csv"
        if _si.exists():
            _DEFAULT_SELFMADE_INDEX = _si



DEFAULT_SELFMADE_GENRES = ["energy", "rap", "dance", "electronic", "chill", "sad", "funny"]


@dataclass
class RegistryBootstrapConfig:
    cache_dir_relative: Path = Path("data") / "registry" / "notebook_clean_v1_cache"
    out_dir_relative: Path = Path("data") / "registry" / "notebook_clean_v1_outputs"
    db_relative: Path = _DEFAULT_DB_PATH
    prefer_self_made: bool = True
    selfmade_genres: list[str] = field(default_factory=lambda: list(DEFAULT_SELFMADE_GENRES))
    datasets: list[str] | None = None
    limit_tracks: int | None = 300
    reuse_cache: bool = True
    save_pool_csv: bool = True
    save_meta_csv: bool = True
    self_made_only: bool = False
    self_made_index_path: Path | None = field(default_factory=lambda: _DEFAULT_SELFMADE_INDEX)


@dataclass
class RegistryPaths:
    project_dir: Path
    scripts_dir: Path
    cache_dir: Path
    out_dir: Path
    db_path: Path
    pool_csv: Path
    feat_csv: Path
    an_pkl: Path
    meta_csv: Path

    def ensure(self) -> None:
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.out_dir.mkdir(parents=True, exist_ok=True)


@dataclass
class NotebookRegistryBundle:
    paths: RegistryPaths
    pool_df: pd.DataFrame
    feat_df: pd.DataFrame
    ok_df: pd.DataFrame
    meta_df: pd.DataFrame
    analyses: Any
    analysis_cfg: Any
    render_cfg: Any

    @property
    def project_dir(self) -> Path:
        return self.paths.project_dir

    @property
    def out_dir(self) -> Path:
        return self.paths.out_dir

    @property
    def cache_dir(self) -> Path:
        return self.paths.cache_dir

    def to_notebook_namespace(self) -> dict[str, Any]:
        return {
            "PROJECT_DIR": self.paths.project_dir,
            "SCRIPTS_DIR": self.paths.scripts_dir,
            "CACHE_DIR": self.paths.cache_dir,
            "POOL_CSV": self.paths.pool_csv,
            "FEAT_CSV": self.paths.feat_csv,
            "AN_PKL": self.paths.an_pkl,
            "META_CSV": self.paths.meta_csv,
            "OUT_DIR": self.paths.out_dir,
            "POOL": self.pool_df,
            "FEAT": self.feat_df,
            "OK": self.ok_df,
            "META": self.meta_df,
            "AN": self.analyses,
            "AN_CFG": self.analysis_cfg,
            "RENDER_CFG": self.render_cfg,
        }

    def make_context(self, *, dj: Any, djc: Any, title_norm_fn=None) -> NotebookRouteContext:
        return NotebookRouteContext(
            dj=dj,
            djc=djc,
            ok_df=self.ok_df,
            meta_df=self.meta_df,
            analyses=self.analyses,
            analysis_cfg=self.analysis_cfg,
            out_dir=self.paths.out_dir,
            title_norm_fn=title_norm_fn,
            pool_df=self.pool_df,
            feat_df=self.feat_df,
        )


def add_project_paths(project_dir: str | Path, *, add_src: bool = True, add_scripts: bool = True) -> RegistryPaths:
    project_dir = Path(project_dir).resolve()
    scripts_dir = project_dir / "scripts"
    src_dir = project_dir / "src"

    if add_scripts and str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    if add_src and str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))
    if str(Path.cwd()) not in sys.path:
        sys.path.insert(0, str(Path.cwd()))

    cfg = RegistryBootstrapConfig()
    paths = RegistryPaths(
        project_dir=project_dir,
        scripts_dir=scripts_dir,
        cache_dir=project_dir / cfg.cache_dir_relative,
        out_dir=project_dir / cfg.out_dir_relative,
        db_path=cfg.db_relative if Path(cfg.db_relative).is_absolute() else project_dir / cfg.db_relative,
        pool_csv=project_dir / cfg.cache_dir_relative / "pool.csv",
        feat_csv=project_dir / cfg.cache_dir_relative / "features.csv",
        an_pkl=project_dir / cfg.cache_dir_relative / "analyses.pkl",
        meta_csv=project_dir / cfg.cache_dir_relative / "meta.csv",
    )
    return paths


def make_default_analysis_cfg(dj: Any) -> Any:
    return dj.AnalysisConfig(
        sr_analysis=22050,
        max_sec_analysis=120.0,
        fade_sec=8.0,
        candidate_window_sec=48.0,
        local_context_sec=6.0,
    )


def make_default_render_cfg(dj: Any) -> Any:
    return dj.RenderConfig(
        sr=44100,
        pre_roll_sec=24.0,
        post_roll_sec=24.0,
        fade_sec=4.0,
    )


def resolve_registry_paths(
    project_dir: str | Path,
    *,
    bootstrap_cfg: RegistryBootstrapConfig | None = None,
) -> RegistryPaths:
    cfg = RegistryBootstrapConfig() if bootstrap_cfg is None else bootstrap_cfg
    project_dir = Path(project_dir).resolve()
    paths = RegistryPaths(
        project_dir=project_dir,
        scripts_dir=project_dir / "scripts",
        cache_dir=project_dir / cfg.cache_dir_relative,
        out_dir=project_dir / cfg.out_dir_relative,
        db_path=cfg.db_relative if Path(cfg.db_relative).is_absolute() else project_dir / cfg.db_relative,
        pool_csv=project_dir / cfg.cache_dir_relative / "pool.csv",
        feat_csv=project_dir / cfg.cache_dir_relative / "features.csv",
        an_pkl=project_dir / cfg.cache_dir_relative / "analyses.pkl",
        meta_csv=project_dir / cfg.cache_dir_relative / "meta.csv",
    )
    paths.ensure()
    return paths


def load_registry_bundle(
    *,
    dj: Any,
    dje: Any,
    project_dir: str | Path,
    analysis_cfg: Any | None = None,
    render_cfg: Any | None = None,
    bootstrap_cfg: RegistryBootstrapConfig | None = None,
) -> NotebookRegistryBundle:
    cfg = RegistryBootstrapConfig() if bootstrap_cfg is None else bootstrap_cfg
    paths = resolve_registry_paths(project_dir, bootstrap_cfg=cfg)

    if analysis_cfg is None:
        analysis_cfg = make_default_analysis_cfg(dj)
    if render_cfg is None:
        render_cfg = make_default_render_cfg(dj)

    pool_df = dj.load_pool(
        project_dir=paths.project_dir,
        db_path=paths.db_path,
        prefer_self_made=cfg.prefer_self_made,
        selfmade_genres=list(cfg.selfmade_genres),
        datasets=cfg.datasets,
        limit=cfg.limit_tracks,
        self_made_only=cfg.self_made_only,
        self_made_index=cfg.self_made_index_path,
    )

    if cfg.save_pool_csv:
        pool_df.to_csv(paths.pool_csv, index=False, encoding="utf-8")

    if cfg.reuse_cache and paths.an_pkl.exists() and paths.feat_csv.exists():
        with open(paths.an_pkl, "rb") as f:
            analyses = pickle.load(f)
        feat_df = pd.read_csv(paths.feat_csv)
    else:
        analyses = dj.analyze_pool(pool_df, cfg=analysis_cfg)
        feat_df = dj.build_feature_table(pool_df, analyses)
        with open(paths.an_pkl, "wb") as f:
            pickle.dump(analyses, f)
        feat_df.to_csv(paths.feat_csv, index=False, encoding="utf-8")

    ok_df = feat_df[feat_df["error"].isna()].copy().reset_index(drop=True)
    meta_df = dje.prepare_meta(ok_df)

    if cfg.save_meta_csv:
        meta_df.to_csv(paths.meta_csv, index=False, encoding="utf-8")

    return NotebookRegistryBundle(
        paths=paths,
        pool_df=pool_df,
        feat_df=feat_df,
        ok_df=ok_df,
        meta_df=meta_df,
        analyses=analyses,
        analysis_cfg=analysis_cfg,
        render_cfg=render_cfg,
    )
