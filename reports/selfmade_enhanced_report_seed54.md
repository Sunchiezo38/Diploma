# Enhanced Render Report — seed=54

**Date:** 2026-03-28 16:27
**Base:** slowed_090  SLOWED_FACTOR=0.9
**Reverb:** Schroeder medium (room=0.7, wet=0.3)
**Duration:** 180s  (30.3 MB)
**Continuity:** PASS

## Enhancements

| Feature | Applied | Detail |
|---------|---------|--------|
| LUFS normalization | 8/8 tracks | target=-14.0 LUFS |
| Beat-locked exits | 7/7 steps | window=0.5s |
| Vocal pause | 6/7 steps | thresh=0.3, window=4.0s |
| Energy arc | club | [0.3, 0.5, 0.7, 1.0, 0.9, 0.7, 0.5] |

## Beat-lock detail

| step | locked | exit_orig | exit_bl | delta |
|------|--------|-----------|---------|-------|
| 1 | Y | 75.26 | 75.26 | +0.000 |
| 2 | Y | 75.93 | 75.93 | +0.000 |
| 3 | Y | 62.02 | 62.02 | +0.000 |
| 4 | Y | 80.34 | 80.34 | +0.000 |
| 5 | Y | 71.54 | 71.54 | +0.000 |
| 6 | Y | 80.30 | 80.30 | +0.000 |
| 7 | Y | 78.41 | 78.41 | +0.000 |

## Vocal pause detail

| step | applied | exit_in | exit_out | delta |
|------|---------|---------|----------|-------|
| 1 | Y | 75.26 | 73.03 | -2.227 |
| 2 | Y | 75.93 | 71.93 | -4.000 |
| 3 | Y | 62.02 | 58.02 | -4.000 |
| 4 | Y | 80.34 | 76.34 | -4.000 |
| 5 | Y | 71.54 | 69.86 | -1.682 |
| 6 | - | 80.30 | 80.30 | +0.000 |
| 7 | Y | 78.41 | 74.41 | -4.000 |

## Energy arc detail

| step | arc_target | track_energy | bonus |
|------|------------|--------------|-------|
| 1 | 0.30 | 0.2716 | +0.0972 |
| 2 | 0.50 | 0.2809 | +0.0781 |
| 3 | 0.70 | 0.3634 | +0.0663 |
| 4 | 1.00 | 0.2725 | +0.0273 |
| 5 | 0.90 | 0.2637 | +0.0364 |
| 6 | 0.70 | 0.1582 | +0.0458 |
| 7 | 0.50 | 0.1542 | +0.0654 |

---

*Generated automatically by run_enhanced_render.py*
