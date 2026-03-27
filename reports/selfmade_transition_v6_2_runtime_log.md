[22:43:33] === PRE-CHECK ===
[22:43:33]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[22:43:33]   scipy available: True
[22:43:33]   RuntimeWarning fix: _phrase_fade_v2 uses clip(cos,0,1)^a_pow, clip(sin,0,1)^b_pow
[22:43:33]   variants: baseline_expressive | precue_subtle | precue_firm
[22:43:33]   precue applies only where eff_pre >= 2.0s (subtle) / eff_pre >= 2.0s+score2>=1.10 (firm)
[22:43:33] === STEP 1: bundle ===
[22:43:33]   ok_df: 60  datasets: {'self_made': 60}
[22:43:33] === STEP 2: anchor ===
[22:43:33]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7
[22:43:33] === STEP 3: route ===
[22:44:02]   7 transitions, mode=smooth
[22:44:02]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[22:44:02]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[22:44:02] === STEP 4: policies ===
[22:44:02] === STEP 5: dwell analysis ===
[22:44:02]   bridge: 6  pass: 5  unavoidable: 1
[22:44:02] === STEP 6: save route CSVs ===
[22:44:02] === STEP 7: render all precue variants ===
[22:44:02] 
  --- variant: baseline_expressive (no pre-cue (control)) ---
[22:44:06]   [baseline_expressive] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[22:44:06]   [baseline_expressive] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[22:44:11]   [baseline_expressive] WAV: 41.7 MB, ~248s  body: 5
[22:44:11]   [baseline_expressive] [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s
[22:44:11]   [baseline_expressive] [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s
[22:44:11]   [baseline_expressive] [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s
[22:44:11]   [baseline_expressive] [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s
[22:44:11]   [baseline_expressive] [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s
[22:44:11]   [baseline_expressive] [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s
[22:44:11]   [baseline_expressive] [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s
[22:44:11]   [baseline_expressive] precue applied on 0/7 steps
[22:44:11] 
  --- variant: precue_subtle (duck -1.5dB / 0.5s ramp) ---
[22:44:12]   [precue_subtle] [precue] step 1 A=7Б - Молодые вет: duck -1.5dB / 0.5s  eff_pre=6.0s
[22:44:14]   [precue_subtle] [precue] step 2 A=slowme - empty.m: duck -1.5dB / 0.5s  eff_pre=6.0s
[22:44:14]   [precue_subtle] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[22:44:14]   [precue_subtle] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[22:44:16]   [precue_subtle] [precue] step 5 A=Meimuna - Voyage: duck -1.5dB / 0.5s  eff_pre=6.0s
[22:44:17]   [precue_subtle] [precue] step 6 A=KXLLSWXTCH - WAS: duck -1.5dB / 0.5s  eff_pre=6.0s
[22:44:19]   [precue_subtle] WAV: 41.7 MB, ~248s  body: 5
[22:44:19]   [precue_subtle] [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s  duck=-1.5dB/0.5s
[22:44:19]   [precue_subtle] [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s  duck=-1.5dB/0.5s
[22:44:19]   [precue_subtle] [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s
[22:44:19]   [precue_subtle] [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s
[22:44:19]   [precue_subtle] [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s  duck=-1.5dB/0.5s
[22:44:19]   [precue_subtle] [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s  duck=-1.5dB/0.5s
[22:44:19]   [precue_subtle] [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s
[22:44:19]   [precue_subtle] precue applied on 4/7 steps
[22:44:19] 
  --- variant: precue_firm (duck -3.0dB / 1.0s ramp) ---
[22:44:20]   [precue_firm] [precue] step 1 A=7Б - Молодые вет: duck -3.0dB / 1.0s  eff_pre=6.0s
[22:44:22]   [precue_firm] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[22:44:22]   [precue_firm] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[22:44:27]   [precue_firm] WAV: 41.7 MB, ~248s  body: 5
[22:44:27]   [precue_firm] [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s  duck=-3.0dB/1.0s
[22:44:27]   [precue_firm] [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s
[22:44:27]   [precue_firm] [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s
[22:44:27]   [precue_firm] [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s
[22:44:27]   [precue_firm] [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s
[22:44:27]   [precue_firm] [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s
[22:44:27]   [precue_firm] [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s
[22:44:27]   [precue_firm] precue applied on 1/7 steps
[22:44:27] === STEP 8: comparison tables ===
[22:44:27]   precue_comparison: 7 steps
[22:44:27]   variant_summary: 3 rows
[22:44:27] === STEP 9: report ===