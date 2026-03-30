"""Transition quality metrics: loudness jump, spectral continuity, bass conflict."""
import numpy as np
import librosa

def measure_transition_quality(audio_mix, sr, trans_start_t, trans_end_t):
    ts, te = int(trans_start_t * sr), int(trans_end_t * sr)
    w = sr * 4
    before = audio_mix[max(0, ts - w):ts]
    during = audio_mix[ts:te]
    after = audio_mix[te:min(len(audio_mix), te + w)]

    rms_b = np.sqrt(np.mean(before**2)) + 1e-8
    rms_d = np.sqrt(np.mean(during**2)) + 1e-8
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
            bass = sp.filtfilt(b_c, a_c, during)
            bass_ratio = np.sqrt(np.mean(bass**2)) / (np.sqrt(np.mean(during**2)) + 1e-8)
            bass_conflict = max(0, bass_ratio - 0.3) * 3
        except Exception:
            pass

    # Abruptness
    abruptness = 0
    if len(during) > 100:
        step = len(during) // 20
        rms_c = [np.sqrt(np.mean(during[i:i + step]**2)) for i in range(0, len(during) - step, step)]
        if len(rms_c) > 1:
            abruptness = float(np.std(np.diff(rms_c)))

    quality = (max(0, 1 - loudness_jump / 6) * 0.3 + spectral_continuity * 0.3 +
               max(0, 1 - bass_conflict) * 0.2 + max(0, 1 - abruptness * 10) * 0.2)

    return {'quality': float(quality), 'loudness_jump_db': float(loudness_jump),
            'spectral_continuity': float(spectral_continuity), 'bass_conflict': float(bass_conflict),
            'abruptness': float(abruptness)}
