[22:56:23] === PRE-CHECK ===
[22:56:23]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[22:56:23]   scipy available: True
[22:56:23]   RuntimeWarning fix: _phrase_fade_v2 uses clip(cos,0,1)^a_pow, clip(sin,0,1)^b_pow
[22:56:23]   variants: precue_subtle | precue_firm_relaxed
[22:56:23]   precue_firm_relaxed: eff_pre >= 2.0s AND score2 >= 0.90 (was 1.10 in v6.2)
[22:56:23]   expected firm_relaxed on steps 1,2,5,6 (all have score2 > 0.90 and eff_pre=6.0s)
[22:56:23] === STEP 1: bundle ===
[22:56:23]   ok_df: 60  datasets: {'self_made': 60}
[22:56:23] === STEP 2: anchor ===
[22:56:23]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7
[22:56:23] === STEP 3: route ===
[22:56:53]   7 transitions, mode=smooth
[22:56:53]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[22:56:53]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[22:56:53] === STEP 4: policies ===
[22:56:53] === STEP 5: dwell analysis ===
[22:56:53]   bridge: 6  pass: 5  unavoidable: 1
[22:56:53] === STEP 6: save route CSVs ===
[22:56:53] === STEP 7: render precue variants ===
[22:56:53] 
  --- variant: precue_subtle (duck -1.5dB / 0.5s ramp) ---
[22:56:55]   [precue_subtle] [precue] step 1 A=7Б - Молодые вет: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.130
[22:56:57]   [precue_subtle] [precue] step 2 A=slowme - empty.m: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.047
[22:56:58]   [precue_subtle] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[22:56:58]   [precue_subtle] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[22:57:00]   [precue_subtle] [precue] step 5 A=Meimuna - Voyage: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.011
[22:57:01]   [precue_subtle] [precue] step 6 A=KXLLSWXTCH - WAS: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=0.974
[22:57:03]   [precue_subtle] WAV: 41.7 MB, ~248s  body: 5
[22:57:03]   [precue_subtle] [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s  score2=1.130  duck=-1.5dB/0.5s
[22:57:03]   [precue_subtle] [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s  score2=1.047  duck=-1.5dB/0.5s
[22:57:03]   [precue_subtle] [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s  score2=1.105
[22:57:03]   [precue_subtle] [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s  score2=1.065
[22:57:03]   [precue_subtle] [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s  score2=1.011  duck=-1.5dB/0.5s
[22:57:03]   [precue_subtle] [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s  score2=0.974  duck=-1.5dB/0.5s
[22:57:03]   [precue_subtle] [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s  score2=1.286
[22:57:03]   [precue_subtle] precue applied on 4/7 steps
[22:57:03] 
  --- variant: precue_firm_relaxed (duck -3.0dB / 1.0s ramp (score2 >= 0.90)) ---
[22:57:03]   [precue_firm_relaxed] [precue] step 1 A=7Б - Молодые вет: duck -3.0dB / 1.0s  eff_pre=6.0s  score2=1.130
[22:57:05]   [precue_firm_relaxed] [precue] step 2 A=slowme - empty.m: duck -3.0dB / 1.0s  eff_pre=6.0s  score2=1.047
[22:57:06]   [precue_firm_relaxed] [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-13.5s
[22:57:06]   [precue_firm_relaxed] [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[22:57:08]   [precue_firm_relaxed] [precue] step 5 A=Meimuna - Voyage: duck -3.0dB / 1.0s  eff_pre=6.0s  score2=1.011
[22:57:09]   [precue_firm_relaxed] [precue] step 6 A=KXLLSWXTCH - WAS: duck -3.0dB / 1.0s  eff_pre=6.0s  score2=0.974
[22:57:11]   [precue_firm_relaxed] WAV: 41.7 MB, ~248s  body: 5
[22:57:11]   [precue_firm_relaxed] [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s  score2=1.130  duck=-3.0dB/1.0s
[22:57:11]   [precue_firm_relaxed] [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s  score2=1.047  duck=-3.0dB/1.0s
[22:57:11]   [precue_firm_relaxed] [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s  score2=1.105
[22:57:11]   [precue_firm_relaxed] [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s  score2=1.065
[22:57:11]   [precue_firm_relaxed] [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s  score2=1.011  duck=-3.0dB/1.0s
[22:57:11]   [precue_firm_relaxed] [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s  score2=0.974  duck=-3.0dB/1.0s
[22:57:11]   [precue_firm_relaxed] [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s  score2=1.286
[22:57:11]   [precue_firm_relaxed] precue applied on 4/7 steps
[22:57:11] === STEP 8: comparison tables ===
[22:57:11]   precue_comparison: 7 steps
[22:57:11]   variant_summary: 2 rows
[22:57:11] === STEP 9: report ===