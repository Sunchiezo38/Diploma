"""
run_selfmade_transition_v6_5_cursor_analysis.py

Диагностика cursor-clamp на steps 3 и 4.
Не рендерит аудио — только симулирует позиции курсоров через весь маршрут.

Для каждого шага выводит:
  - exit_t, entry_t, rate_a
  - cursor_a_before: позиция курсора A до шага (наследована от предыдущих шагов)
  - ideal_a_start: exit_t - pre_roll * rate_a (желаемая начальная позиция)
  - a_start: max(ideal, cursor) — реальная начальная позиция
  - eff_pre: (exit_t - a_start) / rate_a
  - clamp_sec: a_start - ideal_a_start (насколько сдвинуто)
  - clamped: bool
  - clamp_cause: объяснение причины (какой предыдущий шаг оставил курсор так высоко)
  - raw_dwell: только для bridge-треков (B[i] == A[i+1])
  - body_sec: доступный body для bridge-треков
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
# Config (same as v6.x)
# ---------------------------------------------------------------------------
LIMIT_TRACKS      = 60
MAX_SEC_ANALYSIS  = 90.0
ANCHOR_SEED       = 42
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

SELF_MADE_INDEX = REGISTRY_DIR / "self_made_inspect_v1" / "index_selfmade.csv"
PREFIX          = "selfmade_transition_v6_5"
OUT_TABLES  = PROJECT_ROOT / "outputs" / "tables"
OUT_REPORTS = PROJECT_ROOT / "reports"
for _d in [OUT_TABLES, OUT_REPORTS]:
    _d.mkdir(parents=True, exist_ok=True)

LOG: list = []
STATUS: dict = {}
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
# Policies (same as v6.x)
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
        vocal_risk = float(hr) > 0.60
    if stretch_dev > 0.12:
        fade = 3.0 if vocal_risk else 2.0
        return {"transition_type": "micro_xfade", "fade_sec": fade, "vocal_risk": vocal_risk}
    if route_mode in ("smooth", "rap", "chill"):
        if score2 >= 1.20 and key_d <= 2 and energy_jump < 0.07:
            fade = 8.0 if not vocal_risk else 6.0
            return {"transition_type": "long_xfade", "fade_sec": fade, "vocal_risk": vocal_risk}
        fade = 5.0 if not vocal_risk else 4.0
        return {"transition_type": "short_xfade", "fade_sec": fade, "vocal_risk": vocal_risk}
    if energy_jump > 0.20:
        return {"transition_type": "cut", "fade_sec": 0.25, "vocal_risk": vocal_risk}
    return {"transition_type": "short_xfade", "fade_sec": 3.0, "vocal_risk": vocal_risk}


# ---------------------------------------------------------------------------
# Dwell analysis (same as v6.x)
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
        B_title     = Path(B_path).name
        entry_t     = float(row_i["entry_t"])
        next_exit_t = float(row_ip1["exit_t"])
        rate_b      = float(rate_map[B_path])
        fade_i      = float(policies[i]["fade_sec"])
        raw_dwell   = next_exit_t - entry_t

        def _bh(pr, pnr):
            bs = entry_t + (pr + fade_i) * rate_b
            be = next_exit_t - pnr * rate_b
            return max(0.0, (be - bs) / rate_b)

        body_default = _bh(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT)
        if body_default >= MIN_BODY_SEC:
            body_sec = body_default; dwell_pass = True
            bridge_only = False; reason = "ok_with_defaults"
            used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
        else:
            body_min = _bh(MIN_POST_ROLL, MIN_PRE_ROLL)
            if body_min <= 0.5:
                body_sec = body_min; dwell_pass = False
                bridge_only = True
                reason = f"unavoidable_bridge_raw_dwell={raw_dwell:.2f}s"
                used_post = POST_ROLL_DEFAULT; used_pre = PRE_ROLL_DEFAULT
            else:
                desired_post = raw_dwell / rate_b - MIN_PRE_ROLL - fade_i - DESIRED_BODY_SEC
                desired_post = max(MIN_POST_ROLL, min(POST_ROLL_DEFAULT, desired_post))
                body_w = _bh(desired_post, MIN_PRE_ROLL)
                if body_w >= MIN_BODY_SEC:
                    used_post = desired_post; used_pre = MIN_PRE_ROLL
                    body_sec = body_w; dwell_pass = True
                    bridge_only = False
                    reason = f"adjusted_post={desired_post:.1f}s_pre={MIN_PRE_ROLL:.1f}s"
                else:
                    used_post = MIN_POST_ROLL; used_pre = MIN_PRE_ROLL
                    body_sec = body_min; dwell_pass = body_sec >= MIN_BODY_SEC
                    bridge_only = body_sec < 1.0
                    reason = f"min_settings_body={body_sec:.1f}s"
            post_rolls[i]     = used_post
            pre_rolls[i + 1]  = used_pre

        body_min_check = _bh(MIN_POST_ROLL, MIN_PRE_ROLL)
        dwell_diag.append({
            "step": i+1, "track_title": B_title[:40], "track_path": B_path,
            "entry_t": round(entry_t, 3), "next_exit_t": round(next_exit_t, 3),
            "raw_dwell_sec": round(raw_dwell, 3),
            "body_sec_default": round(_bh(POST_ROLL_DEFAULT, PRE_ROLL_DEFAULT), 2),
            "body_sec": round(body_sec, 2),
            "post_roll_used": round(used_post, 2),
            "pre_roll_next_used": round(used_pre, 2),
            "bridge_only_track": bridge_only,
            "unavoidable": (body_min_check <= 0.5),
            "dwell_pass": dwell_pass, "reason": reason,
        })
    return pre_rolls, post_rolls, dwell_diag


# ---------------------------------------------------------------------------
# Style selector (same as v6.x) — needed for fade_sec computation
# ---------------------------------------------------------------------------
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

def choose_style_v61(row, policy, route_mode, eff_pre, profile):
    stretch_dev = abs(float(np.log2(max(float(row.get("stretch_ratio", 1.0)), 1e-6))))
    key_dist    = float(row.get("key_distance", 1.0))
    energy_jump = float(row.get("energy_jump", 0.0))
    score2      = float(row.get("score2", 0.0))
    min_eff_blend = float(profile["single_phrase_min_eff_pre"])
    if eff_pre < 0.3:
        return "phrase_fade"
    if key_dist == 0.0 and energy_jump > 0.10:
        return "bass_swap"
    if stretch_dev > 0.12:
        return "filter_fade"
    if score2 >= 1.20 and key_dist <= 2 and energy_jump < 0.05 and eff_pre >= min_eff_blend:
        return "single_phrase_blend"
    return "phrase_fade"


# ---------------------------------------------------------------------------
# Cursor simulation (dry-run — no audio I/O)
# ---------------------------------------------------------------------------
def simulate_cursors(
    route_df: pd.DataFrame,
    policies: List[dict],
    rate_map: Dict[str, float],
    pre_rolls: List[float],
    post_rolls: List[float],
    intro_heard_sec: float = 25.0,
) -> List[dict]:
    """
    Simulate cursor positions exactly as render_v6x does, without reading audio.
    Returns one diagnostic dict per step.
    """
    profile = EXPRESSIVE_PROFILE
    fade_delta_map = {
        "phrase_fade":         float(profile["fade_delta_phrase"]),
        "filter_fade":         float(profile["fade_delta_filter"]),
        "bass_swap":           float(profile["fade_delta_bass"]),
        "single_phrase_blend": float(profile["fade_delta_blend"]),
    }
    fade_max_map = {
        "phrase_fade":         float(profile["fade_max_phrase"]),
        "filter_fade":         float(profile["fade_max_filter"]),
        "bass_swap":           float(profile["fade_max_bass"]),
        "single_phrase_blend": float(profile["fade_max_blend"]),
    }

    cursors: Dict[str, float] = {}
    def get_cursor(p):    return cursors.get(str(p), 0.0)
    def set_cursor(p, v): cursors[str(p)] = max(cursors.get(str(p), 0.0), v)

    # INTRO: advance cursor for A_path of step 0
    r0 = route_df.iloc[0].to_dict()
    rate_a0 = float(rate_map[r0["A_path"]])
    pre0 = pre_rolls[0]
    intro_end   = max(0.0, float(r0["exit_t"]) - pre0 * rate_a0)
    intro_start = max(0.0, intro_end - intro_heard_sec * rate_a0)
    set_cursor(r0["A_path"], intro_end)

    diag_rows: List[dict] = []

    for i in range(len(route_df)):
        row     = route_df.iloc[i].to_dict()
        rate_a  = float(rate_map[row["A_path"]])
        rate_b  = float(rate_map[row["B_path"]])
        exit_t  = float(row["exit_t"])
        entry_t = float(row["entry_t"])
        a_title = Path(str(row["A_path"])).name
        b_title = Path(str(row["B_path"])).name
        score2  = float(row.get("score2", 0.0))

        pre_roll_i  = float(pre_rolls[i])
        post_roll_i = float(post_rolls[i])

        cursor_a_before = get_cursor(row["A_path"])
        ideal_a_start   = max(0.0, exit_t - pre_roll_i * rate_a)
        a_start         = max(ideal_a_start, cursor_a_before)
        eff_pre         = (exit_t - a_start) / rate_a if exit_t >= a_start else 0.0
        clamp_sec       = a_start - ideal_a_start
        clamped         = clamp_sec > 0.1

        # Determine what style would be chosen (eff_pre matters)
        pol = policies[i]
        style = choose_style_v61(row, pol, "smooth", eff_pre, profile)
        base_fade = float(pol["fade_sec"])
        fade_sec  = min(base_fade + fade_delta_map.get(style, 0.0),
                        fade_max_map.get(style, 9.0))

        # Advance A cursor
        a_heard    = eff_pre + fade_sec
        a_orig_end = a_start + a_heard * rate_a
        set_cursor(row["A_path"], a_orig_end)

        # Advance B cursor (post-roll + fade)
        cursor_b_before = get_cursor(row["B_path"])
        b_heard    = post_roll_i + fade_sec
        b_orig_end = entry_t + b_heard * rate_b
        set_cursor(row["B_path"], b_orig_end)

        # Determine clamp cause
        clamp_cause = ""
        if clamped:
            # Find which previous step caused the cursor to be this high
            # The cursor for A_path was set when A_path appeared as B_path in a prior step
            # or as A_path in an earlier transition
            for j in range(i):
                prev_row = route_df.iloc[j].to_dict()
                if str(prev_row["B_path"]) == str(row["A_path"]):
                    clamp_cause += (f"step{j+1}_used_{a_title[:16]}_as_B "
                                    f"(post_roll={post_rolls[j]:.1f}s+fade={policies[j]['fade_sec']:.1f}s); ")
                if str(prev_row["A_path"]) == str(row["A_path"]):
                    clamp_cause += (f"step{j+1}_used_{a_title[:16]}_as_A; ")
            if not clamp_cause:
                clamp_cause = f"cursor_from_intro_or_unknown ({cursor_a_before:.2f}s)"

        # Body window (bridge track)
        body_available   = 0.0
        raw_dwell        = 0.0
        is_bridge        = False
        body_blocked_why = ""
        if i < len(route_df) - 1:
            next_row = route_df.iloc[i + 1].to_dict()
            if str(row["B_path"]) == str(next_row["A_path"]):
                is_bridge    = True
                raw_dwell    = float(next_row["exit_t"]) - entry_t
                body_start   = get_cursor(row["B_path"])  # after B has been advanced above
                body_end     = float(next_row["exit_t"]) - pre_rolls[i + 1] * rate_b
                body_available = max(0.0, (body_end - body_start) / rate_b) if rate_b > 0 else 0.0
                if body_available < 1.0:
                    body_blocked_why = (
                        f"body_start={body_start:.2f}s > body_end={body_end:.2f}s "
                        f"(cursor advanced by post_roll={post_roll_i:.1f}s+fade={fade_sec:.1f}s={b_heard:.1f}s heard; "
                        f"raw_dwell={raw_dwell:.2f}s)"
                    )

        diag_rows.append({
            "step":              i + 1,
            "A_title":           a_title[:40],
            "B_title":           b_title[:40],
            "A_path":            str(row["A_path"]),
            "B_path":            str(row["B_path"]),
            "exit_t":            round(exit_t, 3),
            "entry_t":           round(entry_t, 3),
            "rate_a":            round(rate_a, 4),
            "rate_b":            round(rate_b, 4),
            "pre_roll_used":     round(pre_roll_i, 2),
            "post_roll_used":    round(post_roll_i, 2),
            "cursor_a_before":   round(cursor_a_before, 3),
            "ideal_a_start":     round(ideal_a_start, 3),
            "a_start":           round(a_start, 3),
            "eff_pre_sec":       round(eff_pre, 3),
            "clamp_sec":         round(clamp_sec, 3),
            "clamped":           clamped,
            "clamp_cause":       clamp_cause.strip("; ") if clamped else "none",
            "chosen_style":      style,
            "fade_sec":          round(fade_sec, 2),
            "a_orig_end":        round(a_orig_end, 3),
            "b_orig_end":        round(b_orig_end, 3),
            "is_bridge":         is_bridge,
            "raw_dwell_sec":     round(raw_dwell, 3) if is_bridge else "",
            "body_available_sec": round(body_available, 3) if is_bridge else "",
            "body_blocked_why":  body_blocked_why,
            "score2":            round(score2, 4),
            "energy_jump":       round(float(row.get("energy_jump", 0)), 4),
        })

    return diag_rows


# ===========================================================================
# MAIN
# ===========================================================================

log("=== PRE-CHECK ===")
log(f"  SELF_MADE_INDEX: {SELF_MADE_INDEX}  exists={SELF_MADE_INDEX.exists()}")
log("  Mode: cursor simulation only — no audio rendering")

log("=== STEP 1: bundle ===")
bundle = None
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
    STATUS["bundle"] = f"OK ({len(bundle.ok_df)}/60)"
except Exception:
    tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
    STATUS["bundle"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 2: anchor ===")
anchor = None
if bundle is not None:
    try:
        anchor = resolve_anchor(bundle.ok_df, seed=ANCHOR_SEED)
        log(f"  [{anchor.genre}] {anchor.title}  tempo={anchor.tempo:.1f}")
        STATUS["anchor"] = f"OK: {anchor.title}"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["anchor"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 3: route ===")
artifacts = None
if anchor is not None and bundle is not None:
    try:
        artifacts = run_selected_anchor_baseline(
            dj=dj, dje=dje, djc=djc, bundle=bundle, anchor=anchor, djm=djm,
            n_tracks=N_ROUTE_TRACKS, topn=TOPN, min_keep=MIN_KEEP, retrieval_k=RETRIEVAL_K,
        )
        rdf = artifacts.route_df
        log(f"  {len(rdf)} transitions, mode={artifacts.route_mode}")
        STATUS["route"] = f"OK ({len(rdf)} transitions)"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["route"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 4: policies ===")
policies_list: List[dict] = []
if artifacts is not None:
    for _, row in artifacts.route_df.iterrows():
        policies_list.append(choose_transition_policy_musical(
            row.to_dict(), route_mode=artifacts.route_mode,
            analyses=bundle.analyses if bundle else None))

log("=== STEP 5: dwell analysis ===")
pre_rolls_final:  List[float] = [PRE_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
post_rolls_final: List[float] = [POST_ROLL_DEFAULT] * (len(artifacts.route_df) if artifacts else 0)
dwell_diag_rows:  List[dict]  = []
if artifacts is not None and len(policies_list) > 0:
    try:
        rates_pre = djc.compute_route_rates(artifacts.route_df)
        rm_pre    = dict(zip(rates_pre["path"], rates_pre["playback_rate"]))
        pre_rolls_final, post_rolls_final, dwell_diag_rows = dwell_analysis(
            artifacts.route_df, policies_list, rm_pre)
        n_pass = sum(1 for d in dwell_diag_rows if d["dwell_pass"])
        log(f"  bridge: {len(dwell_diag_rows)}  pass: {n_pass}")
        STATUS["dwell"] = f"OK ({n_pass}/{len(dwell_diag_rows)} pass)"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["dwell"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 6: cursor simulation ===")
cursor_diag: List[dict] = []
if artifacts is not None and len(policies_list) > 0:
    try:
        rates_df = djc.compute_route_rates(artifacts.route_df)
        rate_map = dict(zip(rates_df["path"], rates_df["playback_rate"]))
        cursor_diag = simulate_cursors(
            route_df=artifacts.route_df,
            policies=policies_list,
            rate_map=rate_map,
            pre_rolls=pre_rolls_final,
            post_rolls=post_rolls_final,
            intro_heard_sec=25.0,
        )
        n_clamped = sum(1 for d in cursor_diag if d["clamped"])
        log(f"  steps simulated: {len(cursor_diag)}  clamped: {n_clamped}")
        for d in cursor_diag:
            clamped_tag = "[CLAMPED]" if d["clamped"] else ""
            body_tag    = f"  body={d['body_available_sec']:.2f}s" if d["is_bridge"] else ""
            try:
                log(f"  step {d['step']:2d}  [{d['chosen_style']:<22}] {clamped_tag}"
                    f"  eff_pre={d['eff_pre_sec']:.2f}s  clamp={d['clamp_sec']:.2f}s"
                    f"  cursor_before={d['cursor_a_before']:.2f}s"
                    f"  ideal={d['ideal_a_start']:.2f}s{body_tag}")
            except UnicodeEncodeError:
                pass
        STATUS["cursor_sim"] = f"OK ({len(cursor_diag)} steps, {n_clamped} clamped)"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL:\n{tb}")
        STATUS["cursor_sim"] = f"FAIL: {tb.splitlines()[-1]}"

log("=== STEP 7: save CSVs ===")
if artifacts is not None:
    try:
        artifacts.route_df.to_csv(
            OUT_TABLES / f"{PREFIX}_route.csv", index=False, encoding="utf-8")
        STATUS["route_csv"] = "OK"
    except Exception:
        STATUS["route_csv"] = "FAIL"

if cursor_diag:
    try:
        cd_df = pd.DataFrame(cursor_diag)
        cd_df.to_csv(OUT_TABLES / f"{PREFIX}_cursor_analysis.csv",
                     index=False, encoding="utf-8")
        log(f"  cursor_analysis: {len(cd_df)} rows")
        STATUS["cursor_csv"] = "OK"
    except Exception:
        tb = traceback.format_exc(); log(f"  FAIL: {tb.splitlines()[-1]}")
        STATUS["cursor_csv"] = "FAIL"

if dwell_diag_rows:
    try:
        pd.DataFrame(dwell_diag_rows).to_csv(
            OUT_TABLES / f"{PREFIX}_dwell_diagnostics.csv", index=False, encoding="utf-8")
        STATUS["dwell_csv"] = "OK"
    except Exception:
        STATUS["dwell_csv"] = "FAIL"

pd.DataFrame([{"key": k, "value": v} for k, v in STATUS.items()]).to_csv(
    OUT_TABLES / f"{PREFIX}_status.csv", index=False, encoding="utf-8")

log("=== STEP 8: report ===")

def _overall():
    vals = list(STATUS.values())
    if any(v.startswith("FAIL") for v in vals): return "PARTIAL"
    if all(v.startswith("OK") for v in vals): return "READY"
    return "PARTIAL"

overall = _overall()
ts      = datetime.now().strftime("%Y-%m-%d %H:%M")
elapsed = (datetime.now() - START_TS).total_seconds()

clamped_steps = [d for d in cursor_diag if d["clamped"]]
free_steps    = [d for d in cursor_diag if not d["clamped"]]

rep = [
    f"# {PREFIX}_cursor_analysis_report\n",
    f"**Дата:** {ts}  **Статус:** `{overall}`  **Elapsed:** {elapsed:.0f}s\n",
    "",
    "## Вопрос\n",
    "Почему steps 3 и 4 cursor-clamped?\n",
    "Что именно блокирует pre-roll на этих шагах?\n",
    "",
    "## Ответ: механизм cursor-clamp\n",
    "Курсор `cursors[path]` монотонно возрастает — он фиксирует крайнюю правую позицию,",
    "до которой трек уже был воспроизведён. Если на следующем шаге тот же трек",
    "нужен как A-сторона, а ideal_a_start < cursor, используется cursor: eff_pre сокращается.\n",
    "",
    "## Все шаги: summary\n",
    "| step | A | B | eff_pre | clamp_sec | cursor_before | ideal_start | style | clamped |",
    "|------|---|---|---------|-----------|---------------|-------------|-------|---------|",
]
for d in cursor_diag:
    rep.append(
        f"| {d['step']} | {d['A_title'][:16]} | {d['B_title'][:16]} "
        f"| {d['eff_pre_sec']:.2f}s | {d['clamp_sec']:.2f}s "
        f"| {d['cursor_a_before']:.2f}s | {d['ideal_a_start']:.2f}s "
        f"| {d['chosen_style']} | {'**YES**' if d['clamped'] else 'no'} |"
    )

rep += [
    "",
    "## Детальный разбор clamped шагов\n",
]
for d in clamped_steps:
    rep += [
        f"### Step {d['step']}: {d['A_title'][:30]} → {d['B_title'][:30]}\n",
        f"- **exit_t**: {d['exit_t']}s  **entry_t**: {d['entry_t']}s",
        f"- **rate_a**: {d['rate_a']}  (playback speedup factor)",
        f"- **pre_roll_used**: {d['pre_roll_used']}s",
        f"- **ideal_a_start**: {d['ideal_a_start']:.3f}s  (= exit_t - pre_roll * rate_a)",
        f"- **cursor_a_before**: {d['cursor_a_before']:.3f}s  ← курсор уже здесь",
        f"- **clamp_sec**: {d['clamp_sec']:.3f}s  (cursor опережает ideal на столько)",
        f"- **a_start** (used): {d['a_start']:.3f}s",
        f"- **eff_pre** (actual): {d['eff_pre_sec']:.3f}s  (вместо {d['pre_roll_used']:.1f}s)",
        f"- **Причина clamp**: {d['clamp_cause']}",
        "",
    ]
    if d["is_bridge"]:
        rep += [
            f"- **Это bridge-трек**: raw_dwell={d['raw_dwell_sec']}s",
            f"- **body_available**: {d['body_available_sec']}s",
        ]
        if d["body_blocked_why"]:
            rep += [f"- **Body blocked**: {d['body_blocked_why']}", ""]

rep += [
    "",
    "## Вывод\n",
    "| step | причина |",
    "|------|---------|",
]
for d in clamped_steps:
    cause_short = d["clamp_cause"][:120] if d["clamp_cause"] else "unknown"
    rep.append(f"| {d['step']} ({d['A_title'][:20]}) | {cause_short} |")

rep += [
    "",
    "## Возможные решения (не реализованы в v6.5)\n",
    "| Подход | Эффект | Риск |",
    "|--------|--------|------|",
    "| Уменьшить post_roll шага, предшествующего clamped | Освободить pre-roll следующего шага | Короткий body у bridge-трека |",
    "| Уменьшить fade_sec на clamped шаге | Нужен меньший eff_pre | Короче crossfade |",
    "| Route-layer: заменить bridge-трек с коротким raw_dwell | Убрать constraint | Нарушает стабильность маршрута |",
    "| Принять как render-layer constraint | Ничего не менять | Нет |",
    "",
    "## Status\n",
    "| key | value |", "|-----|-------|",
]
for k, v in STATUS.items():
    rep.append(f"| {k} | {v} |")

try:
    (OUT_REPORTS / f"{PREFIX}_report.md").write_text("\n".join(rep), encoding="utf-8")
    (OUT_REPORTS / f"{PREFIX}_runtime_log.md").write_text("\n".join(LOG), encoding="utf-8")
    log("  report saved")
except Exception:
    log(f"  WARN: {traceback.format_exc().splitlines()[-1]}")

# ---------------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------------
print()
print("=" * 65)
print(f"  SELFMADE TRANSITION V6.5 CURSOR ANALYSIS: {overall}")
print("=" * 65)
for k, v in STATUS.items():
    try: print(f"  + {k:<18}: {v}")
    except: pass

print()
print("  Per-step cursor summary:")
print(f"  {'step':>4}  {'A (short)':20}  {'eff_pre':>8}  {'clamp':>8}  {'cursor_before':>14}  {'ideal_start':>12}  {'style':22}  clamped")
print(f"  {'-'*4}  {'-'*20}  {'-'*8}  {'-'*8}  {'-'*14}  {'-'*12}  {'-'*22}  -------")
for d in cursor_diag:
    try:
        flag = "  *** CLAMPED ***" if d["clamped"] else ""
        print(f"  {d['step']:>4}  {d['A_title'][:20]:20}  {d['eff_pre_sec']:>7.2f}s  {d['clamp_sec']:>7.2f}s  "
              f"{d['cursor_a_before']:>13.3f}s  {d['ideal_a_start']:>11.3f}s  {d['chosen_style']:22}{flag}")
    except UnicodeEncodeError:
        pass

print()
print("  Clamped steps detail:")
for d in clamped_steps:
    try:
        print(f"\n  Step {d['step']}: {d['A_title'][:30]} → {d['B_title'][:30]}")
        print(f"    exit_t={d['exit_t']}s  rate_a={d['rate_a']}")
        print(f"    ideal_a_start  = exit_t - {d['pre_roll_used']:.1f}s * rate_a = {d['ideal_a_start']:.3f}s")
        print(f"    cursor_a_before= {d['cursor_a_before']:.3f}s  (cursor is AHEAD by {d['clamp_sec']:.3f}s)")
        print(f"    a_start (used) = {d['a_start']:.3f}s")
        print(f"    eff_pre (got)  = {d['eff_pre_sec']:.3f}s  (wanted {d['pre_roll_used']:.1f}s)")
        print(f"    Cause: {d['clamp_cause'][:120]}")
        if d["is_bridge"] and d["body_blocked_why"]:
            print(f"    Bridge: raw_dwell={d['raw_dwell_sec']}s  body_available={d['body_available_sec']}s")
            print(f"    Body blocked: {d['body_blocked_why'][:120]}")
    except UnicodeEncodeError:
        pass

print()
print("  Output files:")
for f in [
    OUT_TABLES  / f"{PREFIX}_cursor_analysis.csv",
    OUT_TABLES  / f"{PREFIX}_dwell_diagnostics.csv",
    OUT_TABLES  / f"{PREFIX}_route.csv",
    OUT_TABLES  / f"{PREFIX}_status.csv",
    OUT_REPORTS / f"{PREFIX}_report.md",
    OUT_REPORTS / f"{PREFIX}_runtime_log.md",
]:
    try: print(f"    {'+'if f.exists() else 'x'} {f}")
    except UnicodeEncodeError: pass
