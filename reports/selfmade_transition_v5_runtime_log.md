[16:46:17] === PRE-CHECK ===
[16:46:17]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[16:46:17]   Reusing analysis cache: selfmade_v2_cache (max_sec=90s)
[16:46:17]   Post-entry seam fix: OLA stitch 10ms (no gap, no edge fades on body)
[16:46:17] === STEP 1: load bundle (reuse v2 cache) ===
[16:46:17]   ok_df: 60  datasets: {'self_made': 60}
[16:46:17] === STEP 2: anchor ===
[16:46:17]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7  energy=0.142
[16:46:17] === STEP 3: route ===
[16:46:45]   7 transitions, mode=smooth
[16:46:45]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[16:46:45]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[16:46:45] === STEP 4: transition policies ===
[16:46:45]   v5 policy: {'short_xfade': 3, 'micro_xfade': 3, 'long_xfade': 1}
[16:46:45] === STEP 5: dwell analysis ===
[16:46:45]   bridge tracks: 6  dwell_pass: 5/6  unavoidable: 1
[16:46:45]     [PASS] slowme - empty.mp3  body_v4=51.7s  post=6.0
[16:46:45]     [PASS] M4ND4RIN BE4TS PRODUCTION -   body_v4=5.4s  post=2.0
[16:46:45]     [UNAVOID] Lee Tonya - Тебе.mp3  body_v4=0.0s  post=6.0
[16:46:45]     [PASS] Meimuna - Voyage Voyage.mp3  body_v4=41.2s  post=6.0
[16:46:45]     [PASS] KXLLSWXTCH - WASTE.mp3  body_v4=13.4s  post=6.0
[16:46:45]     [PASS] alt-J - Intro.mp3  body_v4=5.1s  post=2.0
[16:46:45] === STEP 6: save route CSVs ===
[16:46:45] === STEP 7: render v5 (OLA seam stitching) ===
[16:46:45]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\selfmade_transition_v5.wav
[16:46:50]   [no-body] step 3 B=Lee Tonya - Тебе.mp3: body_start=51.4 body_end=38.8 diff=-12.6s
[16:46:50]   [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: ideal=38.8 clamped=51.4 eff_pre=0.0s
[16:46:54]   WAV: 41.1 MB, ~244s
[16:46:54]   body segments: 5
[16:46:54]   seam interventions: 10
[16:46:54] === STEP 8: acceptance checks ===
[16:46:54]   total segments:     21
[16:46:54]   monotonic_ok=False: 0
[16:46:54]   rewind_sec > 0.05s: 0
[16:46:54]   body segments:      5
[16:46:54]   CONTINUITY: PASS
[16:46:54]   dwell pass:         5/6
[16:46:54]   bridge_only_track:  1  unavoidable: 1
[16:46:54]   seam interventions: 10  high-risk: 2
[16:46:54]     [trans_b_to_body] step=1 slowme - empty.mp3 orig=25.33s risk=medium
[16:46:54]     [body_to_trans_a] step=1 slowme - empty.mp3 orig=74.85s risk=medium
[16:46:54]     [trans_b_to_body] step=2 M4ND4RIN BE4TS PRODUCTIO orig=50.19s risk=high
[16:46:54]     [body_to_trans_a] step=2 M4ND4RIN BE4TS PRODUCTIO orig=54.92s risk=medium
[16:46:54]     [trans_b_to_body] step=4 Meimuna - Voyage Voyage. orig=33.94s risk=medium
[16:46:54]     [body_to_trans_a] step=4 Meimuna - Voyage Voyage. orig=71.75s risk=medium
[16:46:54]     [trans_b_to_body] step=5 KXLLSWXTCH - WASTE.mp3 orig=51.78s risk=medium
[16:46:54]     [body_to_trans_a] step=5 KXLLSWXTCH - WASTE.mp3 orig=62.92s risk=medium
[16:46:54]     [trans_b_to_body] step=6 alt-J - Intro.mp3 orig=44.43s risk=high
[16:46:54]     [body_to_trans_a] step=6 alt-J - Intro.mp3 orig=48.27s risk=medium
[16:46:54] === STEP 9: save report ===