[18:31:09] === PRE-CHECK ===
[18:31:09]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[18:31:09]   scipy available: True
[18:31:09]   variants: ['balanced', 'expressive', 'bold']
[18:31:09]   styles v2: phrase_fade_v2 | filter_fade_v2 | bass_swap_v2 | single_phrase_blend_v2
[18:31:09] === STEP 1: bundle ===
[18:31:09]   ok_df: 60  datasets: {'self_made': 60}
[18:31:09] === STEP 2: anchor ===
[18:31:09]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7
[18:31:09] === STEP 3: route ===
[18:31:38]   7 transitions, mode=smooth
[18:31:38]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[18:31:38]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[18:31:38] === STEP 4: policies ===
[18:31:38] === STEP 5: dwell analysis ===
[18:31:38]   bridge: 6  pass: 5  unavoidable: 1
[18:31:38] === STEP 6: save route CSVs ===
[18:31:38] === STEP 7: render all variants ===
[18:31:38] 
  --- variant: balanced ---
[18:31:43]   [balanced] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.1s
[18:31:43]   [balanced] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[18:31:47]   [balanced] WAV: 41.2 MB, ~245s  body: 5
[18:31:47]   [balanced] [phrase_fade           ] step 1 7Б - Молодые вет -> slowme - empty.m  fade=4.5s
[18:31:47]   [balanced] [filter_fade           ] step 2 slowme - empty.m -> M4ND4RIN BE4TS P  fade=3.5s
[18:31:47]   [balanced] [phrase_fade           ] step 3 M4ND4RIN BE4TS P -> Lee Tonya - Тебе  fade=4.5s
[18:31:47]   [balanced] [phrase_fade           ] step 4 Lee Tonya - Тебе -> Meimuna - Voyage  fade=4.5s
[18:31:47]   [balanced] [filter_fade           ] step 5 Meimuna - Voyage -> KXLLSWXTCH - WAS  fade=3.5s
[18:31:47]   [balanced] [bass_swap             ] step 6 KXLLSWXTCH - WAS -> alt-J - Intro.mp  fade=4.0s
[18:31:47]   [balanced] [phrase_fade           ] step 7 alt-J - Intro.mp -> JJ - My Life.mp3  fade=6.5s
[18:31:47] 
  --- variant: expressive ---
[18:31:51]   [expressive] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[18:31:51]   [expressive] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[18:31:55]   [expressive] WAV: 41.7 MB, ~248s  body: 5
[18:31:55]   [expressive] [phrase_fade           ] step 1 7Б - Молодые вет -> slowme - empty.m  fade=5.0s
[18:31:55]   [expressive] [filter_fade           ] step 2 slowme - empty.m -> M4ND4RIN BE4TS P  fade=4.0s
[18:31:55]   [expressive] [phrase_fade           ] step 3 M4ND4RIN BE4TS P -> Lee Tonya - Тебе  fade=5.0s
[18:31:55]   [expressive] [phrase_fade           ] step 4 Lee Tonya - Тебе -> Meimuna - Voyage  fade=5.0s
[18:31:55]   [expressive] [filter_fade           ] step 5 Meimuna - Voyage -> KXLLSWXTCH - WAS  fade=4.0s
[18:31:55]   [expressive] [bass_swap             ] step 6 KXLLSWXTCH - WAS -> alt-J - Intro.mp  fade=5.0s
[18:31:55]   [expressive] [single_phrase_blend   ] step 7 alt-J - Intro.mp -> JJ - My Life.mp3  fade=8.5s
[18:31:55] 
  --- variant: bold ---
[18:31:59]   [bold] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-14.0s
[18:31:59]   [bold] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[18:32:04]   [bold] WAV: 41.8 MB, ~249s  body: 5
[18:32:04]   [bold] [phrase_fade           ] step 1 7Б - Молодые вет -> slowme - empty.m  fade=5.5s
[18:32:04]   [bold] [filter_fade           ] step 2 slowme - empty.m -> M4ND4RIN BE4TS P  fade=4.5s
[18:32:04]   [bold] [phrase_fade           ] step 3 M4ND4RIN BE4TS P -> Lee Tonya - Тебе  fade=5.5s
[18:32:04]   [bold] [phrase_fade           ] step 4 Lee Tonya - Тебе -> Meimuna - Voyage  fade=5.5s
[18:32:04]   [bold] [filter_fade           ] step 5 Meimuna - Voyage -> KXLLSWXTCH - WAS  fade=4.5s
[18:32:04]   [bold] [bass_swap             ] step 6 KXLLSWXTCH - WAS -> alt-J - Intro.mp  fade=5.5s
[18:32:04]   [bold] [single_phrase_blend   ] step 7 alt-J - Intro.mp -> JJ - My Life.mp3  fade=9.0s
[18:32:04] === STEP 8: comparison tables ===
[18:32:04]   style_comparison: 7 steps x 3 variants
[18:32:04]   variant_summary: 3 rows
[18:32:04] === STEP 9: report ===