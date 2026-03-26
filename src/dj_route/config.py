from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


DEFAULT_STRUCT_CFG: dict[str, Any] = {
    "sr": 22050,
    "hop": 512,
    "n_fft": 2048,
    "intro_frac": 0.18,
    "outro_frac": 0.18,
    "min_seg_sec": 6.0,
    "min_body_sec": 10.0,
    "max_body_heard_sec": 32.0,
    "max_cum_rate_smooth": (0.97, 1.03),
    "max_cum_rate_club": (0.95, 1.05),
    "voice_band_hz": (300, 3400),
}


@dataclass
class CachePaths:
    out_dir: Path
    struct_dir_name: str = "structure_cache_v2"
    vocal_dir_name: str = "vocal_cache_v2"

    @property
    def struct_dir(self) -> Path:
        return self.out_dir / self.struct_dir_name

    @property
    def vocal_dir(self) -> Path:
        return self.out_dir / self.vocal_dir_name

    def ensure(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.struct_dir.mkdir(parents=True, exist_ok=True)
        self.vocal_dir.mkdir(parents=True, exist_ok=True)


def merge_struct_cfg(base: Mapping[str, Any] | None = None, **updates: Any) -> dict[str, Any]:
    cfg = dict(DEFAULT_STRUCT_CFG if base is None else base)
    cfg.update({k: v for k, v in updates.items() if v is not None})
    return cfg
