# DJ UNIVERSE v4

AI-powered DJ mix player for the diploma project (seed=54, v6.15).

## Quick Start

1. Open `index.html` in a browser (Chrome/Edge recommended)
2. Drag & drop a WAV file (e.g. `selfmade_transition_v6_15_seed54_precue_subtle.wav`)
3. Press Play or Space

## Features

### Player
- Play/pause, seek, rewind/forward (10s)
- Volume control
- 8 hotcue points (click to set, double-click to clear, keys 1-8)
- A-B loop
- Keyboard: Space (play), arrows (seek), 1-8 (hotcues)

### Visualizations (4 canvases, 60fps)
- Radial spectrum analyzer (80 bars) with beat detection
- Spectrogram waterfall (100 columns)
- Waveform overview with track boundaries, loop region, hotcue markers
- Star field background with beat-reactive particles

### DJ Controls (FX tab)
- 3-band EQ (Low shelf 320Hz / Mid peak 1kHz / High shelf 3.2kHz)
- Speed control 0.50x - 1.50x
- Slowed+Reverb presets: Off / 0.90 / 0.85 / 0.75

### AI DJ Brain (AI tab)
- Current track info and transition style
- Energy trend analysis
- BPM compatibility for next transition
- Context-aware suggestions (transition timing, EQ tips)

### Diploma Integration (Diploma tab)
- Production metrics (continuity, dwell, precue, score2)
- ML experiment results (NDCG@5 for 4 scenarios)
- Architecture layer summary

### PWA
- Installable as app (manifest.json + service worker)
- Offline-capable after first load
- Mobile-responsive (touch-friendly, adaptive layout)

## Tech Stack

- Pure HTML/CSS/JS, no dependencies
- Web Audio API (AudioContext, BiquadFilter, AnalyserNode)
- Canvas 2D for all visualizations
- Service Worker for offline/PWA
- CSS animations (gradient, glow, spin)

## File Structure

```
dj_player/
  index.html      ← main app (single file, ~30KB)
  manifest.json   ← PWA manifest
  sw.js           ← Service Worker
  README.md       ← this file
```

## Diploma Project

Part of: "Development and verification of a software system for automated generation of scenario-based music mixes"

- Author: Konovalov A.A., MSMT-241
- Supervisor: Groshev M.S., HSE MIEM
- Production mix: seed=54, ~291s, 8 tracks, 7 transitions
