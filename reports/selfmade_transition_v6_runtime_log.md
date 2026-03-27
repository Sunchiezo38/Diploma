[17:15:52] === PRE-CHECK ===
[17:15:52]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[17:15:52]   scipy available: True
[17:15:52]   DJ styles: phrase_fade | filter_fade | bass_swap | single_phrase_blend
[17:15:52] === STEP 1: bundle ===
[17:15:52]   ok_df: 60  datasets: {'self_made': 60}
[17:15:52] === STEP 2: anchor ===
[17:15:52]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7
[17:15:52] === STEP 3: route ===
[17:16:22]   7 transitions, mode=smooth
[17:16:22]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[17:16:22]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[17:16:22] === STEP 4: policies ===
[17:16:22] === STEP 5: dwell analysis ===
[17:16:22]   bridge: 6  pass: 5  unavoidable: 1
[17:16:22] === STEP 6: save route CSVs ===
[17:16:22] === STEP 7: render v6 (DJ styles) ===
[17:16:22]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\selfmade_transition_v6.wav
[17:16:26]   [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[17:16:26]   [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: ideal=38.8 clamped=52.3 eff_pre=0.0s [phrase_fade]
[17:16:31]   WAV: 41.4 MB, ~246s  body: 5
[17:16:31]   [phrase_fade           ] step 1 7Б - Молодые вет -> slowme - empty.m  fade=5.0s
[17:16:31]   [filter_fade           ] step 2 slowme - empty.m -> M4ND4RIN BE4TS P  fade=3.0s
[17:16:31]   [phrase_fade           ] step 3 M4ND4RIN BE4TS P -> Lee Tonya - Тебе  fade=5.0s
[17:16:31]   [phrase_fade           ] step 4 Lee Tonya - Тебе -> Meimuna - Voyage  fade=5.0s
[17:16:31]   [filter_fade           ] step 5 Meimuna - Voyage -> KXLLSWXTCH - WAS  fade=3.0s
[17:16:31]   [bass_swap             ] step 6 KXLLSWXTCH - WAS -> alt-J - Intro.mp  fade=5.0s
[17:16:31]   [phrase_fade           ] step 7 alt-J - Intro.mp -> JJ - My Life.mp3  fade=7.0s
[17:16:31] === STEP 8: acceptance checks ===
[17:16:31]   total segments: 21  body: 5
[17:16:31]   monotonic_ok=False: 0  rewind>0.05s: 0
[17:16:31]   CONTINUITY: PASS
[17:16:31]   DWELL: OK (5/6 pass, 1 unavoidable)
[17:16:31]   SEAM FIX: OK (10 OLA stitches)
[17:16:31]   STYLES: {'phrase_fade': 4, 'filter_fade': 2, 'bass_swap': 1}
[17:16:31] === STEP 9: save report ===