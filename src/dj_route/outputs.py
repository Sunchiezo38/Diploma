from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class SavedRouteArtifacts:
    experiment_dir: Path
    route_csv: Path | None
    log_csv: Path | None
    rates_csv: Path | None
    wav_path: Path | None
    manifest_json: Path

    def to_dict(self) -> dict[str, str | None]:
        return {
            "experiment_dir": str(self.experiment_dir),
            "route_csv": None if self.route_csv is None else str(self.route_csv),
            "log_csv": None if self.log_csv is None else str(self.log_csv),
            "rates_csv": None if self.rates_csv is None else str(self.rates_csv),
            "wav_path": None if self.wav_path is None else str(self.wav_path),
            "manifest_json": str(self.manifest_json),
        }


def slugify_name(value: str) -> str:
    text = str(value).strip().lower()
    safe = []
    for ch in text:
        if ch.isalnum():
            safe.append(ch)
        elif ch in {" ", "-", "_"}:
            safe.append("_")
    out = "".join(safe)
    while "__" in out:
        out = out.replace("__", "_")
    return out.strip("_") or "route_experiment"


def ensure_experiment_dir(out_dir: str | Path, experiment_name: str) -> Path:
    out_dir = Path(out_dir)
    exp_dir = out_dir / slugify_name(experiment_name)
    exp_dir.mkdir(parents=True, exist_ok=True)
    return exp_dir


def _save_df(df: pd.DataFrame | None, path: Path | None) -> Path | None:
    if df is None or path is None:
        return None
    df.to_csv(path, index=False, encoding="utf-8")
    return path


def save_route_artifacts(
    *,
    out_dir: str | Path,
    experiment_name: str,
    route_df: pd.DataFrame | None,
    log_df: pd.DataFrame | None,
    rates_df: pd.DataFrame | None,
    out_wav: str | Path | None = None,
    route_mode: str | None = None,
    anchor: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> SavedRouteArtifacts:
    exp_dir = ensure_experiment_dir(out_dir, experiment_name)

    stem = slugify_name(experiment_name)
    route_csv = _save_df(route_df, exp_dir / f"route_{stem}.csv" if route_df is not None else None)
    log_csv = _save_df(log_df, exp_dir / f"continuous_render_log_{stem}.csv" if log_df is not None else None)
    rates_csv = _save_df(rates_df, exp_dir / f"continuous_track_rates_{stem}.csv" if rates_df is not None else None)

    wav_path: Path | None = None
    if out_wav is not None:
        out_wav = Path(out_wav)
        wav_path = out_wav if out_wav.parent == exp_dir else exp_dir / out_wav.name
        if out_wav.exists() and out_wav.resolve() != wav_path.resolve():
            shutil.copy2(out_wav, wav_path)

    manifest = {
        "experiment_name": experiment_name,
        "route_mode": route_mode,
        "anchor": anchor,
        "n_route_rows": None if route_df is None else int(len(route_df)),
        "n_log_rows": None if log_df is None else int(len(log_df)),
        "n_rates_rows": None if rates_df is None else int(len(rates_df)),
        "files": {
            "route_csv": None if route_csv is None else route_csv.name,
            "log_csv": None if log_csv is None else log_csv.name,
            "rates_csv": None if rates_csv is None else rates_csv.name,
            "wav_path": None if wav_path is None else wav_path.name,
        },
        "extra": extra or {},
    }
    manifest_json = exp_dir / f"manifest_{stem}.json"
    manifest_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return SavedRouteArtifacts(
        experiment_dir=exp_dir,
        route_csv=route_csv,
        log_csv=log_csv,
        rates_csv=rates_csv,
        wav_path=wav_path,
        manifest_json=manifest_json,
    )



def save_named_frames(
    *,
    experiment_dir: str | Path,
    frames: dict[str, pd.DataFrame | None],
) -> dict[str, Path]:
    experiment_dir = Path(experiment_dir)
    experiment_dir.mkdir(parents=True, exist_ok=True)
    saved: dict[str, Path] = {}
    for name, df in frames.items():
        if df is None:
            continue
        path = experiment_dir / f"{slugify_name(name)}.csv"
        df.to_csv(path, index=False, encoding='utf-8')
        saved[name] = path
    return saved
