"""Beat-perfect transition engine: phrase alignment, EQ automation, equal-power crossfade."""
import numpy as np
import librosa
from pathlib import Path

def find_nearest_downbeat(downbeats, target):
    if not downbeats: return target
    arr = np.array(downbeats)
    return float(arr[np.argmin(np.abs(arr - target))])

def beat_perfect_transition(audio_a, sr_a, grid_a, audio_b, sr_b, grid_b,
                            transition_type='phrase_blend', transition_bars=4):
    bpm_a, bpm_b = grid_a['bpm'], grid_b['bpm']
    beat_sec_a = 60 / bpm_a

    # Exit/entry points
    exit_t = find_nearest_downbeat(grid_a['downbeats'],
        grid_a['exit_candidates'][0] if grid_a.get('exit_candidates') else grid_a['outro_start'])
    entry_t = find_nearest_downbeat(grid_b['downbeats'],
        grid_b['entry_candidates'][0] if grid_b.get('entry_candidates') else grid_b['intro_end'])

    print(f"  Exit A: {exit_t:.2f}s ({bpm_a:.1f}BPM) | Entry B: {entry_t:.2f}s ({bpm_b:.1f}BPM)")

    trans_sec = transition_bars * 4 * beat_sec_a

    # Time-stretch B to match A
    if abs(bpm_a - bpm_b) / bpm_a > 0.02:
        rate = bpm_a / bpm_b
        print(f"  Stretch B: {bpm_b:.1f} -> {bpm_a:.1f}BPM (rate={rate:.3f})")
        audio_b_s = librosa.effects.time_stretch(audio_b.astype(np.float32), rate=rate)
        entry_t_s = entry_t / rate
    else:
        audio_b_s, entry_t_s = audio_b, entry_t

    exit_sample = int(exit_t * sr_a)
    trans_samples = int(trans_sec * sr_a)
    entry_sample = int(entry_t_s * sr_a)

    frag_a = audio_a[max(0, exit_sample):min(len(audio_a), exit_sample + trans_samples)]
    frag_b = audio_b_s[max(0, entry_sample):min(len(audio_b_s), entry_sample + trans_samples)]
    n = min(len(frag_a), len(frag_b), trans_samples)
    frag_a, frag_b = frag_a[:n], frag_b[:n]

    # EQ automation (bass swap)
    if transition_type in ('phrase_blend', 'filter_blend') and n > 0:
        try:
            from scipy import signal as sp
            b_c, a_c = sp.butter(2, 200 / (sr_a / 2), btype='low')
            bass_a = sp.filtfilt(b_c, a_c, frag_a.astype(np.float64))
            bass_b = sp.filtfilt(b_c, a_c, frag_b.astype(np.float64))
            env_out = np.linspace(1, 0, n)
            env_in = np.linspace(0, 1, n)
            frag_a = (frag_a - bass_a * (1 - env_out)).astype(np.float32)
            frag_b = (frag_b - bass_b * (1 - env_in)).astype(np.float32)
        except Exception:
            pass

    # Equal-power crossfade
    t = np.linspace(0, 1, n)
    fade_out, fade_in = np.cos(t * np.pi / 2).astype(np.float32), np.sin(t * np.pi / 2).astype(np.float32)
    overlap = frag_a * fade_out + frag_b * fade_in

    part_a = audio_a[:exit_sample]
    b_after = audio_b_s[entry_sample + n:]
    mixed = np.concatenate([part_a, overlap, b_after])

    info = {'exit_t': exit_t, 'entry_t': entry_t, 'trans_sec': trans_sec,
            'bpm_a': bpm_a, 'bpm_b': bpm_b, 'transition_type': transition_type,
            'transition_bars': transition_bars, 'beat_aligned': True}
    return mixed, info
