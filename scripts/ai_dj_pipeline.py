"""Full AI DJ pipeline: analyze → route → beat-perfect render → quality report."""
import numpy as np
import soundfile as sf
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from build_beat_grid import analyze_track
from beat_perfect_render import beat_perfect_transition, find_nearest_downbeat
from transition_metrics import measure_transition_quality

def select_transition_type(grid_a, grid_b):
    bpm_diff = abs(grid_a['bpm'] - grid_b['bpm'])
    energy_a = np.mean(grid_a['energy_curve']['values'])
    energy_b = np.mean(grid_b['energy_curve']['values'])
    energy_jump = abs(energy_a - energy_b)
    has_entry = len(grid_b.get('entry_candidates', [])) > 0
    has_exit = len(grid_a.get('exit_candidates', [])) > 0

    if bpm_diff < 3 and has_entry and has_exit: return 'phrase_blend', 8
    elif bpm_diff < 10 and energy_jump < 0.3: return 'filter_blend', 4
    elif bpm_diff < 20: return 'simple_crossfade', 2
    else: return 'simple_crossfade', 1

def run_pipeline(track_paths, output_path, seed=54):
    print("=" * 50)
    print(f"AI DJ PIPELINE | Tracks: {len(track_paths)} | Seed: {seed}")
    print("=" * 50)

    grids, audios, srs = {}, {}, {}
    for path in track_paths:
        name = Path(path).stem
        print(f"\n[ANALYZE] {name}")
        grids[name] = analyze_track(path)
        audio, sr = sf.read(path)
        if audio.ndim > 1: audio = audio.mean(axis=1)
        audios[name] = audio.astype(np.float32)
        srs[name] = sr

    names = [Path(p).stem for p in track_paths]

    print("\n" + "=" * 50 + "\nRENDERING TRANSITIONS\n" + "=" * 50)

    mix_parts = []
    report = []
    first = names[0]
    fg = grids[first]
    exit_t = find_nearest_downbeat(fg['downbeats'],
        fg['exit_candidates'][0] if fg.get('exit_candidates') else fg['outro_start'])
    mix_parts.append(audios[first][:int(exit_t * srs[first])])

    for i in range(len(names) - 1):
        na, nb = names[i], names[i + 1]
        print(f"\n[TRANSITION {i + 1}] {na} -> {nb}")
        ga, gb = grids[na], grids[nb]
        tt, bars = select_transition_type(ga, gb)
        print(f"  Type: {tt}, {bars} bars")
        try:
            mixed, info = beat_perfect_transition(audios[na], srs[na], ga, audios[nb], srs[nb], gb,
                                                   transition_type=tt, transition_bars=bars)
            metrics = measure_transition_quality(mixed, srs[na], info['exit_t'], info['exit_t'] + info['trans_sec'])
            print(f"  Quality: {metrics['quality']:.3f} | LJ: {metrics['loudness_jump_db']:.1f}dB")
            mix_parts.append(mixed[int(info['exit_t'] * srs[na]):])
            report.append({'from': na, 'to': nb, 'type': tt, 'bars': bars, 'info': info, 'metrics': metrics})
        except Exception as e:
            print(f"  ERROR: {e}")
            mix_parts.append(audios[nb])

    final = np.concatenate(mix_parts)
    peak = np.abs(final).max()
    if peak > 0: final = final / peak * 0.95
    sf.write(output_path, final, srs[names[0]], subtype='PCM_16')

    avg_q = np.mean([t['metrics']['quality'] for t in report]) if report else 0
    print(f"\n{'=' * 50}\nAVG QUALITY: {avg_q:.3f}\nSaved: {output_path} ({len(final) / srs[names[0]]:.1f}s)\n{'=' * 50}")

    rp = Path(output_path).with_suffix('.json')
    with open(rp, 'w') as f:
        json.dump({'tracks': names, 'avg_quality': float(avg_q), 'seed': seed,
                   'transitions': [{k: v for k, v in t.items()} for t in report]}, f, indent=2, default=str)
    return avg_q

if __name__ == '__main__':
    wavs = sorted(Path('outputs/renders').glob('*.wav'))[:4] if Path('outputs/renders').exists() else []
    if sys.argv[1:]: wavs = [Path(p) for p in sys.argv[1:]]
    if not wavs:
        print("No WAV files found. Pass paths as arguments.")
        sys.exit(1)
    run_pipeline([str(w) for w in wavs], 'outputs/renders/ai_dj_beat_perfect.wav')
