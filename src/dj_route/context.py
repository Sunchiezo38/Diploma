from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pandas as pd


TitleNormFn = Callable[[str], str]


@dataclass
class NotebookRouteContext:
    """Bridge object that lets notebook-era globals live inside normal Python modules.

    Pass сюда объекты из текущего ноутбука:
    - dj: route_dj_core
    - djc: dj_continuous_route
    - ok_df: FEAT/OK с валидными треками
    - meta_df: dje.prepare_meta(OK)
    - analyses: AN
    - analysis_cfg: AN_CFG
    - out_dir: папка для новых артефактов

    Дополнительно можно прокинуть pool_df / feat_df, если хочется сохранить полную
    notebook-совместимость по именам POOL / FEAT.
    """

    dj: Any
    djc: Any
    ok_df: pd.DataFrame
    meta_df: pd.DataFrame
    analyses: Any
    analysis_cfg: Any
    out_dir: Path
    title_norm_fn: TitleNormFn | None = None
    pool_df: pd.DataFrame | None = None
    feat_df: pd.DataFrame | None = None

    def norm_title(self, value: str) -> str:
        if self.title_norm_fn is not None:
            return self.title_norm_fn(value)
        return Path(str(value)).stem.lower().strip()

    @property
    def pool_for_ranker(self) -> pd.DataFrame:
        cols = ["uid", "path", "dataset", "genre", "title", "duration_sec"]
        return self.ok_df[cols].copy()

    def to_notebook_namespace(self) -> dict[str, Any]:
        ns = {
            "OK": self.ok_df,
            "META": self.meta_df,
            "AN": self.analyses,
            "AN_CFG": self.analysis_cfg,
            "OUT_DIR": self.out_dir,
        }
        if self.pool_df is not None:
            ns["POOL"] = self.pool_df
        if self.feat_df is not None:
            ns["FEAT"] = self.feat_df
        return ns
