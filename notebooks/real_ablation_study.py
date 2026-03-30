"""
REAL Ablation Study on selfmade corpus (60 tracks).
100 anchor seeds. Real transition_cost components.
Generates: plots, CSV, JSON with bootstrap CI + t-tests.
Run time: ~20-40 min.
"""
import sys, os, math, pickle, json
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats
from sklearn.metrics.pairwise import cosine_similarity

os.chdir(Path(__file__).resolve().parent.parent)
sys.path.insert(0, 'scripts')

# ═══════════════════════════════════════
# LOAD REAL DATA
# ═══════════════════════════════════════
CACHE = 'data/registry/selfmade_v2_cache'

with open(f'{CACHE}/analyses.pkl', 'rb') as f:
    analyses = pickle.load(f)
features_df = pd.read_csv(f'{CACHE}/features.csv')
pool_df = pd.read_csv(f'{CACHE}/pool.csv')

paths = [p for p in analyses.keys()]
N = len(paths)
print(f"Loaded: {N} tracks with full librosa analysis")
print(f"Features per track: {list(analyses[paths[0]].keys())}")

# ═══════════════════════════════════════
# KEY DISTANCE (from route_dj_core.py)
# ═══════════════════════════════════════
def _key_distance(k1, k2):
    d = abs(k1 - k2)
    return min(d, 12 - d)

# ═══════════════════════════════════════
# TRANSITION COST (exact copy from pipeline)
# ═══════════════════════════════════════
def transition_cost(ana_a, ana_b, exit_pt, entry_pt, ablate=None):
    """Real transition_cost. ablate = component name to zero out."""
    bpm_a = float(ana_a.get('tempo', 0))
    bpm_b = float(ana_b.get('tempo', 0))
    if bpm_a <= 0 or bpm_b <= 0:
        bpm_penalty = 9.0; stretch_ratio = 1.0
    else:
        stretch_ratio = bpm_a / bpm_b
        bpm_penalty = abs(math.log2(stretch_ratio)) * 8.0

    key_dist = _key_distance(int(ana_a.get('key_proxy', 0)), int(ana_b.get('key_proxy', 0)))
    key_penalty = 0.0 if key_dist == 0 else (0.8 if key_dist in {1, 2} else 2.0 + 0.5 * (key_dist - 2))

    energy_jump = abs(exit_pt['rms'] - entry_pt['rms']) / (max(exit_pt['rms'], entry_pt['rms'], 1e-6))
    energy_penalty = 4.0 * energy_jump

    timbre_sim = float(cosine_similarity(exit_pt['mfcc'].reshape(1, -1), entry_pt['mfcc'].reshape(1, -1))[0, 0])
    timbre_penalty = 2.5 * (1 - max(-1, min(1, timbre_sim)))

    chroma_sim = float(cosine_similarity(exit_pt['chroma'].reshape(1, -1), entry_pt['chroma'].reshape(1, -1))[0, 0])
    harmonic_penalty = 2.5 * (1 - max(-1, min(1, chroma_sim)))

    boundary_bonus = 1.75 * (exit_pt['novelty'] + entry_pt['novelty'])
    stretch_penalty = 0.0 if 0.97 <= stretch_ratio <= 1.03 else 2.0 * abs(1 - stretch_ratio)

    # Ablation: zero out one component
    if ablate == 'bpm': bpm_penalty = 0; stretch_penalty = 0
    elif ablate == 'key': key_penalty = 0
    elif ablate == 'energy': energy_penalty = 0
    elif ablate == 'timbre': timbre_penalty = 0
    elif ablate == 'chroma': harmonic_penalty = 0
    elif ablate == 'boundary': boundary_bonus = 0

    total = bpm_penalty + key_penalty + energy_penalty + timbre_penalty + harmonic_penalty + stretch_penalty - boundary_bonus
    return {
        'cost': float(total), 'bpm_penalty': bpm_penalty, 'key_penalty': key_penalty,
        'energy_penalty': energy_penalty, 'timbre_penalty': timbre_penalty,
        'harmonic_penalty': harmonic_penalty, 'stretch_penalty': stretch_penalty,
        'boundary_bonus': boundary_bonus, 'timbre_sim': timbre_sim, 'chroma_sim': chroma_sim,
        'stretch_ratio': stretch_ratio, 'energy_jump': energy_jump,
    }

# ═══════════════════════════════════════
# EXIT/ENTRY POINTS (simplified from route_dj_core)
# ═══════════════════════════════════════
def get_exit_point(ana, frac=0.75):
    """Get features at ~75% of track (near outro)."""
    t_arr = ana['times']
    idx = int(len(t_arr) * frac)
    idx = max(0, min(idx, len(t_arr) - 1))
    return {
        't': float(t_arr[idx]),
        'rms': float(ana['rms'][idx]),
        'mfcc': ana['mfcc'][:, idx],
        'chroma': ana['chroma'][:, idx],
        'novelty': float(ana['novelty'][idx]),
    }

def get_entry_point(ana, frac=0.15):
    """Get features at ~15% of track (after intro)."""
    t_arr = ana['times']
    idx = int(len(t_arr) * frac)
    idx = max(0, min(idx, len(t_arr) - 1))
    return {
        't': float(t_arr[idx]),
        'rms': float(ana['rms'][idx]),
        'mfcc': ana['mfcc'][:, idx],
        'chroma': ana['chroma'][:, idx],
        'novelty': float(ana['novelty'][idx]),
    }

# ═══════════════════════════════════════
# BUILD ROUTE (greedy, real features)
# ═══════════════════════════════════════
def build_route_real(anchor_seed, n_tracks=8, ablate=None):
    """Build greedy route from real analyses. Returns list of (path, cost) tuples."""
    np.random.seed(anchor_seed)
    shuffled = list(paths)
    np.random.shuffle(shuffled)
    start = shuffled[0]

    route = [start]
    costs = []
    used = {start}

    for step in range(n_tracks - 1):
        cur_path = route[-1]
        ana_a = analyses[cur_path]
        exit_pt = get_exit_point(ana_a)

        best_cost = float('inf')
        best_path = None

        for cand_path in paths:
            if cand_path in used:
                continue
            ana_b = analyses[cand_path]
            entry_pt = get_entry_point(ana_b)
            try:
                tc = transition_cost(ana_a, ana_b, exit_pt, entry_pt, ablate=ablate)
                if tc['cost'] < best_cost:
                    best_cost = tc['cost']
                    best_path = cand_path
            except Exception:
                continue

        if best_path is None:
            break
        route.append(best_path)
        costs.append(best_cost)
        used.add(best_path)

    return route, costs

# ═══════════════════════════════════════
# ROUTE QUALITY METRIC
# ═══════════════════════════════════════
def route_quality(costs):
    """Lower cost = better. Convert to 0-1 score (higher = better)."""
    if not costs:
        return 0.0
    avg_cost = np.mean(costs)
    # Typical cost range: 0 (perfect) to ~15 (terrible)
    return max(0, 1 - avg_cost / 15)

def route_ndcg(costs, k=5):
    """NDCG@k based on transition scores (inverted cost)."""
    scores = [max(0, 1 - c / 15) for c in costs[:k]]
    if not scores:
        return 0.0
    dcg = sum(s / np.log2(i + 2) for i, s in enumerate(scores))
    ideal = sorted(scores, reverse=True)
    idcg = sum(s / np.log2(i + 2) for i, s in enumerate(ideal))
    return dcg / idcg if idcg > 0 else 0.0

# ═══════════════════════════════════════
# MAIN EXPERIMENT: 100 SEEDS
# ═══════════════════════════════════════
N_SEEDS = 100
N_TRACKS = 8
COMPONENTS = ['bpm', 'key', 'energy', 'timbre', 'chroma', 'boundary']

print(f"\n{'='*60}")
print(f"ABLATION STUDY ON REAL CORPUS")
print(f"Tracks: {N} | Seeds: {N_SEEDS} | Route length: {N_TRACKS}")
print(f"Components: {COMPONENTS}")
print(f"{'='*60}\n")

results = {}

# Baseline
print("[1/8] Baseline (all components)...", flush=True)
bl_scores, bl_ndcg = [], []
for seed in range(N_SEEDS):
    route, costs = build_route_real(seed, N_TRACKS)
    bl_scores.append(route_quality(costs))
    bl_ndcg.append(route_ndcg(costs))
    if (seed + 1) % 25 == 0:
        print(f"  seed {seed+1}/{N_SEEDS}: quality={np.mean(bl_scores):.4f}, NDCG={np.mean(bl_ndcg):.4f}")
results['baseline'] = {'quality': np.array(bl_scores), 'ndcg': np.array(bl_ndcg)}
print(f"  DONE: quality={np.mean(bl_scores):.4f}±{np.std(bl_scores):.4f}, NDCG={np.mean(bl_ndcg):.4f}±{np.std(bl_ndcg):.4f}")

# Random baseline
print("\n[2/8] Random baseline...", flush=True)
rnd_scores, rnd_ndcg = [], []
for seed in range(N_SEEDS):
    np.random.seed(seed)
    route = list(np.random.choice(paths, N_TRACKS, replace=False))
    costs = []
    for i in range(len(route) - 1):
        exit_pt = get_exit_point(analyses[route[i]])
        entry_pt = get_entry_point(analyses[route[i + 1]])
        tc = transition_cost(analyses[route[i]], analyses[route[i + 1]], exit_pt, entry_pt)
        costs.append(tc['cost'])
    rnd_scores.append(route_quality(costs))
    rnd_ndcg.append(route_ndcg(costs))
results['random'] = {'quality': np.array(rnd_scores), 'ndcg': np.array(rnd_ndcg)}
print(f"  DONE: quality={np.mean(rnd_scores):.4f}, NDCG={np.mean(rnd_ndcg):.4f}")

# Ablation per component
for ci, comp in enumerate(COMPONENTS):
    print(f"\n[{ci+3}/8] Ablation: remove {comp}...", flush=True)
    ab_scores, ab_ndcg = [], []
    for seed in range(N_SEEDS):
        route, costs = build_route_real(seed, N_TRACKS, ablate=comp)
        ab_scores.append(route_quality(costs))
        ab_ndcg.append(route_ndcg(costs))
    results[f'no_{comp}'] = {'quality': np.array(ab_scores), 'ndcg': np.array(ab_ndcg)}
    delta = np.mean(ab_scores) - np.mean(bl_scores)
    print(f"  DONE: quality={np.mean(ab_scores):.4f} (delta={delta:+.4f})")

# ═══════════════════════════════════════
# STATISTICAL TESTS
# ═══════════════════════════════════════
print(f"\n{'='*60}")
print("STATISTICAL SIGNIFICANCE (paired t-test + bootstrap)")
print(f"{'='*60}\n")

baseline_q = results['baseline']['quality']
sig_rows = []
for comp in COMPONENTS:
    abl_q = results[f'no_{comp}']['quality']
    delta = abl_q.mean() - baseline_q.mean()
    t_stat, p_val = stats.ttest_rel(baseline_q, abl_q)
    diff = baseline_q - abl_q
    cohens_d = diff.mean() / (diff.std() + 1e-10)
    # Bootstrap
    boot = [np.random.choice(diff, len(diff), replace=True).mean() for _ in range(5000)]
    ci_lo, ci_hi = np.percentile(boot, [2.5, 97.5])
    sig = '***' if p_val < 0.001 else '**' if p_val < 0.01 else '*' if p_val < 0.05 else 'ns'
    importance = 'CRITICAL' if delta < -0.02 else 'IMPORTANT' if delta < -0.005 else 'MODERATE' if delta < 0 else 'NEGLIGIBLE'

    sig_rows.append({
        'component': comp, 'delta_quality': delta, 'ci_lo': ci_lo, 'ci_hi': ci_hi,
        't_stat': t_stat, 'p_value': p_val, 'cohens_d': cohens_d,
        'significance': sig, 'importance': importance
    })
    print(f"  {comp:12s}: d={delta:+.4f} [{ci_lo:+.4f},{ci_hi:+.4f}] p={p_val:.4f} {sig} d={cohens_d:.3f} {importance}")

sig_df = pd.DataFrame(sig_rows).sort_values('delta_quality')

# Bootstrap CI for baseline
boot_bl = [np.random.choice(baseline_q, len(baseline_q), replace=True).mean() for _ in range(5000)]
bl_ci = np.percentile(boot_bl, [2.5, 97.5])

print(f"\nBASELINE: quality = {baseline_q.mean():.4f} ± {baseline_q.std():.4f}")
print(f"Bootstrap 95% CI: [{bl_ci[0]:.4f}, {bl_ci[1]:.4f}]")
print(f"Random:  quality = {results['random']['quality'].mean():.4f}")
print(f"Improvement: +{baseline_q.mean() - results['random']['quality'].mean():.4f}")

# ═══════════════════════════════════════
# SAVE RESULTS
# ═══════════════════════════════════════
os.makedirs('outputs', exist_ok=True)
sig_df.to_csv('outputs/real_ablation_results.csv', index=False)

json_out = {
    'corpus': 'selfmade_v2 (60 tracks)', 'n_seeds': N_SEEDS, 'n_tracks': N_TRACKS,
    'baseline_quality_mean': float(baseline_q.mean()), 'baseline_quality_std': float(baseline_q.std()),
    'baseline_ndcg_mean': float(results['baseline']['ndcg'].mean()),
    'bootstrap_ci_95': [float(bl_ci[0]), float(bl_ci[1])],
    'random_quality_mean': float(results['random']['quality'].mean()),
    'improvement_vs_random': float(baseline_q.mean() - results['random']['quality'].mean()),
    'components': sig_df.to_dict('records'),
}
with open('outputs/real_ablation_study.json', 'w') as f:
    json.dump(json_out, f, indent=2)
print("\nSaved: outputs/real_ablation_results.csv")
print("Saved: outputs/real_ablation_study.json")

# ═══════════════════════════════════════
# PLOTS
# ═══════════════════════════════════════
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.style.use('dark_background')

    # Plot 1: Ablation boxplot + importance
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    labels = ['baseline', 'random'] + [f'no_{c}' for c in COMPONENTS]
    pretty = {'baseline': 'All\n(baseline)', 'random': 'Random'}
    for c in COMPONENTS: pretty[f'no_{c}'] = f'No {c}'
    colors = ['#1db954' if l == 'baseline' else '#ff4757' if l == 'random' else '#ffd700' for l in labels]
    data = [results[l]['quality'] for l in labels]
    bp = axes[0].boxplot(data, patch_artist=True, notch=True)
    for patch, col in zip(bp['boxes'], colors): patch.set_facecolor(col); patch.set_alpha(0.7)
    axes[0].set_xticklabels([pretty.get(l, l) for l in labels], fontsize=7, rotation=15, ha='right')
    axes[0].set_ylabel('Route Quality (0-1)'); axes[0].set_title(f'REAL Ablation Study\n{N} tracks, {N_SEEDS} seeds')
    axes[0].axhline(baseline_q.mean(), color='#1db954', ls='--', alpha=0.5, label=f'Baseline={baseline_q.mean():.4f}')
    axes[0].legend(); axes[0].grid(True, alpha=0.2)

    deltas = [results[f'no_{c}']['quality'].mean() - baseline_q.mean() for c in COMPONENTS]
    bar_colors = ['#ff4757' if d < -0.01 else '#ffa502' if d < 0 else '#2ed573' for d in deltas]
    bars = axes[1].barh(COMPONENTS, deltas, color=bar_colors, alpha=0.8)
    axes[1].axvline(0, color='white', ls='-', alpha=0.3)
    axes[1].set_xlabel('Delta Quality vs baseline'); axes[1].set_title('Component Importance\n(more negative = more important)')
    for bar, d, row in zip(bars, deltas, sig_df.to_dict('records')):
        axes[1].text(d + (0.001 if d >= 0 else -0.001), bar.get_y() + bar.get_height() / 2,
                     f"{d:+.4f} {row['significance']}", va='center', ha='left' if d >= 0 else 'right', fontsize=9, fontweight='bold')
    axes[1].grid(True, alpha=0.2, axis='x')
    plt.tight_layout()
    plt.savefig('outputs/real_ablation_study.png', dpi=150, bbox_inches='tight', facecolor='#0a0a0f')
    print("Saved: outputs/real_ablation_study.png")

    # Plot 2: Distribution + bootstrap
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].hist(baseline_q, bins=25, alpha=0.7, color='#1db954', edgecolor='white', lw=0.5)
    axes[0].axvline(baseline_q.mean(), color='white', ls='--', lw=2, label=f'Mean={baseline_q.mean():.4f}')
    pci = np.percentile(baseline_q, [2.5, 97.5])
    axes[0].axvline(pci[0], color='#ff9f43', ls=':', lw=1.5, label=f'95% CI [{pci[0]:.3f},{pci[1]:.3f}]')
    axes[0].axvline(pci[1], color='#ff9f43', ls=':', lw=1.5)
    axes[0].axvline(results['random']['quality'].mean(), color='#ff4757', lw=1.5, alpha=0.7, label=f"Random={results['random']['quality'].mean():.4f}")
    axes[0].set_xlabel('Route Quality'); axes[0].set_title(f'Quality Distribution ({N_SEEDS} seeds)')
    axes[0].legend(fontsize=8); axes[0].grid(True, alpha=0.2)

    axes[1].hist(boot_bl, bins=40, alpha=0.7, color='#a29bfe', edgecolor='white', lw=0.3)
    axes[1].axvline(baseline_q.mean(), color='white', ls='--', lw=2, label=f'Mean={baseline_q.mean():.4f}')
    axes[1].axvline(bl_ci[0], color='#ffd700', ls=':', lw=2, label=f'Boot CI [{bl_ci[0]:.4f},{bl_ci[1]:.4f}]')
    axes[1].axvline(bl_ci[1], color='#ffd700', ls=':', lw=2)
    axes[1].set_xlabel('Bootstrap Mean Quality'); axes[1].set_title('Bootstrap (n=5000)')
    axes[1].legend(fontsize=8); axes[1].grid(True, alpha=0.2)
    plt.tight_layout()
    plt.savefig('outputs/real_ndcg_distribution.png', dpi=150, bbox_inches='tight', facecolor='#0a0a0f')
    print("Saved: outputs/real_ndcg_distribution.png")

except Exception as e:
    print(f"Plot error: {e}")

print(f"\n{'='*60}")
print("REAL ABLATION STUDY COMPLETE")
print(f"{'='*60}")
