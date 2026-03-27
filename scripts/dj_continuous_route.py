
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Dict, Tuple, Optional, List

import numpy as np
import pandas as pd
import soundfile as sf


def infer_route_mode_v2(title: str, genre: str, tempo: float, energy: float) -> str:
    t = str(title).lower().replace("ё", "е")

    smooth_hints = [
        "slowed", "reverb", "acoustic", "intro", "theme",
        "interstellar", "piano", "ambient", "lullaby"
    ]
    club_hints = [
        "remix", "techno", "trance", "house", "club",
        "phonk", "dance", "radio mix", "extended", "edit"
    ]

    if genre in {"dance", "energy"}:
        return "club"
    if genre == "rap":
        return "rap"
    if any(h in t for h in smooth_hints):
        return "smooth"
    if any(h in t for h in club_hints):
        return "club"
    if genre == "elecronik":
        return "club" if (float(tempo) >= 118 or float(energy) >= 0.20) else "smooth"
    if genre == "chill":
        return "club" if (float(tempo) >= 118 and float(energy) >= 0.24) else "smooth"
    return "smooth"


def choose_transition_policy_v4(row: dict, route_mode: str = "club") -> dict:
    key_d = float(row.get("key_distance", 0))
    energy_jump = float(row.get("energy_jump", 0))
    stretch = float(row.get("stretch_ratio", 1.0))
    chroma = float(row.get("chroma_sim", 0.8))
    timbre = float(row.get("timbre_sim", 0.8))
    boundary = float(row.get("boundary_bonus", 0.3))
    score2 = float(row.get("score2", 0.0))

    stretch_dev = abs(np.log2(max(stretch, 1e-6)))

    if energy_jump > 0.085:
        return {"transition_type": "cut", "fade_sec": 0.20}

    if stretch_dev > 0.04:
        if score2 >= 1.30 and energy_jump < 0.03 and key_d <= 1:
            return {"transition_type": "micro_xfade", "fade_sec": 1.20}
        return {"transition_type": "micro_xfade", "fade_sec": 1.00}

    if (
        score2 >= 1.35 and
        chroma >= 0.92 and
        timbre >= 0.92 and
        key_d <= 1 and
        energy_jump < 0.03 and
        boundary >= 0.45
    ):
        if route_mode == "club":
            return {"transition_type": "long_xfade", "fade_sec": 4.0}
        if route_mode == "smooth":
            return {"transition_type": "long_xfade", "fade_sec": 6.0}
        if route_mode == "rap":
            return {"transition_type": "long_xfade", "fade_sec": 4.5}
        return {"transition_type": "long_xfade", "fade_sec": 4.0}

    if route_mode == "club":
        return {"transition_type": "short_xfade", "fade_sec": 2.8}
    if route_mode == "smooth":
        return {"transition_type": "short_xfade", "fade_sec": 4.2}
    if route_mode == "rap":
        return {"transition_type": "short_xfade", "fade_sec": 3.2}

    return {"transition_type": "short_xfade", "fade_sec": 3.0}


def build_best_route_v2(dj, dje, djm, ok_df: pd.DataFrame, analyses: Dict[str, dict], cfg, batch_n: int = 10, seed: int = 42):
    meta = dje.prepare_meta(ok_df)
    batch_results = []
    batch_routes = []
    used_local = set()
    rng = np.random.default_rng(seed)

    for run_id in range(1, batch_n + 1):
        row = dje.pick_random_anchor(
            ok_df,
            exclude_titles=used_local,
            seed=int(rng.integers(0, 1_000_000_000))
        )

        title_norm = dje.norm_title_text(row["title"])
        used_local.add(title_norm)

        anchor_path = row["path"]
        anchor_title = row["title"]
        anchor_genre = row["genre"]
        anchor_tempo = float(row["tempo"])
        anchor_energy = float(row["energy"])

        route_mode = infer_route_mode_v2(
            title=anchor_title,
            genre=anchor_genre,
            tempo=anchor_tempo,
            energy=anchor_energy,
        )

        route_df = dje.build_route_profiled(
            dj=dj,
            start_path=anchor_path,
            df_pool=ok_df,
            analyses=analyses,
            cfg=cfg,
            meta_df=meta,
            n_tracks=8,
            route_mode=route_mode,
        ).copy()

        route_df["run_id"] = run_id
        route_df["anchor_title"] = anchor_title
        route_df["anchor_genre"] = anchor_genre
        route_df["route_mode"] = route_mode

        batch_routes.append(route_df)

        sm = djm.summarize_route_df(route_df, name=f"run_{run_id}")
        sm["run_id"] = run_id
        sm["anchor_title"] = anchor_title
        sm["anchor_genre"] = anchor_genre
        sm["anchor_tempo"] = anchor_tempo
        sm["anchor_energy"] = anchor_energy
        sm["route_mode"] = route_mode
        batch_results.append(sm)

    batch_results_df = pd.concat(batch_results, ignore_index=True)
    batch_routes_df = pd.concat(batch_routes, ignore_index=True)
    top_batch = djm.top_batch_routes(batch_results_df, topn=5)

    best_run_id = int(top_batch.iloc[0]["run_id"])
    best_route = batch_routes_df[batch_routes_df["run_id"] == best_run_id].reset_index(drop=True)
    best_route_mode = str(top_batch.iloc[0]["route_mode"])
    return batch_results_df, batch_routes_df, top_batch, best_route, best_route_mode


def _read_and_stretch_exact(dj, path: str, start_orig: float, heard_sec: float, rate: float, sr: int) -> np.ndarray:
    heard_sec = max(0.0, float(heard_sec))
    rate = max(1e-4, float(rate))
    if heard_sec <= 0:
        return np.zeros((2, 0), dtype=np.float32)

    orig_dur = heard_sec * rate + 0.25
    seg = dj.ffmpeg_read_segment(path, max(0.0, float(start_orig)), orig_dur, sr=sr, channels=2)
    seg_st = dj.time_stretch_best_effort(seg, rate=rate, sr=sr)
    need = int(round(heard_sec * sr))
    if seg_st.shape[1] < need:
        pad = np.zeros((seg_st.shape[0], need - seg_st.shape[1]), dtype=np.float32)
        seg_st = np.concatenate([seg_st, pad], axis=1)
    return seg_st[:, :need].astype(np.float32)


def _read_interval_and_stretch(dj, path: str, start_orig: float, end_orig: float, rate: float, sr: int) -> np.ndarray:
    rate = max(1e-4, float(rate))
    start_orig = max(0.0, float(start_orig))
    end_orig = max(start_orig, float(end_orig))
    orig_dur = max(0.0, end_orig - start_orig)
    if orig_dur <= 1e-6:
        return np.zeros((2, 0), dtype=np.float32)
    seg = dj.ffmpeg_read_segment(path, start_orig, orig_dur + 0.05, sr=sr, channels=2)
    seg_st = dj.time_stretch_best_effort(seg, rate=rate, sr=sr)
    return seg_st.astype(np.float32)


def _render_transition_pair(dj, row: dict, rate_a: float, rate_b: float, render_cfg) -> np.ndarray:
    sr = int(render_cfg.sr)
    pre_roll = float(render_cfg.pre_roll_sec)
    post_roll = float(render_cfg.post_roll_sec)
    fade_sec = float(render_cfg.fade_sec)

    exit_t = float(row["exit_t"])
    entry_t = float(row["entry_t"])

    a = _read_and_stretch_exact(
        dj=dj,
        path=row["A_path"],
        start_orig=max(0.0, exit_t - pre_roll * rate_a),
        heard_sec=pre_roll + fade_sec,
        rate=rate_a,
        sr=sr,
    )
    b = _read_and_stretch_exact(
        dj=dj,
        path=row["B_path"],
        start_orig=max(0.0, entry_t),
        heard_sec=post_roll + fade_sec,
        rate=rate_b,
        sr=sr,
    )
    n_fade = int(round(fade_sec * sr))
    return dj.equal_power_crossfade(a, b, n=n_fade).astype(np.float32)


def compute_route_rates(route_df: pd.DataFrame) -> pd.DataFrame:
    if len(route_df) == 0:
        return pd.DataFrame(columns=["path", "title", "playback_rate"])

    rows = []
    current_path = route_df.iloc[0]["A_path"]
    current_title = route_df.iloc[0].get("A_title", Path(str(current_path)).name)
    current_rate = 1.0
    rows.append({"path": current_path, "title": current_title, "playback_rate": current_rate})

    for _, r in route_df.iterrows():
        next_path = r["B_path"]
        next_title = r.get("B_title", Path(str(next_path)).name)
        current_rate = current_rate * float(r["stretch_ratio"])
        rows.append({"path": next_path, "title": next_title, "playback_rate": current_rate})

    return pd.DataFrame(rows)


def render_continuous_route_mix(
    dj,
    route_df: pd.DataFrame,
    render_cfg,
    out_wav: str | Path,
    route_mode: str = "club",
    intro_heard_sec: float = 12.0,
    outro_heard_sec: float = 12.0,
    gap_sec: float = 0.02,
):
    if len(route_df) == 0:
        raise ValueError("route_df is empty")

    sr = int(render_cfg.sr)
    pre_roll = float(render_cfg.pre_roll_sec)
    post_roll = float(render_cfg.post_roll_sec)
    target_peak = float(getattr(render_cfg, "target_peak", 0.98))

    rates_df = compute_route_rates(route_df)
    rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))

    pieces: List[np.ndarray] = []
    log_rows: List[dict] = []
    gap = np.zeros((2, int(round(gap_sec * sr))), dtype=np.float32)

    # intro of first track up to its first transition pre-roll
    r0 = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[r0["A_path"]])
    intro_end_orig = max(0.0, float(r0["exit_t"]) - pre_roll * rate_a0)
    intro_start_orig = max(0.0, intro_end_orig - intro_heard_sec * rate_a0)
    intro = _read_interval_and_stretch(dj, r0["A_path"], intro_start_orig, intro_end_orig, rate_a0, sr)
    if intro.shape[1] > 0:
        pieces.append(intro)
        pieces.append(gap)
        log_rows.append({
            "kind": "intro",
            "track": r0.get("A_title", Path(str(r0["A_path"])).name),
            "start_orig": intro_start_orig,
            "end_orig": intro_end_orig,
            "playback_rate": rate_a0,
            "heard_sec": intro.shape[1] / sr,
        })

    # transitions + in-between bodies
    for i in range(len(route_df)):
        row = route_df.iloc[i].to_dict()
        rate_a = float(rate_map[row["A_path"]])
        rate_b = float(rate_map[row["B_path"]])

        policy = choose_transition_policy_v4(row, route_mode=route_mode)
        local_cfg = replace(render_cfg, fade_sec=float(policy["fade_sec"]))

        trans = _render_transition_pair(dj, row, rate_a=rate_a, rate_b=rate_b, render_cfg=local_cfg)
        pieces.append(trans)
        pieces.append(gap)
        log_rows.append({
            "kind": "transition",
            "step": i + 1,
            "A_title": row.get("A_title", Path(str(row["A_path"])).name),
            "B_title": row.get("B_title", Path(str(row["B_path"])).name),
            "transition_type": policy["transition_type"],
            "fade_sec": policy["fade_sec"],
            "rate_a": rate_a,
            "rate_b": rate_b,
            "energy_jump": row.get("energy_jump", np.nan),
            "key_distance": row.get("key_distance", np.nan),
            "stretch_ratio": row.get("stretch_ratio", np.nan),
            "heard_sec": trans.shape[1] / sr,
        })

        # body of B until next transition
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if row["B_path"] != next_row["A_path"]:
                continue

            body_start_orig = float(row["entry_t"]) + post_roll * rate_b
            body_end_orig = float(next_row["exit_t"]) - pre_roll * rate_b
            body = _read_interval_and_stretch(dj, row["B_path"], body_start_orig, body_end_orig, rate_b, sr)

            # tiny edge soften: 25 ms fade-in/out on body only
            if body.shape[1] > int(0.06 * sr):
                n = int(0.025 * sr)
                fi = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
                fo = np.linspace(1.0, 0.0, n, endpoint=False, dtype=np.float32)
                body[:, :n] *= fi[None, :]
                body[:, -n:] *= fo[None, :]

            if body.shape[1] > 0:
                pieces.append(body)
                pieces.append(gap)
                log_rows.append({
                    "kind": "body",
                    "track": row.get("B_title", Path(str(row["B_path"])).name),
                    "start_orig": body_start_orig,
                    "end_orig": body_end_orig,
                    "playback_rate": rate_b,
                    "heard_sec": body.shape[1] / sr,
                })

    # outro of final track after last transition post-roll
    rl = route_df.iloc[-1].to_dict()
    rate_last = float(rate_map[rl["B_path"]])
    outro_start_orig = float(rl["entry_t"]) + post_roll * rate_last
    outro = _read_and_stretch_exact(
        dj=dj,
        path=rl["B_path"],
        start_orig=outro_start_orig,
        heard_sec=outro_heard_sec,
        rate=rate_last,
        sr=sr,
    )
    if outro.shape[1] > 0:
        pieces.append(outro)
        log_rows.append({
            "kind": "outro",
            "track": rl.get("B_title", Path(str(rl["B_path"])).name),
            "start_orig": outro_start_orig,
            "playback_rate": rate_last,
            "heard_sec": outro.shape[1] / sr,
        })

    mix = np.concatenate([p for p in pieces if p.shape[1] > 0], axis=1)
    peak = float(np.max(np.abs(mix)) + 1e-9)
    mix = (mix * (target_peak / peak)).astype(np.float32)

    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_wav, mix.T, sr)

    log_df = pd.DataFrame(log_rows)
    return out_wav, log_df, rates_df
