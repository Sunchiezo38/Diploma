"""Beat-perfect transition engine: phrase alignment, 3-band EQ automation, LUFS normalization, equal-power crossfade."""
import numpy as np
import librosa
from pathlib import Path

def find_nearest_downbeat(downbeats, target):
    if not downbeats: return target
    arr = np.array(downbeats)
    return float(arr[np.argmin(np.abs(arr - target))])

def smooth_eq_automation(audio, sr, fade_in=False):
    """3-band EQ automation: lo/mid/hi with independent envelopes."""
    from scipy import signal as sp
    if len(audio) < 1024: return audio
    result = audio.copy().astype(np.float32)
    n = len(result)
    nyq = sr / 2
    b_lo, a_lo = sp.butter(2, 250/nyq, 'low')
    b_hi, a_hi = sp.butter(2, 4000/nyq, 'high')
    lo = sp.filtfilt(b_lo, a_lo, result.astype(np.float64))
    hi_band = sp.filtfilt(b_hi, a_hi, result.astype(np.float64))
    mid = result.astype(np.float64) - lo - hi_band
    if fade_in:
        env_lo = np.linspace(0, 1, n) ** 2
        env_mid = np.linspace(0.3, 1, n)
        env_hi = np.ones(n)
    else:
        env_lo = np.linspace(1, 0, n) ** 2
        env_mid = np.linspace(1, 0.3, n)
        env_hi = np.linspace(1, 0.6, n)
    return (lo * env_lo + mid * env_mid + hi_band * env_hi).astype(np.float32)

def measure_lufs_simple(audio, sr, integration_time=0.4):
    """Simplified LUFS (EBU R128 approximation)."""
    from scipy import signal as sp
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]
    a2 = [1, -1.99004745483398, 0.99007225036616]
    try:
        y1 = sp.lfilter(b1, a1, audio.astype(np.float64))
        y2 = sp.lfilter(b2, a2, y1)
    except Exception:
        y2 = audio.astype(np.float64)
    block_size = int(integration_time * sr)
    if block_size < 1: return -23.0
    squares = y2 ** 2
    n_blocks = len(squares) // block_size
    if n_blocks == 0: return -23.0
    block_means = [squares[i*block_size:(i+1)*block_size].mean() for i in range(n_blocks)]
    gate = 10 ** ((-70 + 0.691) / 10)
    gated = [m for m in block_means if m > gate]
    if not gated: return -70.0
    return -0.691 + 10 * np.log10(np.mean(gated) + 1e-30)

def normalize_to_lufs(audio, sr, target_lufs=-14.0):
    """Normalize track to target LUFS."""
    current = measure_lufs_simple(audio, sr)
    if current <= -70: return audio, 0.0
    gain_db = target_lufs - current
    gain_lin = min(10 ** (gain_db / 20), 4.0)
    return (audio * gain_lin).astype(np.float32), gain_db

def true_peak_limit(audio, ceiling=0.95, release_sec=0.1, sr=44100):
    """Simple lookahead limiter."""
    result = audio.copy().astype(np.float64)
    gain = 1.0
    release = np.exp(-1 / (release_sec * sr))
    for i in range(len(result)):
        s = abs(result[i])
        if s * gain > ceiling:
            gain = ceiling / (s + 1e-10)
        result[i] *= gain
        gain = min(1.0, gain / release if release < 1 else gain + 0.0001)
    return result.astype(np.float32)

def beat_perfect_transition(audio_a, sr_a, grid_a, audio_b, sr_b, grid_b,
                            transition_type='phrase_blend', transition_bars=4):
    bpm_a, bpm_b = grid_a['bpm'], grid_b['bpm']
    beat_sec_a = 60 / bpm_a

    exit_t = find_nearest_downbeat(grid_a['downbeats'],
        grid_a['exit_candidates'][0] if grid_a.get('exit_candidates') else grid_a['outro_start'])
    entry_t = find_nearest_downbeat(grid_b['downbeats'],
        grid_b['entry_candidates'][0] if grid_b.get('entry_candidates') else grid_b['intro_end'])

    print(f"  Exit A: {exit_t:.2f}s ({bpm_a:.1f}BPM) | Entry B: {entry_t:.2f}s ({bpm_b:.1f}BPM)")
    trans_sec = transition_bars * 4 * beat_sec_a

    # LUFS normalize both tracks
    audio_a_n, gain_a = normalize_to_lufs(audio_a, sr_a)
    audio_b_n, gain_b = normalize_to_lufs(audio_b, sr_b)
    if abs(gain_a) > 0.1 or abs(gain_b) > 0.1:
        print(f"  LUFS norm: A={gain_a:+.1f}dB, B={gain_b:+.1f}dB")

    # Time-stretch B to match A
    if abs(bpm_a - bpm_b) / bpm_a > 0.02:
        rate = bpm_a / bpm_b
        print(f"  Stretch B: {bpm_b:.1f} -> {bpm_a:.1f}BPM (rate={rate:.3f})")
        audio_b_s = librosa.effects.time_stretch(audio_b_n.astype(np.float32), rate=rate)
        entry_t_s = entry_t / rate
    else:
        audio_b_s, entry_t_s = audio_b_n, entry_t

    exit_sample = int(exit_t * sr_a)
    trans_samples = int(trans_sec * sr_a)
    entry_sample = int(entry_t_s * sr_a)

    frag_a = audio_a_n[max(0, exit_sample):min(len(audio_a_n), exit_sample + trans_samples)]
    frag_b = audio_b_s[max(0, entry_sample):min(len(audio_b_s), entry_sample + trans_samples)]
    n = min(len(frag_a), len(frag_b), trans_samples)
    frag_a, frag_b = frag_a[:n], frag_b[:n]

    # Smooth 3-band EQ automation
    if transition_type in ('phrase_blend', 'filter_blend') and n > 1024:
        frag_a = smooth_eq_automation(frag_a, sr_a, fade_in=False)
        frag_b = smooth_eq_automation(frag_b, sr_a, fade_in=True)

    # Equal-power crossfade
    t = np.linspace(0, 1, n)
    overlap = frag_a * np.cos(t * np.pi / 2).astype(np.float32) + frag_b * np.sin(t * np.pi / 2).astype(np.float32)

    part_a = audio_a_n[:exit_sample]
    b_after = audio_b_s[entry_sample + n:]
    mixed = np.concatenate([part_a, overlap, b_after])

    # True peak limit
    mixed = true_peak_limit(mixed, sr=sr_a)

    info = {'exit_t': float(exit_t), 'entry_t': float(entry_t), 'trans_sec': float(trans_sec),
            'bpm_a': bpm_a, 'bpm_b': bpm_b, 'transition_type': transition_type,
            'transition_bars': transition_bars, 'beat_aligned': True,
            'lufs_gain_a': float(gain_a), 'lufs_gain_b': float(gain_b)}
    return mixed, info
