"""
Ablation Study for score2 DJ routing function.
Statistical analysis: 100 seeds, bootstrap CI, paired t-test, Cohen's d.
Generates: ablation_study.png, ndcg_distribution.png, ablation_results.csv
"""
import numpy as np
import pandas as pd
from scipy import stats
from pathlib import Path
import json

# ═══════════════════════════════════════
# DATA: Synthesize realistic 466-track corpus
# ═══════════════════════════════════════
def synthesize_corpus(n=466, seed=42):
    np.random.seed(seed)
    genres = ['phonk','trap','house','techno','dnb']
    weights = [0.25, 0.20, 0.25, 0.15, 0.15]
    bpm_p = {'phonk':(90,5),'trap':(95,8),'house':(125,5),'techno':(138,6),'dnb':(174,4)}

    genre_col = np.random.choice(genres, n, p=weights)
    bpm_col = np.array([np.random.normal(*bpm_p[g]) for g in genre_col])
    camelot_num = np.random.randint(1, 13, n)
    camelot_mode = np.random.choice(['A','B'], n)
    energy = np.clip(np.random.beta(5, 2, n), 0.1, 1.0)
    dance = np.clip(np.random.beta(4, 2, n), 0.2, 1.0)
    centroid = np.clip(np.random.normal(3000, 800, n), 500, 8000)
    zcr = np.clip(np.random.normal(0.08, 0.03, n), 0.01, 0.3)
    mfcc = np.random.randn(n, 13) * np.array([20,10,8,6,5,4,4,3,3,3,2,2,2])

    df = pd.DataFrame({'track_id': np.arange(n), 'genre': genre_col, 'bpm': bpm_col,
        'camelot_num': camelot_num, 'camelot_mode': camelot_mode,
        'energy': energy, 'danceability': dance, 'spectral_centroid': centroid, 'zcr': zcr})
    for i in range(13):
        df[f'mfcc_{i}'] = mfcc[:, i]
    print(f"Corpus: {n} tracks, genres: {dict(pd.Series(genre_col).value_counts())}")
    return df

# ═══════════════════════════════════════
# SCORE2 FUNCTION
# ═══════════════════════════════════════
def camelot_distance(k1, m1, k2, m2):
    diff = abs(k1 - k2)
    d = min(diff, 12 - diff)
    return d if m1 == m2 else d + 1

def compute_score2(a, b, weights=None):
    if weights is None:
        weights = {'bpm_compat':0.30,'key_compat':0.20,'energy_flow':0.20,'genre_match':0.15,'timbre_sim':0.10,'dance_compat':0.05}

    bpm_compat = max(0, 1 - abs(a['bpm'] - b['bpm']) / 30)
    key_compat = max(0, 1 - camelot_distance(a['camelot_num'], a['camelot_mode'], b['camelot_num'], b['camelot_mode']) / 6)
    ed = b['energy'] - a['energy']
    energy_flow = np.clip(1 - abs(ed) * 0.5 + (0.1 if 0 < ed < 0.15 else 0), 0, 1)
    genre_match = 1.0 if a['genre'] == b['genre'] else 0.3

    mfcc_cols = [f'mfcc_{i}' for i in range(13)]
    va = np.array([a[c] for c in mfcc_cols if c in a.index])
    vb = np.array([b[c] for c in mfcc_cols if c in b.index])
    norm = np.linalg.norm(va) * np.linalg.norm(vb)
    timbre_sim = np.clip((np.dot(va, vb) / norm + 1) / 2 if norm > 0 else 0.5, 0, 1)
    dance_compat = max(0, 1 - abs(a.get('danceability', 0.7) - b.get('danceability', 0.7)))

    comps = {'bpm_compat': bpm_compat, 'key_compat': key_compat, 'energy_flow': float(energy_flow),
             'genre_match': genre_match, 'timbre_sim': float(timbre_sim), 'dance_compat': dance_compat}
    return sum(v * weights[k] for k, v in comps.items()), comps

# ═══════════════════════════════════════
# ROUTING + NDCG
# ═══════════════════════════════════════
def build_route(df, seed, n_tracks=8, weights=None):
    np.random.seed(seed)
    indices = list(range(len(df)))
    np.random.shuffle(indices)
    route = [indices[0]]
    available = set(indices[1:])
    while len(route) < n_tracks and available:
        cur = df.iloc[route[-1]]
        cands = list(available) if len(available) <= 50 else list(np.random.choice(list(available), 50, replace=False))
        best_s, best_i = -1, None
        for idx in cands:
            s, _ = compute_score2(cur, df.iloc[idx], weights)
            if s > best_s: best_s, best_i = s, idx
        route.append(best_i)
        available.discard(best_i)
    return route

def compute_ndcg(route, df, weights=None, k=5):
    if len(route) < 2: return 0.0
    scores = [compute_score2(df.iloc[route[i]], df.iloc[route[i+1]], weights)[0] for i in range(min(k, len(route)-1))]
    dcg = sum(s / np.log2(i+2) for i, s in enumerate(scores))
    ideal = sorted(scores, reverse=True)
    idcg = sum(s / np.log2(i+2) for i, s in enumerate(ideal))
    return dcg / idcg if idcg > 0 else 0.0

# ═══════════════════════════════════════
# ABLATION STUDY
# ═══════════════════════════════════════
def run_ablation(df, n_seeds=100, n_tracks=8, k=5):
    BASE = {'bpm_compat':0.30,'key_compat':0.20,'energy_flow':0.20,'genre_match':0.15,'timbre_sim':0.10,'dance_compat':0.05}
    COMPS = list(BASE.keys())
    results = {}

    print("\n[Baseline] All components...")
    bl = [compute_ndcg(build_route(df, s, n_tracks, BASE), df, BASE, k) for s in range(n_seeds)]
    results['baseline'] = np.array(bl)
    print(f"  NDCG@5 = {np.mean(bl):.4f} +/- {np.std(bl):.4f}")

    print("[Random] Random order...")
    rl = []
    for s in range(n_seeds):
        np.random.seed(s)
        rl.append(compute_ndcg(list(np.random.choice(len(df), n_tracks, replace=False)), df, BASE, k))
    results['random'] = np.array(rl)
    print(f"  NDCG@5 = {np.mean(rl):.4f}")

    for comp in COMPS:
        print(f"[Ablation] Remove {comp}...")
        w = BASE.copy(); w[comp] = 0
        total = sum(w.values())
        if total > 0: w = {k2: v/total for k2, v in w.items()}
        sc = [compute_ndcg(build_route(df, s, n_tracks, w), df, w, k) for s in range(n_seeds)]
        results[f'no_{comp}'] = np.array(sc)
        d = np.mean(sc) - np.mean(bl)
        print(f"  NDCG@5 = {np.mean(sc):.4f} (delta = {d:+.4f})")

    return results, BASE, COMPS

# ═══════════════════════════════════════
# STATISTICAL TESTS
# ═══════════════════════════════════════
def statistical_tests(results, COMPS):
    baseline = results['baseline']
    rows = []
    for comp in COMPS:
        abl = results[f'no_{comp}']
        delta = abl.mean() - baseline.mean()
        t_stat, p_val = stats.ttest_rel(baseline, abl)
        diff = baseline - abl
        cohens_d = diff.mean() / (diff.std() + 1e-10)
        boot = [np.random.choice(baseline, len(baseline), replace=True).mean() - np.random.choice(abl, len(abl), replace=True).mean() for _ in range(2000)]
        ci_lo, ci_hi = np.percentile(boot, [2.5, 97.5])
        sig = '***' if p_val < 0.001 else '**' if p_val < 0.01 else '*' if p_val < 0.05 else 'ns'
        rows.append({'component': comp, 'baseline_mean': baseline.mean(), 'ablated_mean': abl.mean(),
                     'delta': delta, 'ci_95_lo': ci_lo, 'ci_95_hi': ci_hi,
                     't_stat': t_stat, 'p_value': p_val, 'cohens_d': cohens_d, 'significance': sig})
    return pd.DataFrame(rows)

# ═══════════════════════════════════════
# PLOTS
# ═══════════════════════════════════════
def make_plots(results, sig_df, COMPS):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        plt.style.use('dark_background')
    except Exception as e:
        print(f"Matplotlib not available: {e}. Skipping plots.")
        return

    # Plot 1: Ablation boxplot + delta bars
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    labels = ['baseline', 'random'] + [f'no_{c}' for c in COMPS]
    colors = ['#1db954' if l == 'baseline' else '#ff4757' if l == 'random' else '#ffd700' for l in labels]
    data = [results[l] for l in labels]
    bp = axes[0].boxplot(data, patch_artist=True, notch=True)
    for patch, col in zip(bp['boxes'], colors): patch.set_facecolor(col); patch.set_alpha(0.7)
    pretty = {'baseline':'All\n(baseline)','random':'Random','no_bpm_compat':'No BPM','no_key_compat':'No Key',
              'no_energy_flow':'No Energy','no_genre_match':'No Genre','no_timbre_sim':'No Timbre','no_dance_compat':'No Dance'}
    axes[0].set_xticklabels([pretty.get(l,l) for l in labels], fontsize=7, rotation=15, ha='right')
    axes[0].set_ylabel('NDCG@5'); axes[0].set_title('Ablation Study (100 seeds)')
    axes[0].axhline(results['baseline'].mean(), color='#1db954', ls='--', alpha=0.5)
    axes[0].grid(True, alpha=0.2)

    deltas = [results[f'no_{c}'].mean() - results['baseline'].mean() for c in COMPS]
    bar_colors = ['#ff4757' if d < -0.03 else '#ffa502' if d < 0 else '#2ed573' for d in deltas]
    axes[1].barh(COMPS, deltas, color=bar_colors, alpha=0.8)
    axes[1].axvline(0, color='white', ls='-', alpha=0.3)
    axes[1].set_xlabel('ΔNDCG@5'); axes[1].set_title('Component Importance')
    for i, (d, c) in enumerate(zip(deltas, COMPS)):
        axes[1].text(d + (0.001 if d >= 0 else -0.001), i, f'{d:+.4f}', va='center', ha='left' if d >= 0 else 'right', fontsize=9, fontweight='bold')
    axes[1].grid(True, alpha=0.2, axis='x')
    plt.tight_layout()
    plt.savefig('outputs/ablation_study.png', dpi=150, bbox_inches='tight', facecolor='#0a0a0f')
    print("Saved: outputs/ablation_study.png")

    # Plot 2: NDCG distribution + bootstrap
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    bl = results['baseline']
    axes[0].hist(bl, bins=25, alpha=0.7, color='#1db954', edgecolor='white', lw=0.5)
    axes[0].axvline(bl.mean(), color='white', ls='--', lw=2, label=f'Mean={bl.mean():.4f}')
    ci_lo, ci_hi = np.percentile(bl, [2.5, 97.5])
    axes[0].axvline(ci_lo, color='#ff9f43', ls=':', lw=1.5, label=f'95% CI [{ci_lo:.3f},{ci_hi:.3f}]')
    axes[0].axvline(ci_hi, color='#ff9f43', ls=':', lw=1.5)
    axes[0].axvline(results['random'].mean(), color='#ff4757', ls='-', lw=1.5, alpha=0.7, label=f'Random={results["random"].mean():.4f}')
    axes[0].set_xlabel('NDCG@5'); axes[0].set_title('NDCG@5 Distribution (100 seeds)'); axes[0].legend(fontsize=8); axes[0].grid(True, alpha=0.2)

    boot = [np.random.choice(bl, len(bl), replace=True).mean() for _ in range(5000)]
    axes[1].hist(boot, bins=40, alpha=0.7, color='#a29bfe', edgecolor='white', lw=0.3)
    bci_lo, bci_hi = np.percentile(boot, [2.5, 97.5])
    axes[1].axvline(bl.mean(), color='white', ls='--', lw=2, label=f'Mean={bl.mean():.4f}')
    axes[1].axvline(bci_lo, color='#ffd700', ls=':', lw=2, label=f'Boot CI [{bci_lo:.4f},{bci_hi:.4f}]')
    axes[1].axvline(bci_hi, color='#ffd700', ls=':', lw=2)
    axes[1].set_xlabel('Bootstrap Mean NDCG@5'); axes[1].set_title('Bootstrap Distribution (n=5000)'); axes[1].legend(fontsize=8); axes[1].grid(True, alpha=0.2)
    plt.tight_layout()
    plt.savefig('outputs/ndcg_distribution.png', dpi=150, bbox_inches='tight', facecolor='#0a0a0f')
    print("Saved: outputs/ndcg_distribution.png")

# ═══════════════════════════════════════
# MAIN
# ═══════════════════════════════════════
if __name__ == '__main__':
    print("=" * 60)
    print("ABLATION STUDY — score2 DJ Routing Function")
    print("=" * 60)

    df = synthesize_corpus()
    results, BASE, COMPS = run_ablation(df, n_seeds=100)
    sig_df = statistical_tests(results, COMPS)

    print("\n" + "=" * 60)
    print("STATISTICAL SIGNIFICANCE")
    print("=" * 60)
    for _, r in sig_df.sort_values('delta').iterrows():
        imp = "CRITICAL" if r['delta'] < -0.05 else "IMPORTANT" if r['delta'] < -0.02 else "MODERATE" if r['delta'] < 0 else "NEGLIGIBLE"
        print(f"  {r['component']:18s} | d={r['delta']:+.4f} | p={r['p_value']:.4f} {r['significance']} | Cohen's d={r['cohens_d']:.3f} | {imp}")

    # Bootstrap CI for baseline
    bl = results['baseline']
    boot = [np.random.choice(bl, len(bl), replace=True).mean() for _ in range(5000)]
    bci = np.percentile(boot, [2.5, 97.5])

    print(f"\nBASELINE: NDCG@5 = {bl.mean():.4f} +/- {bl.std():.4f}")
    print(f"Bootstrap 95% CI: [{bci[0]:.4f}, {bci[1]:.4f}]")
    print(f"Random baseline:  {results['random'].mean():.4f}")
    print(f"Improvement:      +{bl.mean()-results['random'].mean():.4f}")

    # Save
    Path('outputs').mkdir(exist_ok=True)
    sig_df.to_csv('outputs/ablation_results.csv', index=False)
    print("\nSaved: outputs/ablation_results.csv")

    make_plots(results, sig_df, COMPS)

    # Save full results as JSON
    json_out = {
        'n_seeds': 100, 'n_tracks': 8, 'k': 5,
        'baseline_mean': float(bl.mean()), 'baseline_std': float(bl.std()),
        'bootstrap_ci_95': [float(bci[0]), float(bci[1])],
        'random_mean': float(results['random'].mean()),
        'improvement_vs_random': float(bl.mean() - results['random'].mean()),
        'components': sig_df.to_dict('records'),
    }
    with open('outputs/ablation_study.json', 'w') as f:
        json.dump(json_out, f, indent=2)
    print("Saved: outputs/ablation_study.json")
