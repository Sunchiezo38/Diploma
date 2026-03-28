# Recon: All Project Directories — 2026-03-28

## 1. E:\Diплом_Claude (main working repo)

### Git log (36 commits)

```
325d959 fix: all segment joins via OLA — eliminate gap clicks (v2)
991e7ac feat: enhanced render — LUFS normalization, beat-locked exits, vocal pause, energy arc
5d9ec97 fix: body cursor uses b_read_from instead of entry_t — seamless trans_b→body join
ad7d55c fix: OLA 10ms→200ms + half-seg clamp in slowed_reverb render
c70c9fa feat: Schroeder reverb (4 comb+2 allpass) — slowed_090 × 3 variants
e577f93 feat: predefense presentation (12 slides, dark theme, python-pptx)
b31fe9b feat: slowed_reverb render — 3 variants (light/medium/heavy) on slowed_085 base
e0f053e feat: slowed_render seed=54 — 3 variants (090/085/075), all PASS
72959c4 feat: visualize_route seed=54 — energy arc + transition map (2 figures)
581a4b0 feat: update choose_effect thresholds — effects=5/7, dur=291s, cont=PASS
db151d9 feat: dj_effects_engine + render_with_effects — effects=3/7, dur=291s, cont=PASS
e5c6cd5 docs: session_summary_final — structure_aware_v2 + track_structure complete
d25a008 feat: structure_aware_v2 smart drop — drop=5/7, dur=291s, cont=PASS
cb9f47a feat: structure_aware_transitions — drop=4/7, duration 291s→216s, cont=PASS
9447b53 feat: track_structure_analysis — 466 tracks, 0 errors, avg DR=7.7dB
7508368 feat: v6.15 full benchmark + final reports — seed=54 production winner (7/7 precue)
2cd5732 feat: add v6.13 seed sweep for full precue coverage (seeds 43-60)
8f4049e feat: add v6.12 fade_trim experiment (seed=43)
b2f4354 feat: add v6.11 vocal-final with optimised hr threshold=0.85
f8ec2af feat: add v6.10 HR threshold sweep analysis
56246d2 feat: add v6.9 vocal-aware style selection (seed=43)
94cd020 docs: experiment summary v6.0-v6.8 — production candidate v6.8 seed=43
087cccd feat: v6.8 best route seed43 — baseline vs precue_subtle, dwell 6/6, precue 5/7
e3ec902 feat: v6.7 route reopt — seed43 clean route, 0 too_short_bridge, 6/6 dwell
ffde0e6 feat: v6.6 short-dwell fix — too_short_bridge limits post_roll to MIN_POST_ROLL
155df56 feat: v6.5 cursor analysis — step4 unavoidable, steps3+7 dwell-constrained
5c25749 feat: add v6.1 style lab artifacts — balanced/expressive/bold
44db212 feat: v6.4 final production candidate — precue_subtle, continuity PASS, 4/7 steps
4504e1d feat: v6.3 precue threshold relaxed 1.10→0.90, firm_relaxed on 4/7 steps
22433c4 feat: add v6.2 pre-cue softening — 3 variants, continuity PASS, RuntimeWarning fixed
cba6315 feat(render): add v6.1 controlled DJ style lab with balanced expressive bold variants
3bf17f0 feat(render): add v6 DJ-style transition layer over continuity, dwell and seam fixes
e78f16c feat(render): stabilize self-made mix pipeline with continuity, dwell and seam fixes
dfb114a fix: migrate context and anchors into active workspace
3bf05f6 fix: make first module batch compatible with python 3.8
45aa576 chore: bootstrap project layout
b4f37e9 Add initial gitignore
8c341e1 Initial commit
```

### Scripts (36 files)

```
dj_continuous_route.py          dj_effects_engine.py
dj_experiments.py               dj_metrics.py
gen_predefense_pptx.py          preflight_core.py
route_dj_core.py                run_baseline_smoke.py
run_enhanced_render.py          run_render_with_effects.py
run_segment_structure_analysis.py
run_selfmade_baseline_smoke.py
run_selfmade_transition_aware_smoke.py
run_selfmade_transition_v3_continuity_fix.py
run_selfmade_transition_v4_dwell_fix.py
run_selfmade_transition_v5_post_entry_fix.py
run_selfmade_transition_v6_1_style_lab.py
run_selfmade_transition_v6_10_hr_threshold.py
run_selfmade_transition_v6_11_vocal_final.py
run_selfmade_transition_v6_12_fade_trim.py
run_selfmade_transition_v6_13_full_precue_search.py
run_selfmade_transition_v6_15_full_benchmark.py
run_selfmade_transition_v6_2_precue_softening.py
run_selfmade_transition_v6_3_precue_threshold.py
run_selfmade_transition_v6_4_final_candidate.py
run_selfmade_transition_v6_5_cursor_analysis.py
run_selfmade_transition_v6_6_short_dwell_fix.py
run_selfmade_transition_v6_7_route_reopt.py
run_selfmade_transition_v6_8_best_route.py
run_selfmade_transition_v6_9_vocal_aware.py
run_selfmade_transition_v6_dj_styles.py
run_slowed_render.py            run_slowed_reverb_render.py
run_structure_aware_transitions.py
run_structure_aware_v2.py       visualize_route.py
```

### WAV renders (54 files)

```
baseline_smoke.wav
effect_drum_roll.wav / effect_impact.wav / effect_riser.wav
effect_vinyl_scratch.wav / effect_whoosh.wav
selfmade_baseline_smoke.wav
selfmade_enhanced_seed54.wav          (v1, 181s)
selfmade_enhanced_v2_seed54.wav       (v2, 180s, all-OLA)
selfmade_slowed_075_seed54.wav
selfmade_slowed_085_seed54.wav / selfmade_slowed_090_seed54.wav
selfmade_slowed_085_reverb_{light,medium,heavy}_seed54.wav
selfmade_slowed_090_reverb_{light,medium,heavy}_seed54.wav        (v1)
selfmade_slowed_090_reverb_{light,medium,heavy}_v2_seed54.wav     (v2)
selfmade_slowed_090_reverb_{light,medium,heavy}_v3_seed54.wav     (v3)
selfmade_transition_effects_seed54.wav
selfmade_transition_structure_aware_precue_subtle.wav
selfmade_transition_structure_v2_precue_subtle.wav
selfmade_transition_v2..v6.wav
selfmade_transition_v6_1_{balanced,bold,expressive}.wav
selfmade_transition_v6_{2..9,10..13,15}_*.wav
```

### Reports (57 files)

Experiment reports + runtime logs for every version (v2 through v6.15),
plus: experiment_summary.md, final_benchmark.md, session_summary_final.md,
selfmade_enhanced_report_seed54.md, selfmade_slowed_report_seed54.md,
selfmade_slowed_reverb_report_seed54.md, track_structure_report.md,
diploma_ready_checklist.md, preflight_core_report.md.

---

## 2. E:\codex\codex (Codex agent workspace)

**Not a git repo.** Standalone artifacts directory.

### Python files (7)

```
audio_enhancement_pipeline.py
audio_enhancement_pipeline_v2.py
outro_integration_patch.py
render_v6_11_outro_patched.py
render_v6_outro_integrated.py
render_v7_enhanced.py
render_with_outro_patch_test.py
segment_detection_prototype.py
```

### Markdown files (20+)

Archive docs: project_tree, module_map, datasets_overview, storage_summary,
experiment_artifacts_map, risks_and_gaps, thesis_ready_summary.
Planning: bootstrap_dependency_contract, baseline_smoke_run_contract,
chapter2_implementation_outline, CLAUDE_PROJECT_BRIEF_V5.
Diagnostics: audible_smoke_blockers_ranked.

### Key summary: codex_final_summary.md

- Segment detection: 77-file batch, outro confidence high=66/med=8/low=3
- Audio enhancement v2: scenario EQ + stereo width + warmth, RMS delta = 0.000
- DJ effects: riser, impact, whoosh, drum_roll, vinyl_scratch — applied 3/7 steps
- Dynamic outro integration: +0.43s, rewind guard OK
- Render v7: 264.27s, continuity PASS, RMS-safe

---

## 3. E:\codex\gemini (Gemini agent workspace)

**Not a git repo.** Standalone artifacts directory.

### Python files (12)

```
dj_effects_generator.py         dj_effects_integration.py
dj_pipeline_v7.py               ml_baseline_scorer.py
ml_comparison_table.py           ml_ltr_prototype.py
ml_ltr_route_builder.py          ml_ltr_route_ranker.py
ml_ranker_api.py                 ml_scenario_ground_truth_builder.py
render_v6_with_effects.py        render_v7_full_featured.py
```

### Markdown files (20+)

Defense Q&A blocks: defense_continuity_answers_ready, defense_dwell_answers_ready,
defense_dj_style_answers, defense_risks_and_answers, defense_short_answers_ready,
defense_transition_answers_ready, etc.
ML reports: ml_final_comparison_report, ml_final_summary.
Pipeline docs: final_showcase, gemini_session_final_summary.
ВКР materials: vkr_30pct_combined, vkr_official_plan, vkr_annotation,
predefense_presentation.

### Key summary: gemini_session_final_summary.md

- ML pipeline: baseline (NDCG@5=0.47) → weighted (0.70) → LTR RandomForest (0.92)
- Stress-test: LTR avg relevance 2.43 vs 0.0 for baseline (0/7 overlap)
- ВКР: 4 chapters (~11.5 pages), plan, annotation, 12-slide presentation
- API server: ml_ranker_api.py (Flask, /next_track endpoint)
- Pipeline v7: DJPipelineV7 class, LTR + effects + scenario EQ

### Key summary: session_summary_28march.md

- Claude: v6.8→v6.11 (vocal-aware, hr threshold sweep)
- Gemini: full ML pipeline + 4 ВКР chapters + predefense materials
- Codex: segment detection outro/breakdown on 77 files
- TODO 29 march: format md→PDF/DOCX, create pptx, upload to edu.hse.ru

---

## Cross-directory overview

| Workspace | Role | Key output | Status |
|-----------|------|------------|--------|
| E:\Diплом_Claude | Main render engine (Claude) | 54 WAVs, 36 scripts, v6→enhanced_v2 | Active, git-tracked |
| E:\codex\codex | Segment detection + enhancement (Codex) | render_v7, outro patch, EQ pipeline | Archived, no git |
| E:\codex\gemini | ML ranking + ВКР text (Gemini) | LTR model, 4 chapters, defense Q&A | Archived, no git |

*Generated automatically by recon_all_dirs task.*
