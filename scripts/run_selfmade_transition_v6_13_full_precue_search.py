"""
run_selfmade_transition_v6_13_full_precue_search.py

v6.13 — seed sweep for maximum precue coverage.

Observation (v6.12): steps 2-3 have eff_pre=1.0s (dwell-constrained).
Fade trim does NOT help — eff_pre is cursor-determined by route topology.

Hypothesis: different anchor seeds produce routes where all steps
have eff_pre >= 2.0s (precue_eligible).

Task: scan seeds 43-60, simulate cursor per seed (NO WAV render),
find top-3 seeds by precue_eligible steps (eff_pre >= 2.0).
Precue condition: eff_pre >= 2.0s (same as PRECUE_CFG apply_condition).

PREFIX = "selfmade_transition_v6_13"
"""
from __future__ import annotations

import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "scripts"))
sys.path.insert(0, str(_ROOT))

import numpy as np
import pandas as pd

from paths import PROJECT_ROOT, REGISTRY_DIR
from dj_route.bootstrap import RegistryBootstrapConfig, load_registry_bundle
from dj_route.anchors   import resolve_anchor
from dj_route.baseline  import run_selected_anchor_baseline

import route_dj_core       as dj
import dj_experiments      as dje
import dj_metrics          as djm
import dj_continuous_route as djc

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
LIMIT_TRACKS      = 60
MAX_SEC_ANALYSIS  = 90.0
N_ROUTE_TRACKS    = 8
TOPN              = 15
MIN_KEEP          = 5
RETRIEVAL_K       = 120

PRE_ROLL_DEFAULT  = 6.0
POST_ROLL_DEFAULT = 6.0
MIN_PRE_ROLL      = 1.0
MIN_POST_ROLL     = 2.0
DESIRED_BODY_SEC  = 6.0
MIN_BODY_SEC      = 4.0

VOCAL_HR_THRESHOLD  = 0.85
PRECUE_EFF_PRE_MIN  = 2.0   # eff_pre >= this → precue_eligible

CANDIDATE_SEEDS = list(range(43, 61))   # 43..60 inclusive
TOP_N_REPORT    = 3

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v6_13"
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

EXPRESSIVE_PROFILE = {
    "phrase_curve":              "asymmetric_expressive",
    "filter_curve":              "log_strong",
    "bass_swap_mode":            "v2_duck80",
    "single_phrase_min_eff_pre": 0.8,
    "fade_delta_phrase":         1.0,
    "fade_delta_filter":         1.0,
    "fade_delta_bass":           2.0,
    "fade_delta_blend":          2.5,
    "fade_max_phrase":           8.5,
    "fade_max_filter":           7.5,
    "fade_max_bass":             8.5,
    "fade_max_blend":            10.0,
}

FADE_DELTA_MAP = {
    "phrase_fade":         EXPRESSIVE_PROFILE["fade_delta_phrase"],
    "filter_fade":         EXPRESSIVE_PROFILE["fade_delta_filter"],
    "bass_swap":           EXPRESSIVE_PROFILE["fade_delta_bass"],
    "single_phrase_blend": EXPRESSIVE_PROFILE["fade_delta_blend"],
}
FADE_MAX_MAP = {
    "phrase_fade":         EXPRESSIVE_PROFILE["fade_max_phrase"],
    "filter_fade":         EXPRESSIVE_PROFILE["fade_max_filter"],
    "bass_swap":           EXPRESSIVE_PROFILE["fade_max_bass"],
    "single_phrase_blend": EXPRESSIVE_PROFILE["fade_max_blend"],
}

LOG: list = []
START_TS = datetime.now()


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode("ascii", errors="replace").decode("ascii"))
    LOG.append(line)


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------
def choose_transition_policy_musical(row: dict, route_mode: str = "smooth",
                                     analyses: Optional[Dict] = None) -> dict:
    energy_jump = float(row.get("energy_jump", 0))
    stretch     = float(row.get("stretch_ratio", 1.0))
    key_d       = float(row.get("key_distance", 0))
    score2      = float(row.get("score2", 0.0))
    stretch_dev = abs(float(np.log2(max(stretch, 1e-6))))
    vocal_risk  = False
    if analyses is not None:
        hr = analyses.get(str(row.get("A_path", "")), {}).get("harmonic_ratio", 0.4)
        vocal_risk = float(hr) > VOCAL_HR_THRESHOLD
    if stretch_dev > 0.12:
        fade = 3.0 if vocal_risk else 2.0
        return {"transition_type": "micro_xfade", "fade_sec": fade,
                "reason": "tempo_mismatch_12pct", "vocal_risk": vocal_risk}
    if route_mode in ("smooth", "rap", "chill"):
        if score2 >= 1.20 and key_d <= 2 and energy_jump < 0.07:
            fade = 8.0 if not vocal_risk else 6.0
            return {"transition_type": "long_xfade", "fade_sec": fade,
                    "reason": "high_score_smooth", "vocal_risk": vocal_risk}
        fade = 5.0 if not vocal_risk else 4.0
        return {"transition_type": "short_xfade", "fade_sec": fade,
                "reason": "default_smooth", "vocal_risk": vocal_risk}
    if energy_jump > 0.20:
        return {"transition_type": "cut", "fade_sec": 0.25,
                "reason": "extreme_energy_jump", "vocal_risk": vocal_risk}
    return {"transition_type": "short_xfade", "fade_sec": 3.0,
            "reason": "default_club", "vocal_risk": vocal_risk}


# ---------------------------------------------------------------------------
# Dwell analysis (v6.6 fix)
# ---------------------------------------------------------------------------
def dwell_analysis(
    route_df: pd.DataFrame,
    policies: List[dict],
    rate_map: Dict[str, float],
) -> Tuple[List[float], List[float], List[dict]]:
    n = len(route_df)
    pre_rolls  = [PRE_ROLL_DEFAULT]  * n
    post_rolls = [POST_ROLL_DEFAULT] * n
    dwell_diag: List[dict] = []

    for i in range(n - 1):
        row_i   = route_df.iloc[i].to_dict()
        row_ip1 = route_df.iloc[i + 1].to_dict()
        if str(row_i["B_path"]) != str(row_ip1["A_path"]):
            continue
        B_path      = str(row_i["B_path"])
        entry_t     = float(row_i["entry_t"])
        next_exit_t = float(row_ip1["exit_t"])
        rate_b      = float(rate_map[B_path])
        fade_i      = float(policies[i]["fade_sec"])
        raw_dwell   = next_exit_t - entry_t

        too_short_bridge = raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_i) * rate_b

        def _bh(pr, pnr):
            bs = entry_t + (pr + fade_i) * rate_b
            be = next_exit_t - pnr * rate_b
            return max(0.0, (be - bs) / rate_b)

        body_default = _bh(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT)
        if body_default >= MIN_BODY_SEC:
            body_sec = body_default; dwell_pass = True
            used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
            reason = "ok_with_defaults"
        else:
            body_min = _bh(MIN_POST_ROLL, MIN_PRE_ROLL)
            if body_min <= 0.5:
                body_sec = body_min; dwell_pass = False
                if too_short_bridge:
                    reason = f"too_short_bridge_{raw_dwell:.2f}s"
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                else:
                    reason = f"unavoidable_{raw_dwell:.2f}s"
                    used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
            else:
                desired_post = raw_dwell / rate_b - MIN_PRE_ROLL - fade_i - DESIRED_BODY_SEC
                desired_post = max(MIN_POST_ROLL, min(POST_ROLL_DEFAULT, desired_post))
                body_w = _bh(desired_post, MIN_PRE_ROLL)
                if body_w >= MIN_BODY_SEC:
                    used_post = desired_post; used_pre = MIN_PRE_ROLL
                    body_sec = body_w; dwell_pass = True
                    reason = f"adjusted_post={desired_post:.1f}s"
                else:
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                    body_sec = body_min; dwell_pass = body_sec >= MIN_BODY_SEC
                    reason = f"min_settings_body={body_sec:.1f}s"
            post_rolls[i]    = used_post
            pre_rolls[i + 1] = used_pre

        dwell_diag.append({
            "step": i + 1, "B_path": B_path,
            "raw_dwell_sec": round(raw_dwell, 3),
            "body_sec": round(body_sec, 2),
            "dwell_pass": dwell_pass,
            "too_short_bridge": too_short_bridge,
            "reason": reason,
        })
    return pre_rolls, post_rolls, dwell_diag


# ---------------------------------------------------------------------------
# Style selection (v6.9 vocal-aware, threshold=0.85)
# ---------------------------------------------------------------------------
def choose_style_v69(row, policy, route_mode, eff_pre, profile, vocal_risk=False):
    stretch_dev   = abs(float(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6))))
    key_dist      = float(row.get("key_distance", 1.0))
    energy_jump   = float(row.get("energy_jump", 0.0))
    score2        = float(row.get("score2", 0.0))
    min_eff_blend = float(profile["single_phrase_min_eff_pre"])

    if eff_pre < 0.3:
        base_style = "phrase_fade"
    elif key_dist == 0.0 and energy_jump > 0.10:
        base_style = "bass_swap"
    elif stretch_dev > 0.12:
        base_style = "filter_fade"
    elif score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_eff_blend:
        base_style = "single_phrase_blend"
    else:
        base_style = "phrase_fade"

    if vocal_risk:
        if base_style == "single_phrase_blend":
            return "phrase_fade"
        if base_style == "bass_swap":
            return "filter_fade"
    return base_style


# ---------------------------------------------------------------------------
# Cursor simulation (no audio I/O)
# ---------------------------------------------------------------------------
def simulate_cursors(
    route_df: pd.DataFrame,
    pre_rolls: List[float],
    post_rolls: List[float],
    policies: List[dict],
    rate_map: Dict[str, float],
    analyses: Optional[Dict],
    route_mode: str = "smooth",
    intro_heard_sec: float = 25.0,
) -> List[dict]:
    """Simulate cursor positions for all transitions, return per-step diagnostics."""
    profile = EXPRESSIVE_PROFILE

    cursors: Dict[str, float] = {}

    def get_cursor(p: str) -> float:
        return cursors.get(p, 0.0)

    def set_cursor(p: str, v: float) -> None:
        cursors[p] = max(cursors.get(p, 0.0), v)

    # Intro: advance cursor for first A-track
    r0      = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[str(r0["A_path"])])
    pre0    = pre_rolls[0]
    intro_end   = max(0.0, float(r0["exit_t"]) - pre0 * rate_a0)
    intro_start = max(0.0, intro_end - intro_heard_sec * rate_a0)
    set_cursor(str(r0["A_path"]), intro_end)

    step_results: List[dict] = []

    for i in range(len(route_df)):
        row    = route_df.iloc[i].to_dict()
        a_path = str(row["A_path"])
        b_path = str(row["B_path"])
        rate_a = float(rate_map[a_path])
        rate_b = float(rate_map[b_path])
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])

        hr_a = float(analyses.get(a_path, {}).get("harmonic_ratio", 0.4)) \
               if analyses else 0.4
        vocal_risk = hr_a > VOCAL_HR_THRESHOLD

        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])
        pol         = policies[i]

        cursor_a      = get_cursor(a_path)
        ideal_a_start = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start       = max(ideal_a_start, cursor_a)
        eff_pre = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0

        style    = choose_style_v69(row=row, policy=pol, route_mode=route_mode,
                                    eff_pre=eff_pre, profile=profile, vocal_risk=vocal_risk)
        base_fade = float(pol["fade_sec"])
        fade_sec  = min(
            base_fade + FADE_DELTA_MAP.get(style, 0.0),
            FADE_MAX_MAP.get(style, 9.0),
        )

        clamped = a_start > ideal_a_start + 0.1

        # Advance A cursor (reads up to a_start + (eff_pre + fade_sec) * rate_a)
        a_orig_end = a_start + (eff_pre + fade_sec) * rate_a
        set_cursor(a_path, a_orig_end)

        # Advance B cursor (crossfade: post_roll_i + fade_sec heard from entry_t)
        b_xfade_end = entry_t + (post_roll_i + fade_sec) * rate_b
        set_cursor(b_path, b_xfade_end)

        # Body of B (if next step uses same B as A)
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if b_path == str(next_row["A_path"]):
                body_end = float(next_row["exit_t"]) - pre_rolls[i + 1] * rate_b
                if body_end > get_cursor(b_path) + 1.0:
                    set_cursor(b_path, body_end)

        precue_eligible = eff_pre >= PRECUE_EFF_PRE_MIN

        step_results.append({
            "step":             i + 1,
            "A_title":          Path(a_path).name[:35],
            "B_title":          Path(b_path).name[:35],
            "exit_t":           round(exit_t, 2),
            "entry_t":          round(entry_t, 2),
            "cursor_a_before":  round(cursor_a, 3),
            "ideal_a_start":    round(ideal_a_start, 3),
            "a_start":          round(a_start, 3),
            "eff_pre":          round(eff_pre, 3),
            "pre_roll_used":    round(pre_roll_i, 2),
            "post_roll_used":   round(post_roll_i, 2),
            "style":            style,
            "fade_sec":         round(fade_sec, 2),
            "cursor_clamped":   clamped,
            "precue_eligible":  precue_eligible,
            "harmonic_ratio_a": round(hr_a, 4),
            "vocal_risk":       vocal_risk,
        })

    return step_results


# ---------------------------------------------------------------------------
# Per-seed scan
# ---------------------------------------------------------------------------
def scan_seed(seed: int, bundle, render_cfg_main) -> dict:
    """Run full analysis for one seed. Returns summary dict."""
    try:
        anchor    = resolve_anchor(bundle.ok_df, seed=seed)
        artifacts = run_selected_anchor_baseline(
            dj=dj, dje=dje, djc=djc, bundle=bundle, anchor=anchor, djm=djm,
            n_tracks=N_ROUTE_TRACKS, topn=TOPN, min_keep=MIN_KEEP,
            retrieval_k=RETRIEVAL_K,
        )
        route_df   = artifacts.route_df
        route_mode = artifacts.route_mode

        policies = [
            choose_transition_policy_musical(
                row.to_dict(), route_mode=route_mode,
                analyses=bundle.analyses if bundle else None)
            for _, row in route_df.iterrows()
        ]

        rates_df = djc.compute_route_rates(route_df)
        rate_map = dict(zip(rates_df["path"].astype(str),
                            rates_df["playback_rate"].astype(float)))

        pre_rolls, post_rolls, dwell_diag = dwell_analysis(
            route_df, policies, rate_map)
        n_pass      = sum(1 for d in dwell_diag if d["dwell_pass"])
        n_too_short = sum(1 for d in dwell_diag if d["too_short_bridge"])

        step_results = simulate_cursors(
            route_df, pre_rolls, post_rolls, policies, rate_map,
            analyses=bundle.analyses if bundle else None,
            route_mode=route_mode,
        )

        n_eligible   = sum(1 for s in step_results if s["precue_eligible"])
        n_steps      = len(step_results)
        n_constrained = sum(1 for s in step_results if s["cursor_clamped"])

        return {
            "seed":          seed,
            "anchor_title":  anchor.title,
            "anchor_genre":  anchor.genre,
            "anchor_tempo":  round(anchor.tempo, 1),
            "n_steps":       n_steps,
            "n_eligible":    n_eligible,
            "n_constrained": n_constrained,
            "n_dwell_pass":  n_pass,
            "n_too_short":   n_too_short,
            "step_results":  step_results,
            "ok":            True,
        }
    except Exception:
        tb = traceback.format_exc()
        return {
            "seed": seed, "ok": False,
            "error": tb.splitlines()[-1],
            "n_eligible": -1, "n_steps": 0,
            "step_results": [],
        }


# ===========================================================================
# MAIN
# ===========================================================================
log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX exists: {SELF_MADE_INDEX.exists()}")
log(f"  seeds: {CANDIDATE_SEEDS[0]}..{CANDIDATE_SEEDS[-1]}  ({len(CANDIDATE_SEEDS)} total)")
log(f"  precue_eligible threshold: eff_pre >= {PRECUE_EFF_PRE_MIN}s")

log("=== STEP 1: bundle ===")
bundle = None; render_cfg_main = None
try:
    smoke_cfg = RegistryBootstrapConfig(
        cache_dir_relative=Path("data") / "registry" / "selfmade_v2_cache",
        out_dir_relative=Path("data") / "registry" / "selfmade_v2_outputs",
        prefer_self_made=True, self_made_only=True,
        self_made_index_path=SELF_MADE_INDEX,
        selfmade_genres=[], limit_tracks=LIMIT_TRACKS, reuse_cache=True,
    )
    analysis_cfg = dj.AnalysisConfig(
        sr_analysis=22050, max_sec_analysis=MAX_SEC_ANALYSIS,
        fade_sec=8.0, candidate_window_sec=48.0, local_context_sec=6.0,
    )
    render_cfg_main = dj.RenderConfig(
        sr=44100, pre_roll_sec=PRE_ROLL_DEFAULT, post_roll_sec=POST_ROLL_DEFAULT,
        fade_sec=4.0, target_peak=0.98,
    )
    bundle = load_registry_bundle(
        dj=dj, dje=dje, project_dir=PROJECT_ROOT,
        analysis_cfg=analysis_cfg, bootstrap_cfg=smoke_cfg,
    )
    log(f"  ok_df: {len(bundle.ok_df)}")
except Exception:
    log(f"  FAIL: {traceback.format_exc().splitlines()[-1]}")

log("=== STEP 2: seed sweep ===")
seed_results: List[dict] = []

if bundle is not None:
    for seed in CANDIDATE_SEEDS:
        log(f"  seed={seed} ...")
        res = scan_seed(seed, bundle, render_cfg_main)
        if res["ok"]:
            n_e = res["n_eligible"]
            n_s = res["n_steps"]
            n_c = res["n_constrained"]
            n_ts = res["n_too_short"]
            try:
                log(f"    [{res['anchor_genre']}] {res['anchor_title'][:30]}  "
                    f"eligible={n_e}/{n_s}  constrained={n_c}  too_short={n_ts}")
            except UnicodeEncodeError:
                log(f"    seed={seed} eligible={n_e}/{n_s}  constrained={n_c}  too_short={n_ts}")
        else:
            log(f"    FAIL: {res.get('error','?')}")
        seed_results.append(res)

log("=== STEP 3: save CSVs ===")

# Seed comparison summary
ok_results = [r for r in seed_results if r["ok"]]
summary_rows = []
for r in ok_results:
    summary_rows.append({
        "seed":          r["seed"],
        "anchor_title":  r["anchor_title"],
        "anchor_genre":  r["anchor_genre"],
        "anchor_tempo":  r.get("anchor_tempo", ""),
        "n_steps":       r["n_steps"],
        "n_eligible":    r["n_eligible"],
        "n_constrained": r["n_constrained"],
        "n_dwell_pass":  r["n_dwell_pass"],
        "n_too_short":   r["n_too_short"],
        "precue_pct":    round(r["n_eligible"] / r["n_steps"] * 100, 1) if r["n_steps"] else 0,
    })
summary_df = pd.DataFrame(summary_rows).sort_values(
    ["n_eligible", "n_too_short"], ascending=[False, True])
summary_path = OUT_TABLES / f"{PREFIX}_seed_comparison.csv"
summary_df.to_csv(summary_path, index=False, encoding="utf-8")
log(f"  saved: {summary_path.name}")

# Per-step detail for ALL seeds
all_step_rows = []
for r in ok_results:
    for s in r["step_results"]:
        row = dict(s)
        row["seed"] = r["seed"]
        row["anchor_title"] = r["anchor_title"]
        all_step_rows.append(row)
if all_step_rows:
    detail_df = pd.DataFrame(all_step_rows)
    detail_path = OUT_TABLES / f"{PREFIX}_per_step_detail.csv"
    detail_df.to_csv(detail_path, index=False, encoding="utf-8")
    log(f"  saved: {detail_path.name}")

# Top-3 per-step breakdown
top3 = summary_df.head(TOP_N_REPORT)
top3_steps: List[dict] = []
for r in ok_results:
    if r["seed"] in top3["seed"].values:
        for s in r["step_results"]:
            row = dict(s)
            row["seed"] = r["seed"]
            top3_steps.append(row)
if top3_steps:
    pd.DataFrame(top3_steps).to_csv(
        OUT_TABLES / f"{PREFIX}_top3_steps.csv", index=False, encoding="utf-8")
    log(f"  saved: {PREFIX}_top3_steps.csv")

log("=== STEP 4: report ===")
elapsed = (datetime.now() - START_TS).total_seconds()
ts_str  = datetime.now().strftime("%Y-%m-%d %H:%M")

# Best seed
best = summary_df.iloc[0] if len(summary_df) > 0 else None

rep = [
    f"# {PREFIX}_report",
    f"",
    f"**Дата:** {ts_str}  **Elapsed:** {elapsed:.0f}s",
    f"",
    f"**Seeds scanned:** {CANDIDATE_SEEDS[0]}..{CANDIDATE_SEEDS[-1]} "
    f"({len(CANDIDATE_SEEDS)} total, {len(ok_results)} successful)",
    f"**Precue eligible condition:** `eff_pre >= {PRECUE_EFF_PRE_MIN}s`",
    f"",
    f"## Seed comparison (sorted by n_eligible desc)",
    f"",
    f"| seed | anchor | genre | tempo | eligible | constrained | dwell_pass | too_short |",
    f"|------|--------|-------|-------|----------|-------------|------------|-----------|",
]
for _, row in summary_df.iterrows():
    try:
        rep.append(
            f"| {int(row['seed'])} | {str(row['anchor_title'])[:28]} "
            f"| {row['anchor_genre']} | {row['anchor_tempo']} "
            f"| **{int(row['n_eligible'])}/{int(row['n_steps'])}** "
            f"| {int(row['n_constrained'])}/{int(row['n_steps'])} "
            f"| {int(row['n_dwell_pass'])}/{int(row['n_steps'])-1} "
            f"| {int(row['n_too_short'])} |"
        )
    except UnicodeEncodeError:
        rep.append(f"| {int(row['seed'])} | [unicode] | ... |")

rep += [
    f"",
    f"## Top-{TOP_N_REPORT} seeds",
    f"",
]
for rank, (_, row) in enumerate(top3.iterrows(), 1):
    seed_i = int(row["seed"])
    r_data = next((r for r in ok_results if r["seed"] == seed_i), None)
    try:
        rep.append(f"### #{rank}: seed={seed_i} — {row['anchor_title']} [{row['anchor_genre']}]")
    except UnicodeEncodeError:
        rep.append(f"### #{rank}: seed={seed_i}")
    rep.append(f"")
    rep.append(f"**precue_eligible: {int(row['n_eligible'])}/{int(row['n_steps'])}**  "
               f"constrained: {int(row['n_constrained'])}/{int(row['n_steps'])}  "
               f"dwell_pass: {int(row['n_dwell_pass'])}/{int(row['n_steps'])-1}  "
               f"too_short: {int(row['n_too_short'])}")
    rep.append(f"")
    if r_data:
        rep.append(f"| step | A_title | eff_pre | style | eligible | clamped |")
        rep.append(f"|------|---------|---------|-------|----------|---------|")
        for s in r_data["step_results"]:
            elig = "**YES**" if s["precue_eligible"] else "no"
            clamp = "YES" if s["cursor_clamped"] else "no"
            try:
                rep.append(
                    f"| {s['step']} | {s['A_title'][:25]} "
                    f"| {s['eff_pre']:.2f}s | {s['style']} "
                    f"| {elig} | {clamp} |"
                )
            except UnicodeEncodeError:
                rep.append(f"| {s['step']} | [unicode] | {s['eff_pre']:.2f}s | {s['style']} | {elig} | {clamp} |")
    rep.append(f"")

if best is not None:
    rep += [
        f"## Conclusion",
        f"",
        f"**Best seed: {int(best['seed'])} — {best['anchor_title']} [{best['anchor_genre']}]**",
        f"",
        f"- precue_eligible: {int(best['n_eligible'])}/{int(best['n_steps'])} "
        f"({best['precue_pct']:.0f}%)",
        f"- constrained steps: {int(best['n_constrained'])}/{int(best['n_steps'])}",
        f"- dwell_pass: {int(best['n_dwell_pass'])}/{int(best['n_steps'])-1}",
        f"- too_short_bridge: {int(best['n_too_short'])}",
        f"",
    ]
    if int(best["n_eligible"]) == int(best["n_steps"]):
        rep.append(f"Seed {int(best['seed'])} achieves **7/7 precue coverage** — "
                   f"no dwell-constrained steps in this route.")
    else:
        rep.append(
            f"No seed in range {CANDIDATE_SEEDS[0]}..{CANDIDATE_SEEDS[-1]} achieves 7/7 "
            f"precue coverage. Best is {int(best['n_eligible'])}/{int(best['n_steps'])}."
        )

rep_path = OUT_REPORTS / f"{PREFIX}_report.md"
rep_path.write_text("\n".join(rep), encoding="utf-8")
log(f"  report saved: {rep_path.name}")

log_path = OUT_REPORTS / f"{PREFIX}_runtime_log.md"
log_path.write_text("\n".join(LOG), encoding="utf-8")

# ---------------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------------
print()
print("=" * 65)
print(f"  {PREFIX.upper()}: RESULTS")
print("=" * 65)
print(f"  Seeds scanned: {len(CANDIDATE_SEEDS)}  |  OK: {len(ok_results)}")
print(f"  Precue threshold: eff_pre >= {PRECUE_EFF_PRE_MIN}s")
print()
print(f"  {'rank':<5} {'seed':<6} {'eligible':>9} {'constr':>7} {'too_short':>10}  anchor")
print(f"  {'-'*5} {'-'*6} {'-'*9} {'-'*7} {'-'*10}  {'-'*30}")
for rank, (_, row) in enumerate(summary_df.head(10).iterrows(), 1):
    try:
        title_s = str(row["anchor_title"])[:30]
    except Exception:
        title_s = "?"
    n_s = int(row["n_steps"])
    try:
        print(f"  {rank:<5} {int(row['seed']):<6} "
              f"{int(row['n_eligible'])}/{n_s:>1}{'*' if int(row['n_eligible'])==n_s else ' ':>6} "
              f"{int(row['n_constrained'])}/{n_s:>6} "
              f"{int(row['n_too_short']):>10}  {title_s}")
    except UnicodeEncodeError:
        print(f"  {rank:<5} seed={int(row['seed'])} eligible={int(row['n_eligible'])}/{n_s}")

print()
if best is not None:
    try:
        print(f"  Best seed: {int(best['seed'])} — {best['anchor_title']}")
    except UnicodeEncodeError:
        print(f"  Best seed: {int(best['seed'])}")
    print(f"  Precue eligible: {int(best['n_eligible'])}/{int(best['n_steps'])}")

print()
print("  Output files:")
for f in [
    OUT_TABLES  / f"{PREFIX}_seed_comparison.csv",
    OUT_TABLES  / f"{PREFIX}_per_step_detail.csv",
    OUT_TABLES  / f"{PREFIX}_top3_steps.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    try:
        print(f"    {'+'if f.exists() else 'x'} {f}")
    except UnicodeEncodeError:
        pass
