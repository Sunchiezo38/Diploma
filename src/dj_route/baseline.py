from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .anchors import AnchorSelection
from .bootstrap import NotebookRegistryBundle


@dataclass
class BaselineRouteArtifacts:
    anchor: AnchorSelection
    candidates_df: pd.DataFrame
    route_df: pd.DataFrame
    summary_df: pd.DataFrame
    route_mode: str

    def to_notebook_namespace(self) -> dict[str, Any]:
        return {
            'CAND_SEL': self.candidates_df,
            'ROUTE_SEL': self.route_df,
            'ROUTE_SUMMARY_SEL': self.summary_df,
            'ROUTE_MODE_SEL': self.route_mode,
        }


def summarize_route_basic(route_df: pd.DataFrame | None, *, name: str, route_mode: str | None = None) -> pd.DataFrame:
    if route_df is None or len(route_df) == 0:
        return pd.DataFrame([
            {
                'name': name,
                'route_mode': route_mode,
                'route_len': 0,
                'unique_tracks': 0,
                'mean_score2': np.nan,
                'min_score2': np.nan,
                'max_score2': np.nan,
                'mean_key_distance': np.nan,
                'mean_energy_jump': np.nan,
                'mean_stretch_ratio': np.nan,
            }
        ])

    df = route_df.copy()
    track_paths: list[str] = []
    if 'A_path' in df.columns:
        track_paths.extend(df['A_path'].dropna().astype(str).tolist())
    if 'B_path' in df.columns:
        track_paths.extend(df['B_path'].dropna().astype(str).tolist())

    def _mean(col: str) -> float:
        if col not in df.columns:
            return np.nan
        return float(pd.to_numeric(df[col], errors='coerce').mean())

    def _min(col: str) -> float:
        if col not in df.columns:
            return np.nan
        return float(pd.to_numeric(df[col], errors='coerce').min())

    def _max(col: str) -> float:
        if col not in df.columns:
            return np.nan
        return float(pd.to_numeric(df[col], errors='coerce').max())

    return pd.DataFrame([
        {
            'name': name,
            'route_mode': route_mode,
            'route_len': int(len(df)),
            'unique_tracks': int(len(set(track_paths))),
            'mean_score2': _mean('score2'),
            'min_score2': _min('score2'),
            'max_score2': _max('score2'),
            'mean_key_distance': _mean('key_distance'),
            'mean_energy_jump': _mean('energy_jump'),
            'mean_stretch_ratio': _mean('stretch_ratio'),
        }
    ])


def summarize_route_with_optional_djm(route_df: pd.DataFrame | None, *, name: str, route_mode: str | None = None, djm: Any | None = None) -> pd.DataFrame:
    if djm is not None and hasattr(djm, 'summarize_route_df'):
        try:
            out = djm.summarize_route_df(route_df, name=name)
            if isinstance(out, pd.DataFrame):
                if 'name' not in out.columns:
                    out['name'] = name
                if route_mode is not None and 'route_mode' not in out.columns:
                    out['route_mode'] = route_mode
                return out
        except Exception:
            pass
    return summarize_route_basic(route_df, name=name, route_mode=route_mode)


def run_selected_anchor_baseline(
    *,
    dj: Any,
    dje: Any,
    djc: Any,
    bundle: NotebookRegistryBundle,
    anchor: AnchorSelection,
    djm: Any | None = None,
    n_tracks: int = 8,
    topn: int = 15,
    min_keep: int = 5,
    retrieval_k: int = 180,
) -> BaselineRouteArtifacts:
    candidates_df = dje.rank_next_tracks_adaptive(
        dj=dj,
        anchor_path=anchor.path,
        df_pool=bundle.ok_df,
        analyses=bundle.analyses,
        cfg=bundle.analysis_cfg,
        meta_df=bundle.meta_df,
        topn=topn,
        min_keep=min_keep,
        retrieval_k=retrieval_k,
    ).copy()

    route_mode = djc.infer_route_mode_v2(
        title=anchor.title,
        genre=anchor.genre,
        tempo=float(anchor.row['tempo']),
        energy=float(anchor.row['energy']),
    )

    route_df = dje.build_route_profiled(
        dj=dj,
        start_path=anchor.path,
        df_pool=bundle.ok_df,
        analyses=bundle.analyses,
        cfg=bundle.analysis_cfg,
        meta_df=bundle.meta_df,
        n_tracks=n_tracks,
        route_mode=route_mode,
    ).copy()

    summary_df = summarize_route_with_optional_djm(
        route_df,
        name='selected_anchor_route',
        route_mode=route_mode,
        djm=djm,
    )

    return BaselineRouteArtifacts(
        anchor=anchor,
        candidates_df=candidates_df,
        route_df=route_df,
        summary_df=summary_df,
        route_mode=str(route_mode),
    )
