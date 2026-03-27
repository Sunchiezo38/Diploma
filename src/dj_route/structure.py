from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import librosa
import numpy as np
import pandas as pd

from .config import CachePaths, DEFAULT_STRUCT_CFG, merge_struct_cfg


class StructureService:
    def __init__(
        self,
        out_dir: str | Path,
        cfg: dict[str, Any] | None = None,
        *,
        struct_dir_name: str = "structure_cache_v2",
        vocal_dir_name: str = "vocal_cache_v2",
    ) -> None:
        self.cfg = merge_struct_cfg(DEFAULT_STRUCT_CFG if cfg is None else cfg)
        self.cache_paths = CachePaths(Path(out_dir), struct_dir_name, vocal_dir_name)
        self.cache_paths.ensure()
        self.struct_cache: dict[str, dict[str, Any]] = {}
        self.vocal_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    @staticmethod
    def _safe_cosine(a: np.ndarray, b: np.ndarray) -> float:
        na = np.linalg.norm(a)
        nb = np.linalg.norm(b)
        if na == 0 or nb == 0:
            return 0.0
        return float(np.dot(a, b) / (na * nb))

    @staticmethod
    def _norm01(x: np.ndarray | list[float]) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        if len(x) == 0:
            return x
        mn = np.nanmin(x)
        mx = np.nanmax(x)
        if not np.isfinite(mn) or not np.isfinite(mx) or mx <= mn:
            return np.zeros_like(x, dtype=float)
        return (x - mn) / (mx - mn)

    def analyze_track_structure_v2(self, path: str | Path) -> dict[str, Any]:
        path = str(path)
        sr = int(self.cfg["sr"])
        hop = int(self.cfg["hop"])

        y, _ = librosa.load(path, sr=sr, mono=True)
        duration = len(y) / sr

        tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop)
        beats = np.asarray(beats, dtype=int)

        if len(beats) < 16:
            segs = pd.DataFrame(
                [
                    {
                        "seg_id": 0,
                        "start_t": 0.0,
                        "end_t": min(duration * 0.18, max(8.0, duration * 0.2)),
                        "role": "intro",
                        "subrole": "intro",
                    },
                    {
                        "seg_id": 1,
                        "start_t": min(duration * 0.18, max(8.0, duration * 0.2)),
                        "end_t": max(duration * 0.82, duration - 8.0),
                        "role": "body",
                        "subrole": "verse",
                    },
                    {
                        "seg_id": 2,
                        "start_t": max(duration * 0.82, duration - 8.0),
                        "end_t": duration,
                        "role": "outro",
                        "subrole": "outro",
                    },
                ]
            )
            return {
                "path": path,
                "tempo": float(tempo) if np.isfinite(tempo) else np.nan,
                "duration_sec": float(duration),
                "segments": segs,
            }

        beat_times = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
        beat_times = np.concatenate([beat_times, [duration]])

        chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=8, hop_length=hop)
        rms = librosa.feature.rms(y=y, hop_length=hop)
        contrast = librosa.feature.spectral_contrast(y=y, sr=sr, hop_length=hop)

        feat = np.vstack(
            [
                librosa.util.sync(chroma, beats, aggregate=np.median),
                librosa.util.sync(mfcc, beats, aggregate=np.mean),
                librosa.util.sync(rms, beats, aggregate=np.mean),
                librosa.util.sync(contrast, beats, aggregate=np.mean),
            ]
        )

        n_segments = int(np.clip(round(duration / float(self.cfg["min_seg_sec"])), 4, 10))
        bounds = librosa.segment.agglomerative(feat, k=n_segments)
        bounds = np.unique(np.concatenate([[0], bounds, [feat.shape[1]]]))
        bounds = bounds[(bounds >= 0) & (bounds <= feat.shape[1])]

        rows: list[dict[str, Any]] = []
        centroids: list[np.ndarray] = []
        for i in range(len(bounds) - 1):
            s = int(bounds[i])
            e = int(bounds[i + 1])
            if e <= s:
                continue
            start_t = float(beat_times[min(s, len(beat_times) - 1)])
            end_t = float(beat_times[min(e, len(beat_times) - 1)])
            if end_t - start_t < 2.0:
                continue
            seg_feat = feat[:, s:e]
            centroids.append(np.mean(seg_feat, axis=1))
            energy_mean = float(np.mean(seg_feat[-8])) if seg_feat.shape[0] >= 8 else 0.0
            rows.append(
                {
                    "seg_id": len(rows),
                    "beat_s": s,
                    "beat_e": e,
                    "start_t": start_t,
                    "end_t": end_t,
                    "dur_sec": end_t - start_t,
                    "energy_mean": energy_mean,
                }
            )

        segs = pd.DataFrame(rows)
        if segs.empty:
            return {
                "path": path,
                "tempo": float(tempo) if np.isfinite(tempo) else np.nan,
                "duration_sec": float(duration),
                "segments": pd.DataFrame(),
            }

        rep_scores = []
        for i in range(len(centroids)):
            sims = [self._safe_cosine(centroids[i], centroids[j]) for j in range(len(centroids)) if j != i]
            rep_scores.append(sum(sim > 0.94 for sim in sims))
        segs["repeat_score"] = rep_scores

        intro_border = float(self.cfg["intro_frac"]) * duration
        outro_border = (1.0 - float(self.cfg["outro_frac"])) * duration
        median_energy = float(segs["energy_mean"].median())

        roles: list[str] = []
        subroles: list[str] = []
        for _, row in segs.iterrows():
            if row["start_t"] <= intro_border:
                role, subrole = "intro", "intro"
            elif row["end_t"] >= outro_border:
                role, subrole = "outro", "outro"
            else:
                role = "body"
                subrole = "chorus" if (row["repeat_score"] >= 1 and row["energy_mean"] >= median_energy) else "verse"
            roles.append(role)
            subroles.append(subrole)
        segs["role"] = roles
        segs["subrole"] = subroles

        return {
            "path": path,
            "tempo": float(tempo) if np.isfinite(tempo) else np.nan,
            "duration_sec": float(duration),
            "segments": segs,
        }

    def get_track_structure_v2(self, path: str | Path) -> dict[str, Any]:
        path = str(path)
        if path in self.struct_cache:
            return self.struct_cache[path]

        cache_file = self.cache_paths.struct_dir / f"{Path(path).stem}.segments.csv"
        meta_file = self.cache_paths.struct_dir / f"{Path(path).stem}.segments.meta.json"
        if cache_file.exists() and meta_file.exists():
            segs = pd.read_csv(cache_file)
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            obj = {
                "path": path,
                "tempo": meta["tempo"],
                "duration_sec": meta["duration_sec"],
                "segments": segs,
            }
            self.struct_cache[path] = obj
            return obj

        obj = self.analyze_track_structure_v2(path)
        obj["segments"].to_csv(cache_file, index=False, encoding="utf-8")
        meta_file.write_text(
            json.dumps(
                {"tempo": obj["tempo"], "duration_sec": obj["duration_sec"]},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        self.struct_cache[path] = obj
        return obj

    def compute_vocal_proxy_v1(self, path: str | Path) -> tuple[np.ndarray, np.ndarray]:
        path = str(path)
        sr = int(self.cfg["sr"])
        hop = int(self.cfg["hop"])
        y, _ = librosa.load(path, sr=sr, mono=True)

        S = np.abs(librosa.stft(y, n_fft=int(self.cfg["n_fft"]), hop_length=hop))
        freqs = librosa.fft_frequencies(sr=sr, n_fft=int(self.cfg["n_fft"]))
        f_lo, f_hi = self.cfg["voice_band_hz"]
        band_mask = (freqs >= f_lo) & (freqs <= f_hi)
        band_ratio = S[band_mask].sum(axis=0) / (S.sum(axis=0) + 1e-8)

        y_harm, _ = librosa.effects.hpss(y)
        rms_h = librosa.feature.rms(y=y_harm, hop_length=hop)[0]
        rms_t = librosa.feature.rms(y=y, hop_length=hop)[0] + 1e-8
        harmonic_ratio = rms_h / rms_t

        try:
            _f0, voiced_flag, voiced_prob = librosa.pyin(
                y_harm,
                fmin=librosa.note_to_hz("C2"),
                fmax=librosa.note_to_hz("C6"),
                frame_length=int(self.cfg["n_fft"]),
                hop_length=hop,
            )
            if voiced_prob is not None:
                voiced = np.nan_to_num(voiced_prob.astype(float))
            elif voiced_flag is not None:
                voiced = np.nan_to_num(voiced_flag.astype(float))
            else:
                voiced = np.zeros_like(band_ratio)
        except Exception:
            voiced = np.zeros_like(band_ratio)

        score = (
            0.40 * self._norm01(band_ratio)
            + 0.25 * self._norm01(harmonic_ratio)
            + 0.35 * self._norm01(voiced)
        )
        score = np.clip(score, 0.0, 1.0)
        times = librosa.frames_to_time(np.arange(len(score)), sr=sr, hop_length=hop)
        return times, score

    def get_vocal_proxy_v1(self, path: str | Path) -> tuple[np.ndarray, np.ndarray]:
        path = str(path)
        if path in self.vocal_cache:
            return self.vocal_cache[path]
        cache_file = self.cache_paths.vocal_dir / f"{Path(path).stem}.vocal_proxy.csv"
        if cache_file.exists():
            df = pd.read_csv(cache_file)
            out = (df["time"].to_numpy(dtype=float), df["vocal_score"].to_numpy(dtype=float))
            self.vocal_cache[path] = out
            return out
        times, score = self.compute_vocal_proxy_v1(path)
        pd.DataFrame({"time": times, "vocal_score": score}).to_csv(cache_file, index=False, encoding="utf-8")
        self.vocal_cache[path] = (times, score)
        return times, score

    def window_vocal_mean(self, path: str | Path, t0: float, t1: float) -> float:
        times, score = self.get_vocal_proxy_v1(path)
        mask = (times >= float(t0)) & (times <= float(t1))
        if mask.sum() == 0:
            return 0.0
        return float(np.mean(score[mask]))

    def _pick_low_vocal_point(self, path: str | Path, start_t: float, end_t: float, prefer: str = "early") -> float:
        start_t = float(max(0.0, start_t))
        end_t = float(max(start_t + 0.5, end_t))
        times, score = self.get_vocal_proxy_v1(path)
        mask = (times >= start_t) & (times <= end_t)
        if mask.sum() == 0:
            return start_t
        tt = times[mask]
        ss = score[mask]
        best = np.min(ss)
        cand = tt[ss <= best + 1e-6]
        return float(cand[-1] if prefer == "late" else cand[0])

    def choose_entry_time_v2(self, path: str | Path, struct_obj: dict[str, Any]) -> float:
        segs = struct_obj["segments"].copy()
        dur = float(struct_obj["duration_sec"])
        if segs.empty:
            return min(8.0, max(2.0, dur * 0.1))
        intro = segs[segs["role"] == "intro"]
        body = segs[segs["role"] == "body"]
        if not intro.empty:
            seg = intro.iloc[0]
            start_t = seg["start_t"] + 1.0
            end_t = min(seg["end_t"] - 1.0, seg["start_t"] + 10.0)
            return self._pick_low_vocal_point(path, start_t, max(start_t + 0.5, end_t), prefer="early")
        seg = body.iloc[0] if not body.empty else segs.iloc[0]
        start_t = seg["start_t"] + 1.0
        end_t = min(seg["end_t"] - 1.0, seg["start_t"] + 8.0)
        return self._pick_low_vocal_point(path, start_t, max(start_t + 0.5, end_t), prefer="early")

    def choose_exit_time_v2(self, path: str | Path, struct_obj: dict[str, Any], after_t: float | None = None) -> float:
        segs = struct_obj["segments"].copy()
        dur = float(struct_obj["duration_sec"])
        if segs.empty:
            base = dur - 10.0 if after_t is None else max(after_t + 2.0, dur - 8.0)
            return float(np.clip(base, 2.0, max(2.5, dur - 1.0)))
        outro = segs[segs["role"] == "outro"]
        body = segs[segs["role"] == "body"]
        seg = outro.iloc[0] if not outro.empty else (body.iloc[-1] if not body.empty else segs.iloc[-1])
        start_t = seg["start_t"] + 1.0
        end_t = seg["end_t"] - 1.0
        if after_t is not None:
            start_t = max(start_t, float(after_t) + 1.0)
        if end_t <= start_t:
            end_t = min(dur - 1.0, start_t + 2.0)
        return self._pick_low_vocal_point(path, start_t, end_t, prefer="late")

    def estimate_vocal_overlap_risk(self, a_path: str | Path, b_path: str | Path, exit_t: float, entry_t: float, fade_sec: float) -> float:
        a_v = self.window_vocal_mean(a_path, max(0.0, exit_t - fade_sec), exit_t)
        b_v = self.window_vocal_mean(b_path, entry_t, entry_t + fade_sec)
        return float(0.5 * (a_v + b_v))

    @staticmethod
    def choose_transition_policy_v2(row: dict[str, Any]) -> tuple[str, float]:
        stretch_dev = abs(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6)))
        ej = float(row.get("energy_jump", 0.0))
        kd = float(row.get("key_distance", 0.0))
        score2 = float(row.get("score2", 0.0))
        vocal_risk = float(row.get("vocal_overlap_risk", 0.0))
        if vocal_risk > 0.72 or ej > 0.12:
            return "cut", 0.15
        if vocal_risk > 0.48 or stretch_dev > 0.04 or ej > 0.07:
            return "micro_xfade", 0.9
        if score2 >= 1.30 and ej < 0.03 and kd <= 1 and vocal_risk < 0.22:
            return "long_xfade", 5.0
        return "short_xfade", 2.8

    def refine_route_windows_v2(self, route_df: pd.DataFrame, min_body_sec: float | None = None) -> pd.DataFrame:
        min_body_sec = float(self.cfg["min_body_sec"] if min_body_sec is None else min_body_sec)
        rr = route_df.copy().reset_index(drop=True)
        if "entry_t" not in rr.columns:
            rr["entry_t"] = np.nan
        if "exit_t" not in rr.columns:
            rr["exit_t"] = np.nan
        rr["entry_t_v2"] = np.nan
        rr["exit_t_v2"] = np.nan
        rr["vocal_overlap_risk"] = np.nan
        rr["transition_type_v2"] = None
        rr["fade_sec_v2"] = np.nan

        for i, row in rr.iterrows():
            a_struct = self.get_track_structure_v2(row["A_path"])
            b_struct = self.get_track_structure_v2(row["B_path"])
            rr.loc[i, "exit_t_v2"] = self.choose_exit_time_v2(row["A_path"], a_struct)
            rr.loc[i, "entry_t_v2"] = self.choose_entry_time_v2(row["B_path"], b_struct)

        for i in range(len(rr) - 1):
            if rr.loc[i, "B_path"] != rr.loc[i + 1, "A_path"]:
                continue
            mid_path = rr.loc[i, "B_path"]
            mid_struct = self.get_track_structure_v2(mid_path)
            entry_t = float(rr.loc[i, "entry_t_v2"])
            next_exit = float(rr.loc[i + 1, "exit_t_v2"])
            if next_exit - entry_t < min_body_sec:
                rr.loc[i + 1, "exit_t_v2"] = self.choose_exit_time_v2(mid_path, mid_struct, after_t=entry_t + min_body_sec)

        for i, row in rr.iterrows():
            vocal_risk = self.estimate_vocal_overlap_risk(
                row["A_path"],
                row["B_path"],
                float(row["exit_t_v2"]),
                float(row["entry_t_v2"]),
                fade_sec=2.0,
            )
            rr.loc[i, "vocal_overlap_risk"] = vocal_risk
            tr_type, fade_sec = self.choose_transition_policy_v2({**row.to_dict(), "vocal_overlap_risk": vocal_risk})
            rr.loc[i, "transition_type_v2"] = tr_type
            rr.loc[i, "fade_sec_v2"] = fade_sec

        rr["entry_t_old"] = rr["entry_t"]
        rr["exit_t_old"] = rr["exit_t"]
        rr["entry_t"] = rr["entry_t_v2"]
        rr["exit_t"] = rr["exit_t_v2"]
        return rr

    def clamp_route_rates_v2(self, route_df: pd.DataFrame, route_mode: str) -> pd.DataFrame:
        rr = route_df.copy().reset_index(drop=True)
        if route_mode == "smooth":
            rate_min, rate_max = self.cfg["max_cum_rate_smooth"]
        else:
            rate_min, rate_max = self.cfg["max_cum_rate_club"]

        current_rate = 1.0
        rate_a_list: list[float] = []
        rate_b_list: list[float] = []
        stretch_fixed: list[float] = []
        for _, row in rr.iterrows():
            raw_stretch = float(row.get("stretch_ratio", 1.0))
            proposed = current_rate * raw_stretch
            if proposed < rate_min:
                fixed = rate_min / max(current_rate, 1e-8)
            elif proposed > rate_max:
                fixed = rate_max / max(current_rate, 1e-8)
            else:
                fixed = raw_stretch
            next_rate = current_rate * fixed
            rate_a_list.append(current_rate)
            rate_b_list.append(next_rate)
            stretch_fixed.append(fixed)
            current_rate = next_rate

        rr["rate_a"] = rate_a_list
        rr["rate_b"] = rate_b_list
        rr["stretch_ratio_raw"] = rr.get("stretch_ratio", 1.0)
        rr["stretch_ratio"] = stretch_fixed
        return rr

    @staticmethod
    def cap_route_body_lengths_v2(route_df: pd.DataFrame, max_body_heard_sec: float = 32.0) -> pd.DataFrame:
        rr = route_df.copy().reset_index(drop=True)
        for i in range(len(rr) - 1):
            if rr.loc[i, "B_path"] != rr.loc[i + 1, "A_path"]:
                continue
            rate_b = float(rr.loc[i].get("rate_b", 1.0))
            entry_t = float(rr.loc[i, "entry_t"])
            next_exit = float(rr.loc[i + 1, "exit_t"])
            max_body_orig_sec = float(max_body_heard_sec) * rate_b
            allowed_exit = entry_t + max_body_orig_sec
            if next_exit > allowed_exit:
                rr.loc[i + 1, "exit_t"] = allowed_exit
        return rr

    def ensure_route_render_columns_v2(self, route_df: pd.DataFrame, route_mode: str) -> pd.DataFrame:
        rr = route_df.copy().reset_index(drop=True)
        if "entry_t_v2" not in rr.columns and "entry_t" not in rr.columns:
            rr = self.refine_route_windows_v2(rr, min_body_sec=float(self.cfg["min_body_sec"]))
        elif "entry_t_v2" in rr.columns:
            rr["entry_t"] = rr["entry_t_v2"]
            rr["exit_t"] = rr["exit_t_v2"]

        if "transition_type" not in rr.columns:
            if "transition_type_v2" in rr.columns:
                rr["transition_type"] = rr["transition_type_v2"]
            else:
                rr["transition_type"] = [self.choose_transition_policy_v2(r.to_dict())[0] for _, r in rr.iterrows()]

        if "fade_sec" not in rr.columns:
            if "fade_sec_v2" in rr.columns:
                rr["fade_sec"] = rr["fade_sec_v2"]
            else:
                rr["fade_sec"] = [self.choose_transition_policy_v2(r.to_dict())[1] for _, r in rr.iterrows()]

        if "rate_a" not in rr.columns or "rate_b" not in rr.columns:
            rr = self.clamp_route_rates_v2(rr, route_mode)

        rr = self.cap_route_body_lengths_v2(rr, max_body_heard_sec=float(self.cfg["max_body_heard_sec"]))
        return rr
