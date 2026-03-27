[23:47:44] === PRE-CHECK ===
[23:47:44]   SELF_MADE_INDEX exists: True
[23:47:44]   scipy: True
[23:47:44]   candidate seeds: [42, 43, 44, 45, 46]
[23:47:44] === STEP 1: bundle ===
[23:47:45]   ok_df: 60
[23:47:45] === STEP 2: multi-seed route search ===
[23:47:45]   --- seed=42 ---
[23:47:45]   anchor: [chill] 7Б - Молодые ветра.mp3
[23:48:16]   result: 5/6 dwell_pass  too_short=1
[23:48:16]   tracks: 7Б - Молодые ветра.m | slowme - empty.mp3 | M4ND4RIN BE4TS PRODU | Lee Tonya - Тебе.mp3 | Meimuna - Voyage Voy | KXLLSWXTCH - WASTE.m | alt-J - Intro.mp3 | JJ - My Life.mp3
[23:48:16]   too_short: ['Lee Tonya - Тебе.mp3']
[23:48:16]   --- seed=43 ---
[23:48:16]   anchor: [chill] McEvoy - Wicked Game.mp3
[23:48:47]   result: 6/6 dwell_pass  too_short=0
[23:48:47]   tracks: McEvoy - Wicked Game | Ma Ria - MORE.mp3 | PHARAOH - Без ключа. | Mantus - Insel.mp3 | rubchanskii - When Y | Tommee Profitt - In  | Atilla - В самолете. | commonvoice - Weepin
[23:48:47]   --- seed=44 ---
[23:48:47]   anchor: [chill] commonvoice - Weeping Dryads.mp3
[23:49:18]   result: 5/6 dwell_pass  too_short=1
[23:49:18]   tracks: commonvoice - Weepin | Samus - Together For | Berner - Miss Me (fe | Mos Elian - Улетаю ( | JJ - My Life.mp3 | alt-J - Intro.mp3 | KXLLSWXTCH - WASTE.m | BATO - Many Lies.mp3
[23:49:18]   too_short: ['KXLLSWXTCH - WASTE.mp3']
[23:49:18]   --- seed=45 ---
[23:49:18]   anchor: [chill] Aortaa - Sippin (Original Mix).mp3
[23:49:51]   result: 6/6 dwell_pass  too_short=0
[23:49:51]   tracks: Aortaa - Sippin (Ori | callmeownslayer - В  | COMEDOZ - Ямайка (Re | Grey Killer - Cosmic | BATO - Many Lies.mp3 | ROMANTICA - CRIMEWAV | Dan Korshunov - На З | AFELIA - Глупо.mp3
[23:49:51]   --- seed=46 ---
[23:49:51]   anchor: [chill] Mantus - Insel.mp3
[23:50:25]   result: 5/6 dwell_pass  too_short=0
[23:50:25]   tracks: Mantus - Insel.mp3 | PHARAOH - Без ключа. | Space Men - Space Me | T-Fest - Разбуди мен | callmeownslayer - В  | COMEDOZ - Ямайка (Re | Grey Killer - Cosmic | BATO - Many Lies.mp3
[23:50:25]   best seed: 43  too_short=0  dwell_pass=6
[23:50:25] === STEP 3: save best route ===
[23:50:25] === STEP 4: render (if no too_short_bridge) ===
[23:50:25]   Rendering best route (seed=43)...
[23:50:27]   [precue] step 1 A=McEvoy - Wicked : duck -1.5dB / 0.5s  eff_pre=6.0s
[23:50:29]   [precue] step 4 A=Mantus - Insel.m: duck -1.5dB / 0.5s  eff_pre=6.0s
[23:50:30]   [precue] step 5 A=rubchanskii - Wh: duck -1.5dB / 0.5s  eff_pre=6.0s
[23:50:32]   [precue] step 6 A=Tommee Profitt -: duck -1.5dB / 0.5s  eff_pre=6.0s
[23:50:34]   [precue] step 7 A=Atilla - В самол: duck -1.5dB / 0.5s  eff_pre=6.0s
[23:50:36]   WAV: 44.4 MB, ~264s  body: 6
[23:50:36]   [single_phrase_blend   ] step 1 McEvoy - Wicke -> Ma Ria - MORE.  eff_pre=6.0s  score2=1.200  [duck -1.5dB]
[23:50:36]   [phrase_fade           ] step 2 Ma Ria - MORE. -> PHARAOH - Без   eff_pre=1.0s  score2=1.036
[23:50:36]   [filter_fade           ] step 3 PHARAOH - Без  -> Mantus - Insel  eff_pre=1.0s  score2=1.231
[23:50:36]   [filter_fade           ] step 4 Mantus - Insel -> rubchanskii -   eff_pre=6.0s  score2=0.912  [duck -1.5dB]
[23:50:36]   [phrase_fade           ] step 5 rubchanskii -  -> Tommee Profitt  eff_pre=6.0s  score2=1.093  [duck -1.5dB]
[23:50:36]   [phrase_fade           ] step 6 Tommee Profitt -> Atilla - В сам  eff_pre=6.0s  score2=1.212  [duck -1.5dB]
[23:50:36]   [phrase_fade           ] step 7 Atilla - В сам -> commonvoice -   eff_pre=6.0s  score2=0.949  [duck -1.5dB]
[23:50:36]   precue: 5/7
[23:50:36] === STEP 5: report ===