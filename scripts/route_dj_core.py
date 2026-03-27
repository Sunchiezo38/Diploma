from __future__ import annotations

import json
import math
import sqlite3
import subprocess
import tempfile
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import librosa
import soundfile as sf
from sklearn.metrics.pairwise import cosine_similarity

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".aiff", ".aif", ".opus", ".wma"}


@dataclass
class AnalysisConfig:
    sr_analysis: int = 22050
    sr_render: int = 44100
    max_sec_analysis: float = 120.0
    fade_sec: float = 8.0
    bars_per_phrase: int = 4
    candidate_window_sec: float = 48.0
    local_context_sec: float = 6.0
    min_beats: int = 16


@dataclass
class RenderConfig:
    sr: int = 44100
    pre_roll_sec: float = 24.0
    post_roll_sec: float = 24.0
    fade_sec: float = 8.0
    target_peak: float = 0.98


# --------------------------
# Registry / pool loading
# --------------------------

def _norm_path(s: str) -> str:
    return str(Path(str(s)).expanduser())


def stable_uid(path: str) -> str:
    return hashlib.md5(str(path).encode("utf-8")).hexdigest()[:16]


def load_pool(
    project_dir: str | Path,
    db_path: Optional[str | Path] = None,
    prefer_self_made: bool = True,
    selfmade_genres: Optional[List[str]] = None,
    datasets: Optional[List[str]] = None,
    limit: Optional[int] = None,
    self_made_only: bool = False,
    self_made_index: Optional[str | Path] = None,
) -> pd.DataFrame:
    """Loads track pool from self_made index and/or library.db."""
    project_dir = Path(project_dir)
    rows: List[dict] = []

    if self_made_index is not None:
        self_idx = Path(self_made_index)
    else:
        self_idx = project_dir / "data" / "registry" / "self_made_inspect_v1" / "index_selfmade.csv"
    if prefer_self_made and self_idx.exists():
        df = pd.read_csv(self_idx)
        df = df[df["path"].notna()].copy()
        if selfmade_genres:
            wanted = {g.strip().lower() for g in selfmade_genres}
            df = df[df["genre"].astype(str).str.lower().isin(wanted)].copy()
        df["dataset"] = "self_made"
        df["title"] = df["name"]
        for _, r in df.iterrows():
            rows.append(
                {
                    "uid": stable_uid(r["path"]),
                    "path": _norm_path(r["path"]),
                    "dataset": "self_made",
                    "genre": str(r.get("genre", "unknown")),
                    "title": str(r.get("title", r.get("name", Path(r["path"]).name))),
                    "duration_sec": float(r["duration_sec"]) if pd.notna(r.get("duration_sec")) else np.nan,
                }
            )

    if not self_made_only:
        if db_path is None:
            db_path = project_dir / "data" / "library.db"
        db_path = Path(db_path)
    if not self_made_only and db_path is not None and Path(db_path).exists():
        con = sqlite3.connect(db_path)
        q = "SELECT abs_path, dataset, name FROM tracks"
        df = pd.read_sql_query(q, con)
        con.close()
        df = df[df["abs_path"].notna()].copy()
        if datasets:
            wanted_ds = {d.strip().lower() for d in datasets}
            df = df[df["dataset"].astype(str).str.lower().isin(wanted_ds)].copy()
        for _, r in df.iterrows():
            p = _norm_path(r["abs_path"])
            if Path(p).suffix.lower() not in AUDIO_EXTS:
                continue
            rows.append(
                {
                    "uid": stable_uid(p),
                    "path": p,
                    "dataset": str(r.get("dataset", "unknown")),
                    "genre": str(r.get("dataset", "unknown")),
                    "title": str(r.get("name", Path(p).name)),
                    "duration_sec": np.nan,
                }
            )

    out = pd.DataFrame(rows).drop_duplicates(subset=["path"]).reset_index(drop=True)
    out["exists"] = out["path"].apply(lambda p: Path(p).exists())
    out = out[out["exists"]].drop(columns=["exists"]).reset_index(drop=True)
    if limit:
        out = out.head(limit).copy()
    if len(out) == 0:
        raise RuntimeError("Пул треков пуст. Проверь self_made index или library.db.")
    return out


# --------------------------
# Audio helpers
# --------------------------

def ffmpeg_read_segment(path: str, offset: float, duration: float, sr: int = 44100, channels: int = 2) -> np.ndarray:
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, float(offset)):.3f}",
        "-t", f"{max(0.01, float(duration)):.3f}",
        "-i", str(path),
        "-ac", str(channels),
        "-ar", str(sr),
        "-f", "f32le", "pipe:1",
    ]
    raw = subprocess.check_output(cmd, stderr=subprocess.STDOUT)
    y = np.frombuffer(raw, dtype=np.float32)
    if channels > 1:
        y = y.reshape(-1, channels).T  # (C, N)
    else:
        y = y.reshape(1, -1)
    return y.astype(np.float32)


def load_analysis_audio(path: str, sr: int, max_sec: float) -> Tuple[np.ndarray, int]:
    y, sr = librosa.load(path, sr=sr, mono=True)
    if max_sec is not None:
        y = y[: int(max_sec * sr)]
    return y.astype(np.float32), sr


def peak_normalize(y: np.ndarray, target_peak: float = 0.98) -> np.ndarray:
    peak = float(np.max(np.abs(y)) + 1e-9)
    return (y * (target_peak / peak)).astype(np.float32)


def equal_power_crossfade(a: np.ndarray, b: np.ndarray, n: int) -> np.ndarray:
    t = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
    fo = np.cos(0.5 * np.pi * t)
    fi = np.sin(0.5 * np.pi * t)
    if a.ndim == 1:
        mix = a[-n:] * fo + b[:n] * fi
        return np.concatenate([a[:-n], mix, b[n:]], axis=0).astype(np.float32)
    mix = a[:, -n:] * fo[None, :] + b[:, :n] * fi[None, :]
    return np.concatenate([a[:, :-n], mix, b[:, n:]], axis=1).astype(np.float32)


def time_stretch_best_effort(y: np.ndarray, rate: float, sr: int) -> np.ndarray:
    """rate>1 => faster. Supports mono or stereo. Tries pyrubberband first, else librosa."""
    rate = float(rate)
    if abs(rate - 1.0) < 1e-4:
        return y.astype(np.float32)

    try:
        import pyrubberband as pyrb  # type: ignore
        if y.ndim == 1:
            return pyrb.time_stretch(y, sr, rate).astype(np.float32)
        ch = [pyrb.time_stretch(y[i], sr, rate).astype(np.float32) for i in range(y.shape[0])]
        m = min(len(c) for c in ch)
        return np.stack([c[:m] for c in ch], axis=0)
    except Exception:
        pass

    if y.ndim == 1:
        return librosa.effects.time_stretch(y, rate=rate).astype(np.float32)
    ch = [librosa.effects.time_stretch(y[i], rate=rate).astype(np.float32) for i in range(y.shape[0])]
    m = min(len(c) for c in ch)
    return np.stack([c[:m] for c in ch], axis=0)


# --------------------------
# Analysis
# --------------------------

def _safe_norm(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v) + 1e-9
    return (v / n).astype(np.float32)


def _frame_index(times: np.ndarray, t: float) -> int:
    if len(times) == 0:
        return 0
    return int(np.clip(np.searchsorted(times, t, side="left"), 0, len(times) - 1))


def _local_slice(times: np.ndarray, t: float, radius_sec: float) -> np.ndarray:
    if len(times) == 0:
        return np.arange(0, 0)
    lo = np.searchsorted(times, t - radius_sec, side="left")
    hi = np.searchsorted(times, t + radius_sec, side="right")
    return np.arange(lo, hi)


def _tempo_correct(tempo: float) -> float:
    t = float(tempo)
    if t <= 0:
        return 0.0
    if t < 60:
        return t * 2.0
    if t > 220:
        return t / 2.0
    return t


def analyze_track(path: str, cfg: AnalysisConfig = AnalysisConfig()) -> Dict[str, np.ndarray | float | int | str]:
    y, sr = load_analysis_audio(path, sr=cfg.sr_analysis, max_sec=cfg.max_sec_analysis)
    duration = len(y) / sr

    y_harm, y_perc = librosa.effects.hpss(y)
    onset_env = librosa.onset.onset_strength(y=y_perc, sr=sr)
    tempo, beat_frames = librosa.beat.beat_track(y=y_perc, sr=sr, onset_envelope=onset_env, units="frames")
    tempo = _tempo_correct(float(tempo))
    beat_frames = np.asarray(beat_frames, dtype=int)
    beats = librosa.frames_to_time(beat_frames, sr=sr).astype(np.float32)
    if len(beats) < cfg.min_beats:
        tempo2, beat_frames2 = librosa.beat.beat_track(y=y, sr=sr, units="frames")
        tempo = _tempo_correct(float(tempo2)) if len(beat_frames2) > len(beat_frames) else tempo
        beat_frames = np.asarray(beat_frames2 if len(beat_frames2) > len(beat_frames) else beat_frames, dtype=int)
        beats = librosa.frames_to_time(beat_frames, sr=sr).astype(np.float32)
    downbeats = beats[::4].astype(np.float32) if len(beats) else np.array([], dtype=np.float32)

    rms = librosa.feature.rms(y=y)[0].astype(np.float32)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0].astype(np.float32)
    chroma = librosa.feature.chroma_cqt(y=y_harm, sr=sr).astype(np.float32)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20).astype(np.float32)
    flatness = librosa.feature.spectral_flatness(y=y)[0].astype(np.float32)
    zcr = librosa.feature.zero_crossing_rate(y)[0].astype(np.float32)

    times = librosa.times_like(rms, sr=sr).astype(np.float32)

    rms_n = (rms - rms.min()) / (rms.max() - rms.min() + 1e-9)
    cmean = chroma.mean(axis=0)
    cstd = chroma.std(axis=0)
    chroma_flux = np.zeros_like(cmean)
    if chroma.shape[1] > 1:
        chroma_flux[1:] = np.linalg.norm(np.diff(chroma, axis=1), axis=0)
        chroma_flux = chroma_flux / (chroma_flux.max() + 1e-9)
    rms_flux = np.zeros_like(rms_n)
    if len(rms_n) > 1:
        rms_flux[1:] = np.abs(np.diff(rms_n))
        rms_flux = rms_flux / (rms_flux.max() + 1e-9)
    novelty = 0.65 * chroma_flux + 0.35 * rms_flux
    novelty = novelty.astype(np.float32)

    key_proxy = int(np.argmax(chroma.mean(axis=1))) if chroma.size else 0
    global_mfcc = mfcc.mean(axis=1) if mfcc.size else np.zeros(20, dtype=np.float32)
    global_chroma = chroma.mean(axis=1) if chroma.size else np.zeros(12, dtype=np.float32)
    global_emb = _safe_norm(np.concatenate([global_mfcc, global_chroma]).astype(np.float32))

    loudness_db = float(20.0 * np.log10(float(np.mean(rms)) + 1e-9))
    harmonic_ratio = float(np.sqrt(np.mean(y_harm ** 2)) / (np.sqrt(np.mean(y ** 2)) + 1e-9))

    return {
        "path": path,
        "tempo": float(tempo),
        "duration": float(duration),
        "beats": beats,
        "downbeats": downbeats,
        "times": times,
        "rms": rms,
        "centroid": centroid,
        "chroma": chroma,
        "mfcc": mfcc,
        "flatness": flatness,
        "zcr": zcr,
        "novelty": novelty,
        "key_proxy": int(key_proxy),
        "energy": float(np.mean(rms)),
        "loudness_db": loudness_db,
        "harmonic_ratio": harmonic_ratio,
        "global_emb": global_emb,
    }


def analyze_pool(df_pool: pd.DataFrame, cfg: AnalysisConfig = AnalysisConfig()) -> Dict[str, dict]:
    analyses: Dict[str, dict] = {}
    for _, row in df_pool.iterrows():
        path = row["path"]
        try:
            analyses[path] = analyze_track(path, cfg=cfg)
        except Exception as e:
            analyses[path] = {"path": path, "error": repr(e)}
    return analyses


# --------------------------
# Candidate points and local descriptors
# --------------------------

def _local_descriptor(ana: dict, t: float, radius_sec: float) -> dict:
    idx = _local_slice(ana["times"], float(t), radius_sec)
    if len(idx) == 0:
        return {
            "rms": ana["energy"],
            "centroid": float(np.mean(ana["centroid"])),
            "novelty": 0.0,
            "mfcc": np.zeros(20, dtype=np.float32),
            "chroma": np.zeros(12, dtype=np.float32),
        }
    return {
        "rms": float(np.mean(ana["rms"][idx])),
        "centroid": float(np.mean(ana["centroid"][idx])),
        "novelty": float(np.mean(ana["novelty"][idx])),
        "mfcc": ana["mfcc"][:, idx].mean(axis=1).astype(np.float32),
        "chroma": ana["chroma"][:, idx].mean(axis=1).astype(np.float32),
    }


def _key_distance(k1: int, k2: int) -> int:
    d = abs(int(k1) - int(k2)) % 12
    return int(min(d, 12 - d))


def candidate_points(ana: dict, side: str, cfg: AnalysisConfig = AnalysisConfig(), max_points: int = 10) -> List[dict]:
    beats = ana.get("downbeats")
    if beats is None or len(beats) == 0:
        return []
    duration = float(ana["duration"])
    w = float(cfg.candidate_window_sec)
    if side == "exit":
        pts = beats[(beats >= max(0.0, duration - w)) & (beats <= max(0.0, duration - cfg.fade_sec - 1.0))]
    else:
        pts = beats[(beats >= 1.0) & (beats <= min(duration - cfg.fade_sec - 1.0, w))]
    out: List[dict] = []
    for t in pts.tolist():
        d = _local_descriptor(ana, t, cfg.local_context_sec / 2.0)
        # exits want boundary/novelty and slightly lower flatness; entries want novelty but not too quiet
        score = 0.55 * d["novelty"] + 0.30 * (d["rms"] / (ana["energy"] + 1e-9)) + 0.15 * ana["harmonic_ratio"]
        out.append({
            "t": float(t),
            "score": float(score),
            "novelty": float(d["novelty"]),
            "rms": float(d["rms"]),
            "centroid": float(d["centroid"]),
            "mfcc": d["mfcc"],
            "chroma": d["chroma"],
        })
    out = sorted(out, key=lambda x: x["score"], reverse=True)
    return out[:max_points]


# --------------------------
# Transition scoring
# --------------------------

def transition_cost(ana_a: dict, ana_b: dict, exit_pt: dict, entry_pt: dict, cfg: AnalysisConfig = AnalysisConfig()) -> dict:
    bpm_a = float(ana_a.get("tempo", 0.0))
    bpm_b = float(ana_b.get("tempo", 0.0))
    if bpm_a <= 0 or bpm_b <= 0:
        bpm_penalty = 9.0
        stretch_ratio = 1.0
    else:
        stretch_ratio = bpm_a / bpm_b
        bpm_penalty = abs(math.log2(stretch_ratio)) * 8.0

    key_dist = _key_distance(int(ana_a.get("key_proxy", 0)), int(ana_b.get("key_proxy", 0)))
    key_penalty = 0.0 if key_dist == 0 else (0.8 if key_dist in {1, 2} else 2.0 + 0.5 * (key_dist - 2))

    energy_jump = abs(exit_pt["rms"] - entry_pt["rms"]) / (max(exit_pt["rms"], entry_pt["rms"], 1e-6))
    energy_penalty = 4.0 * energy_jump

    timbre_sim = float(cosine_similarity(exit_pt["mfcc"].reshape(1, -1), entry_pt["mfcc"].reshape(1, -1))[0, 0])
    timbre_penalty = 2.5 * (1.0 - max(-1.0, min(1.0, timbre_sim)))

    chroma_sim = float(cosine_similarity(exit_pt["chroma"].reshape(1, -1), entry_pt["chroma"].reshape(1, -1))[0, 0])
    harmonic_penalty = 2.5 * (1.0 - max(-1.0, min(1.0, chroma_sim)))

    boundary_bonus = 1.75 * (exit_pt["novelty"] + entry_pt["novelty"])
    stretch_penalty = 0.0 if 0.97 <= stretch_ratio <= 1.03 else 2.0 * abs(1.0 - stretch_ratio)

    total = (
        bpm_penalty
        + key_penalty
        + energy_penalty
        + timbre_penalty
        + harmonic_penalty
        + stretch_penalty
        - boundary_bonus
    )

    return {
        "cost": float(total),
        "bpm_a": bpm_a,
        "bpm_b": bpm_b,
        "stretch_ratio": float(stretch_ratio),
        "key_distance": int(key_dist),
        "energy_jump": float(energy_jump),
        "timbre_sim": float(timbre_sim),
        "chroma_sim": float(chroma_sim),
        "boundary_bonus": float(boundary_bonus),
        "exit_t": float(exit_pt["t"]),
        "entry_t": float(entry_pt["t"]),
    }


def find_best_transition(ana_a: dict, ana_b: dict, cfg: AnalysisConfig = AnalysisConfig()) -> dict:
    exits = candidate_points(ana_a, side="exit", cfg=cfg, max_points=10)
    entries = candidate_points(ana_b, side="entry", cfg=cfg, max_points=10)
    if not exits or not entries:
        raise RuntimeError("Не удалось найти candidate transition points.")

    best: Optional[dict] = None
    for ex in exits:
        for en in entries:
            sc = transition_cost(ana_a, ana_b, ex, en, cfg=cfg)
            if best is None or sc["cost"] < best["cost"]:
                best = sc
    assert best is not None
    return best


def build_feature_table(df_pool: pd.DataFrame, analyses: Dict[str, dict]) -> pd.DataFrame:
    rows: List[dict] = []
    for _, row in df_pool.iterrows():
        ana = analyses.get(row["path"], {})
        rows.append({
            **row.to_dict(),
            "tempo": ana.get("tempo", np.nan),
            "duration_an": ana.get("duration", np.nan),
            "key_proxy": ana.get("key_proxy", np.nan),
            "energy": ana.get("energy", np.nan),
            "loudness_db": ana.get("loudness_db", np.nan),
            "harmonic_ratio": ana.get("harmonic_ratio", np.nan),
            "error": ana.get("error", None),
        })
    return pd.DataFrame(rows)


def rank_next_tracks(
    anchor_path: str,
    df_pool: pd.DataFrame,
    analyses: Dict[str, dict],
    cfg: AnalysisConfig = AnalysisConfig(),
    topn: int = 15,
    retrieval_k: int = 50,
) -> pd.DataFrame:
    valid_paths = [p for p in df_pool["path"].tolist() if p in analyses and "error" not in analyses[p]]
    if anchor_path not in valid_paths:
        raise ValueError("anchor_path not analyzed or missing")

    emb = np.stack([analyses[p]["global_emb"] for p in valid_paths], axis=0)
    sims = cosine_similarity(emb, emb)
    ix = valid_paths.index(anchor_path)
    order = np.argsort(-sims[ix])

    rows: List[dict] = []
    ana_a = analyses[anchor_path]
    for j in order:
        cand_path = valid_paths[j]
        if cand_path == anchor_path:
            continue
        base_sim = float(sims[ix, j])
        if len(rows) >= retrieval_k:
            break
        ana_b = analyses[cand_path]
        try:
            best = find_best_transition(ana_a, ana_b, cfg=cfg)
            rows.append({
                "A_path": anchor_path,
                "B_path": cand_path,
                "base_sim": base_sim,
                **best,
            })
        except Exception as e:
            rows.append({"A_path": anchor_path, "B_path": cand_path, "base_sim": base_sim, "error": repr(e)})

    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    if "error" in df.columns:
        df = df[df["error"].isna()].copy()
    if len(df) == 0:
        return df
    df["score"] = df["base_sim"] - 0.15 * df["cost"]
    return df.sort_values(["score", "base_sim"], ascending=False).head(topn).reset_index(drop=True)


def build_route(
    start_path: str,
    df_pool: pd.DataFrame,
    analyses: Dict[str, dict],
    n_tracks: int = 8,
    cfg: AnalysisConfig = AnalysisConfig(),
) -> pd.DataFrame:
    used = {start_path}
    cur = start_path
    rows: List[dict] = []
    for step in range(1, n_tracks):
        cand = rank_next_tracks(cur, df_pool, analyses, cfg=cfg, topn=20, retrieval_k=80)
        if len(cand) == 0:
            break
        chosen = None
        for _, r in cand.iterrows():
            if r["B_path"] not in used:
                chosen = r
                break
        if chosen is None:
            break
        rows.append(chosen.to_dict())
        cur = chosen["B_path"]
        used.add(cur)
    return pd.DataFrame(rows)


# --------------------------
# Rendering
# --------------------------

def render_transition(
    path_a: str,
    path_b: str,
    transition: dict,
    render_cfg: RenderConfig = RenderConfig(),
    out_wav: Optional[str | Path] = None,
) -> dict:
    sr = render_cfg.sr
    exit_t = float(transition["exit_t"])
    entry_t = float(transition["entry_t"])
    fade_sec = float(render_cfg.fade_sec)
    pre_roll_sec = float(render_cfg.pre_roll_sec)
    post_roll_sec = float(render_cfg.post_roll_sec)
    rate = float(transition.get("stretch_ratio", 1.0))

    seg_a = ffmpeg_read_segment(path_a, max(0.0, exit_t - pre_roll_sec), pre_roll_sec + fade_sec, sr=sr, channels=2)
    seg_b = ffmpeg_read_segment(path_b, max(0.0, entry_t), post_roll_sec + fade_sec, sr=sr, channels=2)

    # Make B follow tempo of A. librosa/pyrubberband: rate>1 => faster.
    seg_b_st = time_stretch_best_effort(seg_b, rate=rate, sr=sr)

    n_fade = int(round(fade_sec * sr))
    if seg_a.shape[1] < n_fade + 1 or seg_b_st.shape[1] < n_fade + 1:
        raise RuntimeError("Слишком короткие сегменты для рендера transition.")

    mix = equal_power_crossfade(seg_a, seg_b_st, n=n_fade)
    mix = peak_normalize(mix, target_peak=render_cfg.target_peak)

    if out_wav is not None:
        out_wav = Path(out_wav)
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out_wav, mix.T, sr)

    return {
        "audio": mix,
        "sr": sr,
        "n_samples": int(mix.shape[1]),
        "out_wav": str(out_wav) if out_wav is not None else None,
    }


def route_to_playlist(df_route: pd.DataFrame, start_path: str) -> List[str]:
    seq = [start_path]
    if len(df_route) == 0:
        return seq
    seq.extend(df_route["B_path"].tolist())
    return seq


def save_json(obj: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
