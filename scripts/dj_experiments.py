from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from dj_metrics import summarize_route_df

FILTER_LEVELS = [
    dict(stretch=(0.92, 1.08), key=2, energy=0.22, timbre=0.82, chroma=0.76, boundary=0.34),
    dict(stretch=(0.90, 1.10), key=3, energy=0.28, timbre=0.78, chroma=0.72, boundary=0.28),
    dict(stretch=(0.88, 1.12), key=4, energy=0.34, timbre=0.72, chroma=0.66, boundary=0.20),
]


def norm_title_text(s: str) -> str:
    s = Path(str(s)).stem.lower().replace("ё", "е")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\[.*?\]", " ", s)
    s = re.sub(r"\b(remix|mix|slowed|reverb|prod|original|version|edit|radio|extended)\b", " ", s)
    s = re.sub(r"[^a-zа-я0-9]+", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def prepare_meta(ok_df: pd.DataFrame) -> pd.DataFrame:
    meta = ok_df[["path", "genre", "title", "tempo", "energy", "loudness_db"]].copy()
    meta["title_norm"] = meta["title"].apply(norm_title_text)
    return meta


def infer_route_mode(anchor_genre: str) -> str:
    if anchor_genre in {"dance", "energy"}:
        return "club"
    if anchor_genre == "rap":
        return "rap"
    return "smooth"


def pick_random_anchor(
    df: pd.DataFrame,
    genres: Iterable[str] = ("chill", "dance", "elecronik", "energy", "rap"),
    min_duration: float = 120,
    max_duration: float = 420,
    min_harmonic: float = 0.65,
    exclude_titles: Iterable[str] | None = None,
    seed: int | None = None,
) -> pd.Series:
    rng = np.random.default_rng(seed)
    tmp = df.copy()
    tmp["title_norm"] = tmp["title"].apply(norm_title_text)
    tmp = tmp[tmp["genre"].isin(tuple(genres))].copy()
    tmp = tmp[tmp["duration_sec"].between(min_duration, max_duration)].copy()
    tmp = tmp[tmp["harmonic_ratio"].fillna(0) >= min_harmonic].copy()

    if exclude_titles:
        tmp = tmp[~tmp["title_norm"].isin(set(exclude_titles))].copy()
    if len(tmp) == 0:
        raise ValueError("После фильтрации не осталось треков для anchor.")

    tmp["anchor_weight"] = (
        1.0
        + 0.8 * tmp["harmonic_ratio"].fillna(0)
        + 0.5 * (1 - (tmp["energy"].fillna(0.2) - 0.22).abs())
        + 0.2 * (tmp["tempo"].between(90, 130)).astype(float)
    ).clip(lower=0.05)

    probs = tmp["anchor_weight"].to_numpy(dtype=float)
    probs = probs / probs.sum()
    idx = rng.choice(tmp.index.to_numpy(), p=probs)
    return tmp.loc[idx]


def base_rank(dj, anchor_path: str, df_pool: pd.DataFrame, analyses: dict, cfg, meta_df: pd.DataFrame, retrieval_k: int = 220) -> pd.DataFrame:
    raw = dj.rank_next_tracks(
        anchor_path=anchor_path,
        df_pool=df_pool[["uid", "path", "dataset", "genre", "title", "duration_sec"]],
        analyses=analyses,
        cfg=cfg,
        topn=retrieval_k,
        retrieval_k=retrieval_k,
    ).copy()
    if raw.empty:
        return raw
    raw = raw.merge(meta_df.add_prefix("A_"), left_on="A_path", right_on="A_path", how="left")
    raw = raw.merge(meta_df.add_prefix("B_"), left_on="B_path", right_on="B_path", how="left")
    raw = raw[raw["A_path"] != raw["B_path"]].copy()
    raw = raw[raw["A_title_norm"] != raw["B_title_norm"]].copy()
    raw["loudness_gap"] = (raw["A_loudness_db"] - raw["B_loudness_db"]).abs()
    return raw.reset_index(drop=True)


def apply_filter_level(raw: pd.DataFrame, level: dict) -> pd.DataFrame:
    if raw.empty:
        return raw.copy()
    lo, hi = level["stretch"]
    out = raw[
        raw["stretch_ratio"].between(lo, hi)
        & (raw["key_distance"] <= level["key"])
        & (raw["energy_jump"] <= level["energy"])
        & (raw["timbre_sim"] >= level["timbre"])
        & (raw["chroma_sim"] >= level["chroma"])
        & (raw["boundary_bonus"] >= level["boundary"])
    ].copy()
    if out.empty:
        return out
    out["score2"] = (
        1.00 * out["base_sim"]
        + 0.25 * out["timbre_sim"]
        + 0.22 * out["chroma_sim"]
        + 0.12 * out["boundary_bonus"]
        - 0.16 * out["key_distance"]
        - 0.90 * out["energy_jump"]
        - 0.05 * out["loudness_gap"]
        - 1.10 * np.abs(np.log2(out["stretch_ratio"]))
    )
    return out.sort_values(["score2", "base_sim", "timbre_sim", "chroma_sim"], ascending=[False, False, False, False]).reset_index(drop=True)


def rank_next_tracks_adaptive(dj, anchor_path: str, df_pool: pd.DataFrame, analyses: dict, cfg, meta_df: pd.DataFrame, topn: int = 10, min_keep: int = 5, retrieval_k: int = 220) -> pd.DataFrame:
    raw = base_rank(dj, anchor_path, df_pool, analyses, cfg, meta_df=meta_df, retrieval_k=retrieval_k)
    if raw.empty:
        return raw
    for i, lvl in enumerate(FILTER_LEVELS, start=1):
        cand = apply_filter_level(raw, lvl)
        if len(cand) >= min_keep:
            cand = cand.copy()
            cand["filter_level"] = i
            return cand.head(topn)
    cand = apply_filter_level(raw, FILTER_LEVELS[-1]).copy()
    if not cand.empty:
        cand["filter_level"] = len(FILTER_LEVELS)
    return cand.head(topn)


def genre_route_penalty(b_genre: str, step_idx: int, mode: str) -> float:
    if mode == "club":
        if b_genre == "chill":
            if step_idx <= 3:
                return 0.45
            if step_idx <= 5:
                return 0.25
            return 0.10
        if b_genre == "rap":
            return 0.10
        return 0.0
    if mode == "rap":
        if b_genre == "dance":
            return 0.18
        return 0.0
    if mode == "smooth":
        if b_genre == "energy" and step_idx <= 2:
            return 0.18
        return 0.0
    return 0.0


def build_route_profiled(dj, start_path: str, df_pool: pd.DataFrame, analyses: dict, cfg, meta_df: pd.DataFrame, n_tracks: int = 8, route_mode: str = "smooth") -> pd.DataFrame:
    used_paths = {start_path}
    start_title = meta_df.loc[meta_df["path"] == start_path, "title"].iloc[0]
    used_titles = {norm_title_text(start_title)}
    current = start_path
    rows: list[dict] = []

    for step in range(n_tracks - 1):
        cand = rank_next_tracks_adaptive(dj, current, df_pool, analyses, cfg, meta_df=meta_df, topn=40, min_keep=6, retrieval_k=260).copy()
        if cand.empty:
            break
        cand["route_penalty"] = cand["B_genre"].apply(lambda g: genre_route_penalty(g, step, route_mode))
        cand["route_score"] = cand["score2"] - cand["route_penalty"]
        cand = cand.sort_values(["route_score", "score2", "base_sim"], ascending=[False, False, False]).reset_index(drop=True)

        chosen = None
        for _, r in cand.iterrows():
            b_path = r["B_path"]
            b_title_norm = r["B_title_norm"]
            if b_path in used_paths:
                continue
            if b_title_norm in used_titles:
                continue
            chosen = r
            break
        if chosen is None:
            break
        rows.append(chosen.to_dict())
        current = chosen["B_path"]
        used_paths.add(current)
        used_titles.add(chosen["B_title_norm"])
    return pd.DataFrame(rows)


def run_batch_profiled(dj, ok_df: pd.DataFrame, analyses: dict, cfg, batch_n: int = 10, n_tracks: int = 8, seed: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    meta_df = prepare_meta(ok_df)
    results = []
    routes = []
    used_local: set[str] = set()
    rng = np.random.default_rng(seed)

    for run_id in range(1, batch_n + 1):
        row = pick_random_anchor(ok_df, exclude_titles=used_local, seed=int(rng.integers(0, 1_000_000_000)))
        used_local.add(norm_title_text(row["title"]))
        anchor_path = row["path"]
        anchor_title = row["title"]
        anchor_genre = row["genre"]
        route_mode = infer_route_mode(anchor_genre)

        route_df = build_route_profiled(
            dj=dj,
            start_path=anchor_path,
            df_pool=ok_df,
            analyses=analyses,
            cfg=cfg,
            meta_df=meta_df,
            n_tracks=n_tracks,
            route_mode=route_mode,
        ).copy()
        route_df["run_id"] = run_id
        route_df["anchor_title"] = anchor_title
        route_df["anchor_genre"] = anchor_genre
        route_df["route_mode"] = route_mode
        routes.append(route_df)

        sm = summarize_route_df(route_df, name=f"run_{run_id}")
        sm["run_id"] = run_id
        sm["anchor_title"] = anchor_title
        sm["anchor_genre"] = anchor_genre
        sm["route_mode"] = route_mode
        results.append(sm)

    results_df = pd.concat(results, ignore_index=True) if results else pd.DataFrame()
    routes_df = pd.concat(routes, ignore_index=True) if routes else pd.DataFrame()
    return results_df, routes_df
