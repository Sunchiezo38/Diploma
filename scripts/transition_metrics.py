"""Transition quality metrics: loudness, spectral, bass, beat alignment, energy continuity."""
import numpy as np
import librosa

def measure_beat_alignment(exit_t, bpm, tolerance_ms=50):
    """How precisely the transition lands on a downbeat. Returns 0-1."""
    beat_sec = 60 / bpm
    remainder = exit_t % beat_sec
    error = min(remainder, beat_sec - remainder)
    error_ms = error * 1000
    return float(max(0, 1 - error_ms / tolerance_ms))

def measure_energy_continuity(audio_mix, sr, trans_start_t, trans_end_t, window_sec=4.0):
    """How smoothly energy changes through the transition. Returns 0-1."""
    hop = 512
    rms = librosa.feature.rms(y=audio_mix.astype(np.float32), frame_length=2048, hop_length=hop)[0]
    times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    mask = (times > trans_start_t - window_sec) & (times < trans_end_t + window_sec)
    rms_w = rms[mask]
    if len(rms_w) < 4: return 0.5
    rms_norm = rms_w / (rms_w.mean() + 1e-8)
    return float(max(0, 1 - rms_norm.std() * 2))

def measure_transition_quality(audio_mix, sr, trans_start_t, trans_end_t, bpm=120):
    ts, te = int(trans_start_t * sr), int(trans_end_t * sr)
    w = sr * 4
    before = audio_mix[max(0, ts - w):ts]
    during = audio_mix[ts:te]
    after = audio_mix[te:min(len(audio_mix), te + w)]

    rms_b = np.sqrt(np.mean(before**2)) + 1e-8
    rms_a = np.sqrt(np.mean(after**2)) + 1e-8
    loudness_jump = abs(20 * np.log10(rms_a) - 20 * np.log10(rms_b))

    # Spectral continuity
    hop = 512
    if len(during) > hop:
        spec = np.abs(librosa.stft(during.astype(np.float32), hop_length=hop))
        spectral_continuity = 1 / (1 + np.mean(np.abs(np.diff(spec, axis=1))))
    else:
        spectral_continuity = 0.5

    # Bass conflict
    bass_conflict = 0
    if len(during) > 1024:
        try:
            from scipy import signal as sp
            b_c, a_c = sp.butter(2, 200 / (sr / 2), btype='low')
            bass = sp.filtfilt(b_c, a_c, during.astype(np.float64))
            bass_ratio = np.sqrt(np.mean(bass**2)) / (np.sqrt(np.mean(during**2)) + 1e-8)
            bass_conflict = max(0, bass_ratio - 0.3) * 3
        except Exception:
            pass

    # Abruptness
    abruptness = 0
    if len(during) > 100:
        step = len(during) // 20
        rms_c = [np.sqrt(np.mean(during[i:i+step]**2)) for i in range(0, len(during)-step, step)]
        if len(rms_c) > 1:
            abruptness = float(np.std(np.diff(rms_c)))

    # Beat alignment
    beat_align = measure_beat_alignment(trans_start_t, bpm)

    # Energy continuity
    energy_cont = measure_energy_continuity(audio_mix, sr, trans_start_t, trans_end_t)

    # Combined quality (6 components)
    quality = (
        max(0, 1 - loudness_jump / 6) * 0.20 +
        spectral_continuity * 0.20 +
        max(0, 1 - bass_conflict) * 0.15 +
        max(0, 1 - abruptness * 10) * 0.15 +
        beat_align * 0.15 +
        energy_cont * 0.15
    )

    return {
        'quality': float(quality),
        'loudness_jump_db': float(loudness_jump),
        'spectral_continuity': float(spectral_continuity),
        'bass_conflict': float(bass_conflict),
        'abruptness': float(abruptness),
        'beat_alignment': float(beat_align),
        'energy_continuity': float(energy_cont),
    }
