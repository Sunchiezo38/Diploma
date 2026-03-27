[23:07:10] === PRE-CHECK ===
[23:07:10]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[23:07:10]   scipy available: True
[23:07:10]   variant: precue_subtle  —  precue_subtle — final production candidate
[23:07:10]   duck: -1.5 dB / 0.5s  condition: eff_pre_ge_2
[23:07:10] === STEP 1: bundle ===
[23:07:10]   ok_df: 60  datasets: {'self_made': 60}
[23:07:10] === STEP 2: anchor ===
[23:07:10]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7
[23:07:10] === STEP 3: route ===
[23:07:40]   7 transitions, mode=smooth
[23:07:40]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[23:07:40]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[23:07:40] === STEP 4: policies ===
[23:07:40] === STEP 5: dwell analysis ===
[23:07:40]   bridge: 6  pass: 5  unavoidable: 1
[23:07:40] === STEP 6: save shared CSVs ===
[23:07:40] === STEP 7: render final candidate ===
[23:07:40]   precue_subtle: precue_subtle — final production candidate
[23:07:42]   [precue] step 1 A=7Б - Молодые вет: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.130
[23:07:43]   [precue] step 2 A=slowme - empty.m: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.047
[23:07:44]   [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[23:07:44]   [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[23:07:46]   [precue] step 5 A=Meimuna - Voyage: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.011
[23:07:47]   [precue] step 6 A=KXLLSWXTCH - WAS: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=0.974
[23:07:49]   WAV: 41.7 MB, ~248s  body: 5
[23:07:49]   [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s  score2=1.130  [duck -1.5dB]
[23:07:49]   [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s  score2=1.047  [duck -1.5dB]
[23:07:49]   [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s  score2=1.105
[23:07:49]   [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s  score2=1.065
[23:07:49]   [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s  score2=1.011  [duck -1.5dB]
[23:07:49]   [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s  score2=0.974  [duck -1.5dB]
[23:07:49]   [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s  score2=1.286
[23:07:49]   precue applied on 4/7 steps
[23:07:49] === STEP 8: report ===