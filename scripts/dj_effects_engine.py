"""
dj_effects_engine.py
====================
DJ sound effects generator — 5 effect types, numpy/scipy only.

Effects:
  riser(duration_sec, sr)             → sweep 200→2000 Hz, exponential amplitude
  impact(duration_sec, sr)            → sub-bass punch + noise attack
  whoosh(duration_sec, sr)            → bandpass noise, gaussian amplitude
  drum_roll(duration_sec, sr, bpm)    → 16th-note crescendo hits
  vinyl_scratch(duration_sec, sr)     → FM pitch-shift tuда-обратно

Routing:
  choose_effect(energy_jump, score2, bpm_diff, style) → str | None
  apply_effect_to_transition(a_seg, b_seg, effect_type, sr, position) → (a, b)

All effects return shape (2, N) float32, normalised to [-1, 1].
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import numpy as np

try:
    from scipy.signal import butter, sosfilt
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

_ROOT = Path(__file__).resolve().parent.parent
SR_DEFAULT = 44100


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _stereo(mono: np.ndarray) -> np.ndarray:
    s = mono.astype(np.float32)
    return np.stack([s, s])


def _norm(sig: np.ndarray, target: float = 0.80) -> np.ndarray:
    peak = float(np.max(np.abs(sig))) + 1e-9
    return (sig * (target / peak)).astype(np.float32)


def _lpf(sig: np.ndarray, cutoff_hz: float, sr: int, order: int = 4) -> np.ndarray:
    if not SCIPY_OK or cutoff_hz >= sr / 2 - 1:
        return sig
    fc = float(np.clip(cutoff_hz / (sr / 2.0), 1e-4, 0.9999))
    sos = butter(order, fc, btype="low", output="sos")
    return sosfilt(sos, sig.astype(np.float64)).astype(np.float32)


def _hpf(sig: np.ndarray, cutoff_hz: float, sr: int, order: int = 2) -> np.ndarray:
    if not SCIPY_OK or cutoff_hz <= 1:
        return sig
    fc = float(np.clip(cutoff_hz / (sr / 2.0), 1e-4, 0.9999))
    sos = butter(order, fc, btype="high", output="sos")
    return sosfilt(sos, sig.astype(np.float64)).astype(np.float32)


def _bpf(sig: np.ndarray, lo: float, hi: float, sr: int) -> np.ndarray:
    if not SCIPY_OK:
        return sig
    lo_fc = float(np.clip(lo / (sr / 2.0), 1e-4, 0.9999))
    hi_fc = float(np.clip(hi / (sr / 2.0), 1e-4, 0.9999))
    if lo_fc >= hi_fc:
        return sig
    sos = butter(3, [lo_fc, hi_fc], btype="band", output="sos")
    return sosfilt(sos, sig.astype(np.float64)).astype(np.float32)


# ---------------------------------------------------------------------------
# Effect 1: riser
# ---------------------------------------------------------------------------
def riser(duration_sec: float = 2.0, sr: int = SR_DEFAULT) -> np.ndarray:
    """Logarithmic sine sweep 200→2000 Hz, exponential amplitude rise.
    Returns shape (2, N) float32."""
    N = int(round(duration_sec * sr))
    t = np.linspace(0.0, duration_sec, N, dtype=np.float64)

    # Log sweep: f(t) = f0 * (f1/f0)^(t/T)
    f0, f1 = 200.0, 2000.0
    k = np.log(f1 / f0) / duration_sec
    phase = 2.0 * np.pi * f0 / k * (np.exp(k * t) - 1.0)
    sweep = np.sin(phase).astype(np.float32)

    # Exponential amplitude: 0 → 1
    amp = (np.exp(3.0 * t / duration_sec) - 1.0) / (np.e ** 3.0 - 1.0)
    amp = amp.astype(np.float32)

    signal = sweep * amp

    # LPF to remove aliasing artifacts
    signal = _lpf(signal, 2200.0, sr, order=4)
    return _stereo(_norm(signal, 0.75))


# ---------------------------------------------------------------------------
# Effect 2: impact
# ---------------------------------------------------------------------------
def impact(duration_sec: float = 0.5, sr: int = SR_DEFAULT) -> np.ndarray:
    """Sub-bass punch: 60 Hz sine × exp(-t*8) + attack noise × exp(-t*20).
    Returns shape (2, N) float32."""
    N = int(round(duration_sec * sr))
    t = np.linspace(0.0, duration_sec, N, dtype=np.float32)

    sub   = np.sin(2.0 * np.pi * 60.0 * t) * np.exp(-t * 8.0)
    noise = np.random.default_rng(0).standard_normal(N).astype(np.float32)
    attack = noise * np.exp(-t * 20.0)

    signal = sub * 0.75 + attack * 0.25
    return _stereo(_norm(signal, 0.85))


# ---------------------------------------------------------------------------
# Effect 3: whoosh
# ---------------------------------------------------------------------------
def whoosh(duration_sec: float = 0.8, sr: int = SR_DEFAULT) -> np.ndarray:
    """Bandpass noise with gaussian amplitude envelope (300–3000 Hz).
    Returns shape (2, N) float32."""
    N = int(round(duration_sec * sr))
    t = np.linspace(0.0, duration_sec, N, dtype=np.float32)

    # Gaussian bell
    center = duration_sec * 0.45
    sigma  = duration_sec * 0.22
    amp    = np.exp(-0.5 * ((t - center) / sigma) ** 2)

    rng   = np.random.default_rng(1)
    noise = rng.standard_normal(N).astype(np.float32)

    signal = _bpf(noise, 300.0, 3000.0, sr) * amp
    return _stereo(_norm(signal, 0.70))


# ---------------------------------------------------------------------------
# Effect 4: drum_roll
# ---------------------------------------------------------------------------
def drum_roll(duration_sec: float = 1.5, sr: int = SR_DEFAULT,
              bpm: float = 128.0) -> np.ndarray:
    """16th-note crescendo roll. Each hit: mini 80 Hz impact with exp decay.
    Returns shape (2, N) float32."""
    N        = int(round(duration_sec * sr))
    interval = 60.0 / bpm / 4.0          # 16th note in seconds
    n_hits   = max(1, int(duration_sec / interval))
    signal   = np.zeros(N, dtype=np.float32)

    hit_dur  = min(0.06, interval * 0.8)
    hit_N    = int(round(hit_dur * sr))

    for k in range(n_hits):
        t_hit  = k * interval
        start  = int(round(t_hit * sr))
        if start >= N or hit_N <= 0:
            break
        amp = 0.25 + 0.75 * (k / max(n_hits - 1, 1))   # crescendo

        end = min(start + hit_N, N)
        n   = end - start
        th  = np.linspace(0.0, hit_dur, n, dtype=np.float32)
        hit = (np.sin(2.0 * np.pi * 80.0 * th) * np.exp(-th * 45.0) * amp).astype(np.float32)
        signal[start:end] += hit[:n]

    return _stereo(_norm(signal, 0.80))


# ---------------------------------------------------------------------------
# Effect 5: vinyl_scratch
# ---------------------------------------------------------------------------
def vinyl_scratch(duration_sec: float = 0.3, sr: int = SR_DEFAULT) -> np.ndarray:
    """FM pitch modulation: freq 0.5→2.0→0.5 × 800 Hz base, with noise texture.
    Returns shape (2, N) float32."""
    N = int(round(duration_sec * sr))
    t = np.linspace(0.0, 1.0, N, dtype=np.float64)   # normalised 0→1

    base_freq = 800.0
    # Freq modulation envelope: 0.5 → 2.0 → 0.5
    freq_mod  = 0.5 + 1.5 * np.sin(np.pi * t)
    freq      = base_freq * freq_mod
    phase     = 2.0 * np.pi * np.cumsum(freq) / sr
    signal    = np.sin(phase).astype(np.float32)

    rng   = np.random.default_rng(2)
    noise = rng.standard_normal(N).astype(np.float32) * 0.12
    signal = signal + noise

    # Smooth on/off envelope
    ramp = N // 8
    env  = np.ones(N, dtype=np.float32)
    env[:ramp] = np.linspace(0.0, 1.0, ramp)
    env[-ramp:] = np.linspace(1.0, 0.0, ramp)
    signal = signal * env

    return _stereo(_norm(signal, 0.60))


# ---------------------------------------------------------------------------
# Effect factory
# ---------------------------------------------------------------------------
_EFFECT_FACTORY = {
    "riser":         riser,
    "impact":        impact,
    "whoosh":        whoosh,
    "drum_roll":     drum_roll,
    "vinyl_scratch": vinyl_scratch,
}


def generate_effect(name: str, sr: int = SR_DEFAULT, **kwargs) -> np.ndarray:
    """Generate effect by name. Returns (2, N) float32."""
    if name not in _EFFECT_FACTORY:
        raise ValueError(f"Unknown effect: {name!r}. Available: {list(_EFFECT_FACTORY)}")
    return _EFFECT_FACTORY[name](sr=sr, **kwargs)


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------
def choose_effect(energy_jump: float, score2: float,
                  bpm_diff: float, style: str,
                  step_index: int = 0) -> Optional[str]:
    """Select best effect for a transition. Returns effect name or None.

    Priority order:
      1. energy_jump > 0.10 AND style != filter_fade  => impact
      2. score2 >= 1.20 AND bpm_diff < 8              => riser
      3. style == filter_fade                          => whoosh
      4. bpm_diff > 10                                 => drum_roll
      5. step_index % 3 == 0 (every 3rd step)         => vinyl_scratch
    """
    if energy_jump > 0.10 and style != "filter_fade":
        return "impact"
    if score2 >= 1.20 and bpm_diff < 8.0:
        return "riser"
    if style == "filter_fade":
        return "whoosh"
    if bpm_diff > 10.0:
        return "drum_roll"
    if step_index % 3 == 0:
        return "vinyl_scratch"
    return None


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
def apply_effect_to_transition(
    a_seg: np.ndarray,
    b_seg: np.ndarray,
    effect_type: str,
    sr: int,
    position: str = "between",
    mix_level: float = 0.35,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Mix or insert an effect around a crossfade.

    position:
      "end_of_a"   — mix into last N samples of a_seg (e.g. riser, drum_roll)
      "start_of_b" — mix into first N samples of b_seg (e.g. impact)
      "between"    — mix into tail of a AND head of b at half level (e.g. whoosh)

    Returns (a_seg_modified, b_seg_modified), same shapes as inputs.
    """
    # Generate effect
    dur_map = {
        "riser":         2.0,
        "impact":        0.5,
        "whoosh":        0.8,
        "drum_roll":     1.5,
        "vinyl_scratch": 0.3,
    }
    dur = dur_map.get(effect_type, 1.0)
    # For riser, cap to length of a_seg
    if effect_type == "riser":
        dur = min(dur, a_seg.shape[1] / sr)

    eff = generate_effect(effect_type, sr=sr, **_effect_kwargs(effect_type, sr))

    if position == "end_of_a":
        n_eff = eff.shape[1]
        n_a   = a_seg.shape[1]
        n_mix = min(n_eff, n_a)
        a_mod = a_seg.copy()
        a_mod[:, n_a - n_mix:] += eff[:, :n_mix] * mix_level
        np.clip(a_mod, -1.0, 1.0, out=a_mod)
        return a_mod.astype(np.float32), b_seg

    elif position == "start_of_b":
        n_eff = eff.shape[1]
        n_b   = b_seg.shape[1]
        n_mix = min(n_eff, n_b)
        b_mod = b_seg.copy()
        b_mod[:, :n_mix] += eff[:, :n_mix] * mix_level
        np.clip(b_mod, -1.0, 1.0, out=b_mod)
        return a_seg, b_mod.astype(np.float32)

    elif position == "between":
        # Mix into both tail of a and head of b (50% level each)
        n_eff  = eff.shape[1]
        half   = mix_level * 0.6

        n_a   = a_seg.shape[1]
        n_mix_a = min(n_eff, n_a)
        a_mod = a_seg.copy()
        a_mod[:, n_a - n_mix_a:] += eff[:, :n_mix_a] * half
        np.clip(a_mod, -1.0, 1.0, out=a_mod)

        n_b   = b_seg.shape[1]
        n_mix_b = min(n_eff, n_b)
        b_mod = b_seg.copy()
        b_mod[:, :n_mix_b] += eff[:, :n_mix_b] * half
        np.clip(b_mod, -1.0, 1.0, out=b_mod)

        return a_mod.astype(np.float32), b_mod.astype(np.float32)

    # Fallback: no modification
    return a_seg, b_seg


def _effect_kwargs(name: str, sr: int) -> dict:
    """Extra kwargs for generate_effect (beyond sr)."""
    return {}   # all effects use defaults


# Default position per effect type
EFFECT_POSITION_MAP: dict[str, str] = {
    "riser":         "end_of_a",
    "impact":        "start_of_b",
    "whoosh":        "between",
    "drum_roll":     "end_of_a",
    "vinyl_scratch": "between",
}


# ---------------------------------------------------------------------------
# Schroeder Reverb
# ---------------------------------------------------------------------------
# Delay values tuned for 44100 Hz (classic Schroeder 1962 ratios)
_COMB_DELAYS    = [1557, 1617, 1491, 1422]   # samples
_ALLPASS_DELAYS = [225,  556]                 # samples
_ALLPASS_G      = 0.5

REVERB_PRESETS: dict = {
    "light":  {"room_size": 0.50, "wet": 0.20},
    "medium": {"room_size": 0.70, "wet": 0.30},
    "heavy":  {"room_size": 0.85, "wet": 0.45},
}


def _comb_filter(x: np.ndarray, delay: int, feedback: float) -> np.ndarray:
    """
    Feedback comb filter: y[n] = x[n] + feedback * y[n - delay]
    Processes block-by-block (size=delay) for vectorised numpy execution.
    """
    N = len(x)
    y = x.copy().astype(np.float64)
    for start in range(delay, N, delay):
        end  = min(start + delay, N)
        n    = end - start
        y[start:end] += feedback * y[start - delay : start - delay + n]
    return y


def _allpass_filter(x: np.ndarray, delay: int, g: float = 0.5) -> np.ndarray:
    """
    Schroeder allpass: y[n] = -g*x[n] + x[n-delay] + g*y[n-delay]
    First block (n < delay): x[n-delay] = 0, y[n-delay] = 0  =>  y[0:D] = -g*x[0:D]
    """
    N   = len(x)
    x64 = x.astype(np.float64)
    y   = np.zeros(N, dtype=np.float64)

    end0      = min(delay, N)
    y[0:end0] = -g * x64[0:end0]

    for start in range(delay, N, delay):
        end = min(start + delay, N)
        n   = end - start
        y[start:end] = (
            -g * x64[start:end]
            + x64[start - delay : start - delay + n]
            + g  * y[start - delay : start - delay + n]
        )
    return y


def apply_reverb(audio: np.ndarray, sr: int,
                 room_size: float = 0.70,
                 wet: float       = 0.30) -> np.ndarray:
    """
    Schroeder algorithmic reverb applied to stereo audio (2, N) float32.

    Architecture:
      4 parallel comb filters (feedback = room_size)
      → sum → 2 series allpass filters
      → wet/dry mix: output = dry*(1-wet) + reverb*wet

    Output is normalised to original peak (no clipping).

    Args:
        audio:     stereo array (2, N) float32
        sr:        sample rate (should be 44100)
        room_size: comb feedback coefficient, 0.0–1.0 (higher = longer tail)
        wet:       reverb mix level, 0.0–1.0
    Returns:
        (2, N) float32
    """
    orig_peak = float(np.max(np.abs(audio)) + 1e-9)
    result    = np.empty_like(audio)

    for ch in range(audio.shape[0]):
        x = audio[ch].astype(np.float64)

        # 4 parallel comb filters
        comb_sum = np.zeros(len(x), dtype=np.float64)
        for d in _COMB_DELAYS:
            comb_sum += _comb_filter(x, d, float(room_size))
        comb_sum *= 0.25                           # average the 4 combs

        # 2 series allpass filters
        ap = _allpass_filter(comb_sum, _ALLPASS_DELAYS[0], _ALLPASS_G)
        ap = _allpass_filter(ap,       _ALLPASS_DELAYS[1], _ALLPASS_G)

        result[ch] = (1.0 - wet) * x + wet * ap

    # Normalise to original peak so the mix level is preserved
    new_peak = float(np.max(np.abs(result)) + 1e-9)
    return (result * (orig_peak / new_peak)).astype(np.float32)


# ---------------------------------------------------------------------------
# Standalone test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import soundfile as sf

    OUT_DIR = _ROOT / "outputs" / "renders"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    SR = 44100
    print(f"scipy: {SCIPY_OK}")
    print(f"output dir: {OUT_DIR}")

    # ── Generate and save all 5 effects ──────────────────────────────────
    effects_spec = [
        ("riser",         {"duration_sec": 2.0}),
        ("impact",        {"duration_sec": 0.5}),
        ("whoosh",        {"duration_sec": 0.8}),
        ("drum_roll",     {"duration_sec": 1.5, "bpm": 128.0}),
        ("vinyl_scratch", {"duration_sec": 0.3}),
    ]
    generated: dict[str, np.ndarray] = {}
    for name, kwargs in effects_spec:
        eff = _EFFECT_FACTORY[name](sr=SR, **kwargs)
        generated[name] = eff
        out_path = OUT_DIR / f"effect_{name}.wav"
        sf.write(str(out_path), eff.T, SR)
        print(f"  {name}: shape={eff.shape}  dur={eff.shape[1]/SR:.2f}s  "
              f"peak={float(np.max(np.abs(eff))):.3f}  saved={out_path.name}")

    # ── 3 synthetic transition tests ─────────────────────────────────────
    rng = np.random.default_rng(42)
    _make = lambda dur: rng.standard_normal((2, int(dur * SR))).astype(np.float32) * 0.3

    tests = [
        # (a_dur, b_dur, ej, s2, bpm_diff, style, desc)
        (12.0, 12.0, 0.30, 1.10, 5.0,  "phrase_fade",  "high_energy_jump => impact"),
        (12.0, 12.0, 0.05, 1.25, 4.0,  "phrase_fade",  "high_score2, low_bpm_diff => riser"),
        (12.0, 12.0, 0.10, 0.95, 10.0, "filter_fade",  "filter_fade style => whoosh"),
    ]
    print("\nSynthetic transition tests:")
    for a_dur, b_dur, ej, s2, bpm_d, style, desc in tests:
        a_seg = _make(a_dur)
        b_seg = _make(b_dur)
        eff_name = choose_effect(ej, s2, bpm_d, style)
        if eff_name:
            pos = EFFECT_POSITION_MAP[eff_name]
            a_mod, b_mod = apply_effect_to_transition(a_seg, b_seg, eff_name, SR, pos)
            a_changed = not np.array_equal(a_seg, a_mod)
            b_changed = not np.array_equal(b_seg, b_mod)
            status = f"effect={eff_name} pos={pos} a_changed={a_changed} b_changed={b_changed}"
        else:
            status = "effect=None"
        print(f"  [{desc}]  {status}")

    print(f"\nAll 5 effects OK. WAVs saved to {OUT_DIR}")
