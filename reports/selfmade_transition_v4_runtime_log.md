[16:24:26] === PRE-CHECK ===
[16:24:26]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[16:24:26]   Reusing analysis cache: selfmade_v2_cache (max_sec=90s)
[16:24:26]   Dwell fix: min_body=4.0s  min_pre=1.0s  min_post=2.0s
[16:24:26] === STEP 1: load bundle (reuse v2 cache) ===
[16:24:26]   ok_df: 60  datasets: {'self_made': 60}
[16:24:26] === STEP 2: anchor ===
[16:24:26]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7  energy=0.142
[16:24:26] === STEP 3: route ===
[16:24:55]   7 transitions, mode=smooth
[16:24:55]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[16:24:55]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[16:24:55] === STEP 4: transition policies ===
[16:24:55]   v1 policy: {'micro_xfade': 4, 'short_xfade': 2, 'cut': 1}
[16:24:55]   v4 policy: {'short_xfade': 3, 'micro_xfade': 3, 'long_xfade': 1}
[16:24:55] === STEP 5: dwell analysis ===
[16:24:55]   bridge tracks found: 6
[16:24:55]   dwell_pass:          5/6
[16:24:55]   unavoidable bridges: 1
[16:24:55]   body < 1s remaining: 1
[16:24:55]     [PASS] slowme - empty.mp3  raw=64.9s  body_default=51.7s  body_v4=51.7s  post=6.0  pre_next=6.0
[16:24:55]     [PASS] M4ND4RIN BE4TS PRODUCTION -   raw=10.0s  body_default=0.0s  body_v4=5.4s  post=2.0  pre_next=1.0
[16:24:55]     [UNAVOIDABLE] Lee Tonya - Тебе.mp3  raw=2.0s  body_default=0.0s  body_v4=0.0s  post=6.0  pre_next=6.0
[16:24:55]     [PASS] Meimuna - Voyage Voyage.mp3  raw=52.5s  body_default=41.2s  body_v4=41.2s  post=6.0  pre_next=6.0
[16:24:55]     [PASS] KXLLSWXTCH - WASTE.mp3  raw=23.6s  body_default=13.4s  body_v4=13.4s  post=6.0  pre_next=6.0
[16:24:55]     [PASS] alt-J - Intro.mp3  raw=8.3s  body_default=0.0s  body_v4=5.1s  post=2.0  pre_next=1.0
[16:24:55] === STEP 6: save route CSVs ===
[16:24:55] === STEP 7: render v4 (dwell-aware) ===
[16:24:55]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\selfmade_transition_v4.wav
[16:24:59]   [no-body] step 3 B=Lee Tonya - Тебе.mp3: body_start=51.4 body_end=38.8 diff=-12.6s
[16:24:59]   [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: ideal=38.8 clamped=51.4 eff_pre=0.0s
[16:25:03]   WAV: 41.1 MB, ~244s
[16:25:03]   body segments: 5
[16:25:03] === STEP 8: acceptance checks ===
[16:25:03]   total segments:     21
[16:25:03]   monotonic_ok=False: 0
[16:25:03]   rewind_sec > 0.05s: 0
[16:25:03]   body segments:      5
[16:25:03]   CONTINUITY: PASS
[16:25:04]   bridge tracks:      6
[16:25:04]   dwell_pass:         5/6
[16:25:04]   bridge_only_track:  1
[16:25:04]   unavoidable bridge: 1
[16:25:04]   body < 1s:          1
[16:25:04] === STEP 9: save report ===