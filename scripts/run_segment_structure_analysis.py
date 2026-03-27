"""
run_segment_structure_analysis.py
==================================
Structural analysis of ALL tracks in E:\\Диплом\\data\\self_made\\

For each track computes:
  - duration_sec
  - intro_end_sec   : first moment where RMS > 60% median
  - drop_sec        : moment of maximum onset_strength
  - outro_start_sec : last zone where RMS drops < 60% median
  - peak_energy_sec : moment of maximum RMS
  - energy_profile  : rising / falling / stable / dynamic
  - chorus_count    : number of zones with RMS > 80% max (min 4s each)
  - avg_rms, max_rms
  - dynamic_range_db: 20*log10(max_rms / (avg_rms + 1e-9))
  - genre_folder    : parent folder name

Outputs:
  outputs/tables/track_structure_map.csv     — all tracks
  outputs/tables/track_structure_top20.csv   — top-20 by dynamic_range_db
  reports/track_structure_report.md
"""

import os, sys, time, logging, pathlib, warnings
import numpy as np
import pandas as pd
import librosa

warnings.filterwarnings("ignore")

# ─── paths ───────────────────────────────────────────────────────────────────
ROOT       = pathlib.Path(r"E:\Диплом_Claude")
AUDIO_ROOT = pathlib.Path(r"E:\Диплом\data\self_made")

OUT_DIR    = ROOT / "outputs" / "tables"
REP_DIR    = ROOT / "reports"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REP_DIR.mkdir(parents=True, exist_ok=True)

OUT_CSV     = OUT_DIR / "track_structure_map.csv"
TOP20_CSV   = OUT_DIR / "track_structure_top20.csv"
REPORT_MD   = REP_DIR / "track_structure_report.md"
LOG_FILE    = REP_DIR / "track_structure_runtime_log.md"

# ─── librosa settings ────────────────────────────────────────────────────────
SR          = 22050          # librosa default, good for onset/RMS
HOP_LENGTH  = 512
FRAME_SEC   = HOP_LENGTH / SR   # ~0.023s per frame

RMS_INTRO_THRESH    = 0.60   # fraction of median
RMS_OUTRO_THRESH    = 0.60
RMS_CHORUS_THRESH   = 0.80
CHORUS_MIN_DUR_SEC  = 4.0
LAST_ZONE_FRAC      = 0.20   # outro search in last 20%

# ─── logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

runtime_lines: list = []

def rlog(msg: str):
    log.info(msg)
    runtime_lines.append(msg)


# ─── helpers ─────────────────────────────────────────────────────────────────

def frames_to_sec(frames) -> float:
    return float(frames) * FRAME_SEC


def compute_rms_frames(y: np.ndarray) -> np.ndarray:
    """Per-frame RMS energy array."""
    frame_len = HOP_LENGTH * 2
    rms = librosa.feature.rms(y=y, frame_length=frame_len, hop_length=HOP_LENGTH)[0]
    return rms


def find_intro_end(rms: np.ndarray, sr_frames: float) -> float:
    """First frame where RMS > 60% of median, after frame 5."""
    med = float(np.median(rms))
    thresh = RMS_INTRO_THRESH * med
    candidates = np.where(rms > thresh)[0]
    if len(candidates) == 0:
        return 0.0
    first = candidates[candidates > 5]
    if len(first) == 0:
        return 0.0
    return frames_to_sec(first[0])


def find_outro_start(rms: np.ndarray, duration_sec: float) -> float:
    """Last region where RMS drops below 60% median, within last 20% of track."""
    n = len(rms)
    start_frame = int(n * (1.0 - LAST_ZONE_FRAC))
    med = float(np.median(rms))
    thresh = RMS_OUTRO_THRESH * med
    tail = rms[start_frame:]
    low = np.where(tail < thresh)[0]
    if len(low) == 0:
        return duration_sec * 0.85  # fallback: last 15%
    outro_frame = start_frame + low[0]
    return frames_to_sec(outro_frame)


def count_chorus_zones(rms: np.ndarray, duration_sec: float) -> int:
    """Number of contiguous zones where RMS > 80% max, each >= 4s."""
    thresh = RMS_CHORUS_THRESH * float(rms.max())
    above = (rms > thresh).astype(int)
    min_frames = int(CHORUS_MIN_DUR_SEC / FRAME_SEC)

    zones = 0
    in_zone = False
    zone_len = 0
    for v in above:
        if v:
            in_zone = True
            zone_len += 1
        else:
            if in_zone and zone_len >= min_frames:
                zones += 1
            in_zone = False
            zone_len = 0
    if in_zone and zone_len >= min_frames:
        zones += 1
    return zones


def energy_profile(rms: np.ndarray) -> str:
    """Classify energy shape: rising/falling/stable/dynamic."""
    n = len(rms)
    if n < 10:
        return "stable"
    third = n // 3
    e1 = float(rms[:third].mean())
    e2 = float(rms[third:2*third].mean())
    e3 = float(rms[2*third:].mean())
    spread = float(rms.std()) / (float(rms.mean()) + 1e-9)

    if spread > 0.5:
        return "dynamic"
    if e3 > e1 * 1.2:
        return "rising"
    if e1 > e3 * 1.2:
        return "falling"
    return "stable"


def analyze_track(path: pathlib.Path) -> dict:
    """Full structural analysis of one audio file. Returns dict or raises."""
    genre_folder = path.parent.name

    y, sr = librosa.load(str(path), sr=SR, mono=True)
    duration_sec = float(len(y)) / sr

    # RMS
    rms = compute_rms_frames(y)
    avg_rms = float(rms.mean())
    max_rms = float(rms.max())
    dyn_db  = 20.0 * np.log10(max_rms / (avg_rms + 1e-9))

    # Onset strength → drop_sec
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP_LENGTH)
    drop_frame = int(np.argmax(onset_env))
    drop_sec   = frames_to_sec(drop_frame)

    # Peak energy
    peak_frame    = int(np.argmax(rms))
    peak_energy_sec = frames_to_sec(peak_frame)

    # Intro end
    intro_end_sec = find_intro_end(rms, FRAME_SEC)

    # Outro start
    outro_start_sec = find_outro_start(rms, duration_sec)

    # Chorus count
    chorus_count = count_chorus_zones(rms, duration_sec)

    # Energy profile
    eprofile = energy_profile(rms)

    return {
        "filename"        : path.name,
        "genre_folder"    : genre_folder,
        "duration_sec"    : round(duration_sec, 2),
        "intro_end_sec"   : round(intro_end_sec, 2),
        "drop_sec"        : round(drop_sec, 2),
        "outro_start_sec" : round(outro_start_sec, 2),
        "peak_energy_sec" : round(peak_energy_sec, 2),
        "energy_profile"  : eprofile,
        "chorus_count"    : chorus_count,
        "avg_rms"         : round(avg_rms, 6),
        "max_rms"         : round(max_rms, 6),
        "dynamic_range_db": round(float(dyn_db), 2),
        "path"            : str(path),
    }


# ─── main ────────────────────────────────────────────────────────────────────

def main():
    t0 = time.time()
    rlog("=" * 60)
    rlog("track_structure_analysis — START")
    rlog(f"  scan root : {AUDIO_ROOT}")
    rlog("=" * 60)

    # Collect all audio files
    all_files = sorted(
        list(AUDIO_ROOT.glob("**/*.mp3")) +
        list(AUDIO_ROOT.glob("**/*.wav"))
    )
    n_total = len(all_files)
    rlog(f"Found {n_total} audio files")

    results   = []
    errors    = []
    n_ok      = 0

    for idx, fpath in enumerate(all_files, 1):
        try:
            row = analyze_track(fpath)
            results.append(row)
            n_ok += 1
            if idx % 10 == 0 or idx == n_total:
                elapsed = time.time() - t0
                rlog(f"  [{idx}/{n_total}] {fpath.name[:50]:<50}  "
                     f"dr={row['dynamic_range_db']:5.1f}dB  "
                     f"elapsed={elapsed:.0f}s")
        except Exception as exc:
            errors.append({"path": str(fpath), "error": str(exc)})
            if idx % 10 == 0 or idx == n_total:
                rlog(f"  [{idx}/{n_total}] ERROR {fpath.name[:50]} — {exc}")

    # Save full CSV
    df = pd.DataFrame(results)
    df.sort_values("dynamic_range_db", ascending=False, inplace=True)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    rlog(f"\nSaved: {OUT_CSV}  ({len(df)} rows)")

    # Top-20
    top20 = df.head(20)[["filename", "genre_folder", "duration_sec",
                          "dynamic_range_db", "energy_profile", "chorus_count",
                          "intro_end_sec", "drop_sec", "outro_start_sec"]]
    top20.to_csv(TOP20_CSV, index=False, encoding="utf-8-sig")
    rlog(f"Saved: {TOP20_CSV}  (top-20 by dynamic_range_db)")

    elapsed_total = time.time() - t0

    # ── Report ────────────────────────────────────────────────────────────────
    genre_dist = df["genre_folder"].value_counts().to_dict()
    top3 = df.head(3)[["filename", "genre_folder", "dynamic_range_db",
                        "energy_profile"]].to_dict("records")

    profile_dist = df["energy_profile"].value_counts().to_dict()
    chorus_mean  = round(df["chorus_count"].mean(), 2)
    dr_mean      = round(df["dynamic_range_db"].mean(), 2)
    dr_max       = round(df["dynamic_range_db"].max(), 2)

    with open(REPORT_MD, "w", encoding="utf-8") as f:
        f.write("# Track Structure Analysis Report\n\n")
        f.write(f"**Дата:** 2026-03-28\n")
        f.write(f"**Корпус:** {AUDIO_ROOT}\n\n")
        f.write("---\n\n")

        f.write("## Статистика корпуса\n\n")
        f.write(f"| метрика | значение |\n|---|---|\n")
        f.write(f"| Всего файлов найдено | {n_total} |\n")
        f.write(f"| Успешно проанализировано | {n_ok} |\n")
        f.write(f"| Ошибок | {len(errors)} |\n")
        f.write(f"| Среднее dynamic_range_db | {dr_mean} |\n")
        f.write(f"| Макс dynamic_range_db | {dr_max} |\n")
        f.write(f"| Среднее chorus_count | {chorus_mean} |\n")
        f.write(f"| Время анализа | {elapsed_total:.0f}s |\n\n")

        f.write("## Распределение по genre_folder\n\n")
        f.write("| жанр | треков |\n|---|---|\n")
        for g, c in sorted(genre_dist.items(), key=lambda x: -x[1]):
            f.write(f"| {g} | {c} |\n")
        f.write("\n")

        f.write("## Распределение energy_profile\n\n")
        f.write("| профиль | треков |\n|---|---|\n")
        for p, c in sorted(profile_dist.items(), key=lambda x: -x[1]):
            f.write(f"| {p} | {c} |\n")
        f.write("\n")

        f.write("## Топ-3 по dynamic_range_db\n\n")
        f.write("| # | filename | genre | dynamic_range_db | energy_profile |\n")
        f.write("|---|----------|-------|-----------------|----------------|\n")
        for i, r in enumerate(top3, 1):
            f.write(f"| {i} | {r['filename']} | {r['genre_folder']} "
                    f"| {r['dynamic_range_db']} | {r['energy_profile']} |\n")
        f.write("\n")

        f.write("## Топ-20 по dynamic_range_db\n\n")
        f.write("| filename | genre | duration | dr_db | profile | chorus |\n")
        f.write("|----------|-------|----------|-------|---------|--------|\n")
        for _, row in top20.iterrows():
            f.write(f"| {row.filename} | {row.genre_folder} "
                    f"| {row.duration_sec:.0f}s | {row.dynamic_range_db:.1f} "
                    f"| {row.energy_profile} | {int(row.chorus_count)} |\n")
        f.write("\n")

        if errors:
            f.write("## Ошибки\n\n")
            for e in errors:
                f.write(f"- `{pathlib.Path(e['path']).name}`: {e['error']}\n")
            f.write("\n")

        f.write("---\n\n*Сгенерировано автоматически.*\n")

    rlog(f"\nReport: {REPORT_MD}")

    # ── Runtime log ──────────────────────────────────────────────────────────
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        f.write("# track_structure runtime log\n\n")
        f.write(f"**elapsed:** {elapsed_total:.0f}s\n\n")
        f.write("```\n")
        f.write("\n".join(runtime_lines))
        f.write("\n```\n")

    rlog("=" * 60)
    rlog(f"DONE  total={n_total}  ok={n_ok}  err={len(errors)}  "
         f"elapsed={elapsed_total:.0f}s")
    rlog("=" * 60)


if __name__ == "__main__":
    main()
