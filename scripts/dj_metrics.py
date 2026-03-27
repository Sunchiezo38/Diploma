from __future__ import annotations

from typing import Dict
import numpy as np
import pandas as pd


def summarize_route_df(route_df: pd.DataFrame, name: str = "route") -> pd.DataFrame:
    """Aggregate route-level metrics from a transition table."""
    if route_df is None or len(route_df) == 0:
        return pd.DataFrame([{
            "name": name,
            "steps": 0,
            "mean_score2": np.nan,
            "mean_base_sim": np.nan,
            "mean_energy_jump": np.nan,
            "mean_key_distance": np.nan,
            "mean_stretch_dev": np.nan,
            "mean_timbre_sim": np.nan,
            "mean_chroma_sim": np.nan,
            "mean_boundary_bonus": np.nan,
            "chill_count_as_target": 0,
            "dance_count_as_target": 0,
            "elec_count_as_target": 0,
            "energy_count_as_target": 0,
        }])

    out = {
        "name": name,
        "steps": int(len(route_df)),
        "mean_score2": float(route_df["score2"].mean()) if "score2" in route_df.columns else np.nan,
        "mean_base_sim": float(route_df["base_sim"].mean()) if "base_sim" in route_df.columns else np.nan,
        "mean_energy_jump": float(route_df["energy_jump"].mean()) if "energy_jump" in route_df.columns else np.nan,
        "mean_key_distance": float(route_df["key_distance"].mean()) if "key_distance" in route_df.columns else np.nan,
        "mean_stretch_dev": float(np.mean(np.abs(np.log2(route_df["stretch_ratio"].astype(float))))) if "stretch_ratio" in route_df.columns else np.nan,
        "mean_timbre_sim": float(route_df["timbre_sim"].mean()) if "timbre_sim" in route_df.columns else np.nan,
        "mean_chroma_sim": float(route_df["chroma_sim"].mean()) if "chroma_sim" in route_df.columns else np.nan,
        "mean_boundary_bonus": float(route_df["boundary_bonus"].mean()) if "boundary_bonus" in route_df.columns else np.nan,
        "chill_count_as_target": int((route_df["B_genre"] == "chill").sum()) if "B_genre" in route_df.columns else 0,
        "dance_count_as_target": int((route_df["B_genre"] == "dance").sum()) if "B_genre" in route_df.columns else 0,
        "elec_count_as_target": int((route_df["B_genre"] == "elecronik").sum()) if "B_genre" in route_df.columns else 0,
        "energy_count_as_target": int((route_df["B_genre"] == "energy").sum()) if "B_genre" in route_df.columns else 0,
    }
    return pd.DataFrame([out])


def compare_routes(routes: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Compare multiple routes by the same metric schema."""
    frames = [summarize_route_df(df, name=name) for name, df in routes.items()]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def summarize_fade_log(fade_log_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate adaptive-fade rendering log."""
    if fade_log_df is None or len(fade_log_df) == 0:
        return pd.DataFrame([{
            "n_steps": 0,
            "mean_fade_sec": np.nan,
            "min_fade_sec": np.nan,
            "max_fade_sec": np.nan,
            "mean_energy_jump": np.nan,
            "mean_key_distance": np.nan,
            "mean_stretch_ratio": np.nan,
        }])

    return pd.DataFrame([{
        "n_steps": int(len(fade_log_df)),
        "mean_fade_sec": float(fade_log_df["fade_sec"].mean()),
        "min_fade_sec": float(fade_log_df["fade_sec"].min()),
        "max_fade_sec": float(fade_log_df["fade_sec"].max()),
        "mean_energy_jump": float(fade_log_df["energy_jump"].mean()) if "energy_jump" in fade_log_df.columns else np.nan,
        "mean_key_distance": float(fade_log_df["key_distance"].mean()) if "key_distance" in fade_log_df.columns else np.nan,
        "mean_stretch_ratio": float(fade_log_df["stretch_ratio"].mean()) if "stretch_ratio" in fade_log_df.columns else np.nan,
    }])


def count_full_routes(batch_results_df: pd.DataFrame, target_steps: int = 7) -> int:
    if batch_results_df is None or len(batch_results_df) == 0 or "steps" not in batch_results_df.columns:
        return 0
    return int((batch_results_df["steps"] >= target_steps).sum())


def top_batch_routes(batch_results_df: pd.DataFrame, topn: int = 3) -> pd.DataFrame:
    if batch_results_df is None or len(batch_results_df) == 0:
        return pd.DataFrame()
    cols = [c for c in ["steps", "mean_score2", "mean_base_sim"] if c in batch_results_df.columns]
    ascending = [False] * len(cols)
    return batch_results_df.sort_values(cols, ascending=ascending).head(topn).reset_index(drop=True)
