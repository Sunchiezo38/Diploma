"""Beat grid analysis: BPM, downbeats, intro/outro, drops, key, sections."""
import numpy as np
import librosa
import json
from pathlib import Path
import sys

def analyze_track(audio_path):
    print(f"Analyzing: {Path(audio_path).name}")
    y, sr = librosa.load(audio_path, sr=22050, mono=True)
    duration = len(y) / sr

    # BPM + beats
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units='time')
    tempo = float(np.atleast_1d(tempo)[0])
    downbeats = beats[::4].tolist()

    # Energy curve
    hop = 512
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
    times_rms = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    rms_norm = rms / (rms.max() + 1e-8)

    # Spectral centroid
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop)[0]

    # Structural segmentation
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop)
    R = librosa.segment.recurrence_matrix(mfcc, mode='affinity', sym=True)
    bounds = librosa.segment.agglomerative(R, 8)
    bound_times = librosa.frames_to_time(bounds, sr=sr, hop_length=hop)

    # Intro/outro detection
    rms_smooth = np.convolve(rms_norm, np.ones(20)/20, mode='same')
    intro_end = duration * 0.1
    for t, e in zip(times_rms, rms_smooth):
        if e > 0.5 and t > duration * 0.02:
            intro_end = float(t); break

    outro_start = duration * 0.85
    for i in range(len(times_rms)-1, -1, -1):
        if rms_smooth[i] > 0.4:
            outro_start = float(times_rms[i]); break

    # Drop detection
    energy_diff = np.diff(rms_smooth)
    threshold = np.std(energy_diff) * 2
    drops = []
    for i in range(1, len(energy_diff)-1):
        if energy_diff[i] > threshold:
            t = float(times_rms[i])
            if intro_end < t < outro_start:
                drops.append({'time': t, 'strength': float(energy_diff[i])})
    drops.sort(key=lambda x: x['strength'], reverse=True)
    drops = sorted(drops[:5], key=lambda x: x['time'])

    # Key estimation
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = chroma.mean(axis=1)
    key_idx = int(chroma_mean.argmax())
    keys = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
    key = keys[key_idx]

    major_profile = [6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]
    minor_profile = [6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17]
    def profile_score(ch, prof, shift):
        return float(np.corrcoef(np.roll(ch, -shift), prof)[0,1])
    mode = 'major' if profile_score(chroma_mean, major_profile, key_idx) > profile_score(chroma_mean, minor_profile, key_idx) else 'minor'

    camelot_major = {'C':'8B','G':'9B','D':'10B','A':'11B','E':'12B','B':'1B','F#':'2B','C#':'3B','G#':'4B','D#':'5B','A#':'6B','F':'7B'}
    camelot_minor = {'A':'8A','E':'9A','B':'10A','F#':'11A','C#':'12A','G#':'1A','D#':'2A','A#':'3A','F':'4A','C':'5A','G':'6A','D':'7A'}
    camelot = (camelot_major if mode == 'major' else camelot_minor).get(key, '?')

    # Transition candidates
    entry_candidates = [float(b) for b in downbeats if intro_end <= b <= intro_end + 16*60/tempo][:3]
    exit_candidates = [float(b) for b in downbeats if outro_start - 8*60/tempo <= b <= outro_start][:3]

    return {
        'path': str(audio_path), 'name': Path(audio_path).stem, 'duration': float(duration),
        'bpm': tempo, 'key': key, 'mode': mode, 'camelot': camelot,
        'beats': beats.tolist(), 'downbeats': downbeats,
        'intro_end': intro_end, 'outro_start': outro_start, 'drops': drops,
        'section_bounds': bound_times.tolist(),
        'energy_curve': {'times': times_rms.tolist(), 'values': rms_norm.tolist()},
        'entry_candidates': entry_candidates, 'exit_candidates': exit_candidates,
    }

def main():
    paths = [Path(p) for p in sys.argv[1:]] if len(sys.argv) > 1 else list(Path('.').glob('outputs/renders/*.wav'))[:3]
    results = {}
    for path in paths:
        try:
            r = analyze_track(path)
            results[path.stem] = r
            print(f"  BPM: {r['bpm']:.1f} | Key: {r['key']} {r['mode']} ({r['camelot']}) | Intro: {r['intro_end']:.1f}s | Outro: {r['outro_start']:.1f}s | Drops: {len(r['drops'])}")
        except Exception as e:
            print(f"ERROR {path.name}: {e}")
    out = Path('outputs/beat_grids.json')
    out.parent.mkdir(exist_ok=True)
    with open(out, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved: {out} ({len(results)} tracks)")

if __name__ == '__main__':
    main()
