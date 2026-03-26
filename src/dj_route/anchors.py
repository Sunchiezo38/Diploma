from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pandas as pd


from .context import TitleNormFn


@dataclass
class AnchorSelection:
    path: str
    title: str
    genre: str
    row: dict[str, Any]

    @property
    def tempo(self) -> float:
        return float(self.row["tempo"])

    @property
    def energy(self) -> float:
        return float(self.row["energy"])

    def to_notebook_namespace(self) -> dict[str, Any]:
        return {
            "ANCHOR_PATH": self.path,
            "ANCHOR_TITLE": self.title,
            "ANCHOR_GENRE": self.genre,
            "ANCHOR_ROW": self.row,
        }


def _default_title_norm(value: str) -> str:
    return Path(str(value)).stem.lower().strip()


def _resolve_title_norm_fn(title_norm_fn: TitleNormFn | None) -> TitleNormFn:
    return _default_title_norm if title_norm_fn is None else title_norm_fn


def make_anchor_label(row: pd.Series) -> str:
    return (
        f"[{row['genre']}] {row['title']} | "
        f"tempo={float(row['tempo']):.1f} | energy={float(row['energy']):.3f}"
    )


def build_anchor_work(ok_df: pd.DataFrame, *, title_norm_fn: TitleNormFn | None = None) -> pd.DataFrame:
    norm = _resolve_title_norm_fn(title_norm_fn)
    work = ok_df.copy()
    work["title_norm"] = work["title"].apply(norm)
    work["label"] = work.apply(make_anchor_label, axis=1)
    return work


def filter_anchor_work(
    anchor_work: pd.DataFrame,
    *,
    genre: str = "all",
    search: str = "",
    n_show: int | None = None,
) -> pd.DataFrame:
    tmp = anchor_work.copy()
    if genre != "all":
        tmp = tmp[tmp["genre"] == genre].copy()

    s = str(search).strip().lower()
    if s:
        mask = (
            tmp["title"].astype(str).str.lower().str.contains(s, na=False)
            | tmp["path"].astype(str).str.lower().str.contains(s, na=False)
        )
        tmp = tmp[mask].copy()

    tmp = tmp.sort_values(["genre", "title"]).reset_index(drop=True)
    if n_show is not None:
        tmp = tmp.head(int(n_show)).reset_index(drop=True)
    return tmp


def make_anchor_options(
    ok_df: pd.DataFrame,
    *,
    title_norm_fn: TitleNormFn | None = None,
    genre: str = "all",
    search: str = "",
    n_show: int = 80,
) -> tuple[pd.DataFrame, list[tuple[str, str]]]:
    anchor_work = build_anchor_work(ok_df, title_norm_fn=title_norm_fn)
    tmp = filter_anchor_work(anchor_work, genre=genre, search=search, n_show=n_show)
    options = [(r["label"], r["path"]) for _, r in tmp.iterrows()]
    return tmp, options


def _row_to_anchor(row: pd.Series) -> AnchorSelection:
    return AnchorSelection(
        path=str(row["path"]),
        title=str(row["title"]),
        genre=str(row["genre"]),
        row=row.to_dict(),
    )


def pick_anchor_by_path(ok_df: pd.DataFrame, path: str) -> AnchorSelection:
    tmp = ok_df[ok_df["path"].astype(str) == str(path)].copy()
    if tmp.empty:
        raise ValueError(f"Anchor path not found: {path}")
    return _row_to_anchor(tmp.iloc[0])


def pick_anchor_by_title(
    ok_df: pd.DataFrame,
    title: str,
    *,
    title_norm_fn: TitleNormFn | None = None,
    exact: bool = False,
) -> AnchorSelection:
    norm = _resolve_title_norm_fn(title_norm_fn)
    work = ok_df.copy()
    work["title_norm"] = work["title"].apply(norm)

    if exact:
        tmp = work[work["title_norm"] == norm(title)].copy()
    else:
        s = str(title).strip().lower()
        tmp = work[
            work["title"].astype(str).str.lower().str.contains(s, na=False)
            | work["title_norm"].astype(str).str.contains(norm(title), na=False)
        ].copy()

    if tmp.empty:
        raise ValueError(f"Anchor title not found: {title}")

    tmp = tmp.sort_values(["genre", "title"]).reset_index(drop=True)
    return _row_to_anchor(tmp.iloc[0])


def pick_random_anchor(
    ok_df: pd.DataFrame,
    *,
    title_norm_fn: TitleNormFn | None = None,
    genre: str = "all",
    search: str = "",
    seed: int | None = None,
) -> AnchorSelection:
    anchor_work = build_anchor_work(ok_df, title_norm_fn=title_norm_fn)
    tmp = filter_anchor_work(anchor_work, genre=genre, search=search, n_show=None)
    if tmp.empty:
        raise ValueError("No tracks available for random anchor selection.")
    row = tmp.sample(1, random_state=seed).iloc[0]
    return _row_to_anchor(row)


def resolve_anchor(
    ok_df: pd.DataFrame,
    *,
    title_norm_fn: TitleNormFn | None = None,
    anchor_path: str | None = None,
    anchor_title: str | None = None,
    genre: str = "all",
    search: str = "",
    seed: int | None = None,
) -> AnchorSelection:
    if anchor_path:
        return pick_anchor_by_path(ok_df, anchor_path)
    if anchor_title:
        return pick_anchor_by_title(ok_df, anchor_title, title_norm_fn=title_norm_fn)
    return pick_random_anchor(ok_df, title_norm_fn=title_norm_fn, genre=genre, search=search, seed=seed)
