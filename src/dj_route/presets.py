from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any
import json


@dataclass
class ExperimentPreset:
    name: str
    description: str
    limit_tracks: int = 300
    n_tracks: int = 8
    baseline_topn: int = 15
    baseline_min_keep: int = 5
    baseline_retrieval_k: int = 180
    structure_topn: int = 20
    structure_retrieval_k: int = 240
    intro_heard_sec: float = 12.0
    outro_heard_sec: float = 12.0
    peak_norm: float = 0.98
    struct_cfg_overrides: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


PRESET_SMOOTH = ExperimentPreset(
    name='smooth',
    description='Аккуратный старт, нормальный research-run для плавных маршрутов.',
    limit_tracks=300,
    n_tracks=8,
    baseline_topn=15,
    baseline_min_keep=5,
    baseline_retrieval_k=180,
    structure_topn=20,
    structure_retrieval_k=240,
    intro_heard_sec=12.0,
    outro_heard_sec=12.0,
    peak_norm=0.98,
    struct_cfg_overrides={},
)

PRESET_CLUB = ExperimentPreset(
    name='club',
    description='Чуть шире поиск и длиннее маршрут для клубного сценария.',
    limit_tracks=450,
    n_tracks=10,
    baseline_topn=18,
    baseline_min_keep=6,
    baseline_retrieval_k=240,
    structure_topn=24,
    structure_retrieval_k=320,
    intro_heard_sec=14.0,
    outro_heard_sec=14.0,
    peak_norm=0.98,
    struct_cfg_overrides={'max_cum_rate_club': (0.92, 1.08)},
)

PRESET_RESEARCH_DEBUG = ExperimentPreset(
    name='research_debug',
    description='Лёгкий пресет для smoke/debug: меньше треков, меньше цена ошибки.',
    limit_tracks=120,
    n_tracks=6,
    baseline_topn=10,
    baseline_min_keep=4,
    baseline_retrieval_k=96,
    structure_topn=12,
    structure_retrieval_k=128,
    intro_heard_sec=8.0,
    outro_heard_sec=8.0,
    peak_norm=0.96,
    struct_cfg_overrides={},
)

PRESETS: dict[str, ExperimentPreset] = {
    PRESET_SMOOTH.name: PRESET_SMOOTH,
    PRESET_CLUB.name: PRESET_CLUB,
    PRESET_RESEARCH_DEBUG.name: PRESET_RESEARCH_DEBUG,
}


def get_preset(name: str | None) -> ExperimentPreset:
    if not name:
        return PRESET_SMOOTH
    key = str(name).strip().lower()
    if key not in PRESETS:
        raise KeyError(f'Unknown preset: {name}. Available: {sorted(PRESETS)}')
    return PRESETS[key]


def list_preset_names() -> list[str]:
    return sorted(PRESETS)


def export_presets_json(configs_dir: str | Path) -> list[Path]:
    configs_dir = Path(configs_dir)
    configs_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for preset in PRESETS.values():
        path = configs_dir / f'{preset.name}.json'
        path.write_text(json.dumps(preset.to_dict(), ensure_ascii=False, indent=2), encoding='utf-8')
        saved.append(path)
    return saved
