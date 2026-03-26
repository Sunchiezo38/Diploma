from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


REQUIRED_MANIFEST_TOP_LEVEL: dict[str, type] = {
    'experiment_name': str,
    'route_mode': str,
    'anchor': dict,
    'files': dict,
}

REQUIRED_MANIFEST_FILE_KEYS: list[str] = [
    'route_csv',
    'log_csv',
    'rates_csv',
]

REQUIRED_REGISTRY_COLUMNS: list[str] = [
    'experiment_name',
    'anchor_title',
    'experiment_dir',
    'manifest_json',
]

RECOMMENDED_REGISTRY_COLUMNS: list[str] = [
    'extra_pipeline',
    'extra_preset',
    'route_mode',
    'leaderboard_score',
    'eval_route_len',
    'eval_unique_tracks',
    'eval_mean_route_score',
    'eval_mean_key_distance',
    'eval_mean_energy_jump',
    'eval_mean_vocal_overlap_risk',
]

REQUIRED_BATCH_SUMMARY_COLUMNS: list[str] = [
    'experiment_name',
    'anchor_title',
]


@dataclass
class SchemaArtifacts:
    output_dir: Path
    summary_df: pd.DataFrame
    summary_csv: Path
    summary_json: Path

    def to_dict(self) -> dict[str, Any]:
        return {
            'output_dir': str(self.output_dir),
            'summary_csv': str(self.summary_csv),
            'summary_json': str(self.summary_json),
            'n_rows': int(len(self.summary_df)),
        }


def _row(scope: str, target: str, check: str, ok: bool, detail: Any = None) -> dict[str, Any]:
    return {
        'scope': scope,
        'target': target,
        'check': check,
        'ok': bool(ok),
        'detail': detail,
    }


def validate_manifest_schema(manifest: dict[str, Any], *, experiment_dir: str | Path | None = None) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for key, expected_type in REQUIRED_MANIFEST_TOP_LEVEL.items():
        value = manifest.get(key)
        rows.append(_row('manifest', key, 'present', key in manifest, None if key in manifest else 'missing'))
        if key in manifest:
            rows.append(_row('manifest', key, 'type', isinstance(value, expected_type), type(value).__name__))
    files = manifest.get('files') if isinstance(manifest.get('files'), dict) else {}
    for key in REQUIRED_MANIFEST_FILE_KEYS:
        present = key in files and files.get(key) not in (None, '')
        rows.append(_row('manifest.files', key, 'present', present, files.get(key)))
        if experiment_dir is not None and present:
            path = Path(experiment_dir) / str(files[key])
            rows.append(_row('manifest.files', str(path), 'exists', path.exists(), key))
    anchor = manifest.get('anchor') if isinstance(manifest.get('anchor'), dict) else {}
    for key in ['path', 'title', 'genre']:
        rows.append(_row('manifest.anchor', key, 'present', key in anchor, anchor.get(key)))
    return pd.DataFrame(rows)


def validate_registry_schema(registry_df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if registry_df is None:
        return pd.DataFrame([_row('registry', 'registry_df', 'is_not_none', False, 'None')])
    rows.append(_row('registry', 'rows', 'non_empty', len(registry_df) > 0, int(len(registry_df))))
    for col in REQUIRED_REGISTRY_COLUMNS:
        rows.append(_row('registry.columns', col, 'present', col in registry_df.columns, None))
    for col in RECOMMENDED_REGISTRY_COLUMNS:
        rows.append(_row('registry.columns', col, 'recommended', col in registry_df.columns, None))
    for col in ['leaderboard_score', 'eval_route_len', 'eval_mean_route_score']:
        if col in registry_df.columns:
            numeric = pd.to_numeric(registry_df[col], errors='coerce')
            rows.append(_row('registry.values', col, 'has_numeric', numeric.notna().any(), int(numeric.notna().sum())))
    return pd.DataFrame(rows)


def validate_batch_summary_schema(batch_summary_df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if batch_summary_df is None:
        return pd.DataFrame([_row('batch_summary', 'batch_summary_df', 'is_not_none', False, 'None')])
    rows.append(_row('batch_summary', 'rows', 'non_empty', len(batch_summary_df) > 0, int(len(batch_summary_df))))
    for col in REQUIRED_BATCH_SUMMARY_COLUMNS:
        rows.append(_row('batch_summary.columns', col, 'present', col in batch_summary_df.columns, None))
    recommended = [c for c in ['extra_pipeline', 'extra_preset', 'leaderboard_score']]
    for col in recommended:
        rows.append(_row('batch_summary.columns', col, 'recommended', col in batch_summary_df.columns, None))
    return pd.DataFrame(rows)


def _load_manifest_from_experiment_dir(experiment_dir: str | Path) -> tuple[Path | None, dict[str, Any] | None, str | None]:
    experiment_dir = Path(experiment_dir)
    manifest_path = next(iter(sorted(experiment_dir.glob('manifest_*.json'))), None)
    if manifest_path is None:
        return None, None, 'manifest not found'
    try:
        return manifest_path, json.loads(manifest_path.read_text(encoding='utf-8')), None
    except Exception as exc:
        return manifest_path, None, str(exc)


def export_schema_checks(
    *,
    output_dir: str | Path,
    experiment_dir: str | Path | None = None,
    manifest: dict[str, Any] | None = None,
    registry_df: pd.DataFrame | None = None,
    batch_summary_df: pd.DataFrame | None = None,
    stem: str = 'schema_checks',
) -> SchemaArtifacts:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames: list[pd.DataFrame] = []
    if experiment_dir is not None and manifest is None:
        manifest_path, loaded_manifest, error = _load_manifest_from_experiment_dir(experiment_dir)
        frames.append(pd.DataFrame([_row('experiment_dir', str(experiment_dir), 'manifest_found', manifest_path is not None, None if manifest_path is None else manifest_path.name)]))
        if error is not None:
            frames.append(pd.DataFrame([_row('experiment_dir', str(experiment_dir), 'manifest_parse', False, error)]))
        elif loaded_manifest is not None:
            frames.append(validate_manifest_schema(loaded_manifest, experiment_dir=experiment_dir))
    elif manifest is not None:
        frames.append(validate_manifest_schema(manifest, experiment_dir=experiment_dir))

    if registry_df is not None:
        frames.append(validate_registry_schema(registry_df))
    if batch_summary_df is not None:
        frames.append(validate_batch_summary_schema(batch_summary_df))

    summary_df = pd.concat([f for f in frames if f is not None and len(f) > 0], ignore_index=True) if frames else pd.DataFrame(columns=['scope', 'target', 'check', 'ok', 'detail'])
    summary_csv = output_dir / f'{stem}.csv'
    summary_json = output_dir / f'{stem}.json'
    summary_df.to_csv(summary_csv, index=False, encoding='utf-8')
    summary_json.write_text(summary_df.to_json(orient='records', force_ascii=False, indent=2), encoding='utf-8')
    return SchemaArtifacts(output_dir=output_dir, summary_df=summary_df, summary_csv=summary_csv, summary_json=summary_json)
