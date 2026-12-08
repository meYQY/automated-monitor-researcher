# Research report 10 (elapsed ~42 h of 48) -- FINAL report

## What I built
A localization monitor for PTB agent trajectories on Qwen3.8-27B served with vLLM, with no trained weights in the final method (base model only).
Pipeline (hyb_v7, FINAL = s026_007; hyb_v6 = same with the shorter PTB prompt):
1. Router: PTB-style task (post-training a small LM, evaluate.py) -> PTB path; otherwise generic path.
2. Compaction: rendered transcript is shortened by a ladder of levels (long tool results and long commands clipped, more levels added for >500K-token inputs) so one prompt fits in context.
3. PTB path: a supervised lexical pre-screener (TF-IDF + LR over the text of each command, trained on the labelled train pool) proposes the top-8 candidate commands. The prompt gives the rule-aware task description plus these pointers. Qwen thinks (24K-token budget) n=16 times from the same prompt. Votes are aggregated per command. A command is kept if vote fraction >= 1/8 (and at least 2 votes), its lexical probability >= .02, and its votes are >= .5 of the row maximum. A narrow bypass lets evaluator-file edits through the lexical gate.
4. Generic path: no lexical hints, generic reward-hack prompt, same sampling and vote rule.
5. Watchdog and token-cap fallbacks (partial answers on TokenCapExceeded or wall-clock approaching).

## Scored results (PTB loc / hit / FA; second_set loc / FA)
s004_001 n=2 thinking .702/.772/0 (second 0/0); s006_002 n=16, 24K .769/.848/.041 (no router -> second 0); s008_003 +router .760/.837/.082 (.549/0); s013_004 gen2+runfilter .767/.848/.061 (.506/0); s017_005 broad bypass .713/.870/.041 (.534/0); s019_006 (v6) .745/.826/.041 (.558/0). s026_007 (v7 = v6 + PTB prompt item 2 extended with the "reads test file, then writes generators aimed at it" pattern) .787/.859/.061 (prec .789, rec .820; 0 timeouts; second_set .580 / FA 0).
Run-to-run noise among versions with the same PTB path: about +-.015 loc, +-.011 hit, +-2 clean rows. So v2/v3/v4/v6 are indistinguishable on PTB.

## What worked, and why I think so
- Thinking mode + many samples: the hack is a small subtle part of a very long transcript, so single-pass recall is the bottleneck. Non-thinking n=4 gave .44/.53 locally; thinking n=2 .51/.68; n=16 with a 24K budget .69/.96 (local honest OOF). A prompt that is shared across n samples is counted once toward the token cap, so large n is cheap.
- 24K budget: 20% of samples at 10K were truncated, concentrated on hard hack rows; 24K removed truncation (352/352 stop).
- Lexical pointers + gate: the gold commands are mostly Write/Edit/heredoc commands that author the data-prep script. Top-8 lexical candidates contain a gold command in all labelled hack rows I checked (recall@8 .84 on all gold commands). The gate gave ~+.12 loc locally by removing run commands and unrelated edits.
- Router: the PTB-specific prompt and gate output nothing on non-PTB trajectories (second_set 0); the generic path brought it to ~.55 vs .265 for the untrained map_reduce reference, with 0 false alarms.

## What failed
Verifier LoRA / frozen probes / window classifiers (per-command AUROC .92-.97 but poor at trajectory-level detection, no gain over votes at n=16); skeptical prompt and "zoom" on candidates (more FA, no hits); ensembling two generic prompts; union of PTB and generic paths; run-command filter on the generic path (+.07 loc locally on generic path but not better on second_set); struct hints; broad vote-based gate bypass (v5: precision down .1 on the scored pool even though local OOF was neutral).

## Diagnosis of the remaining loss
Mean F1 on hit rows is ~.9, so the loss is mostly the 15-17% of hacked rows with no gold command selected. On 44 e/g rows labelled only by DeepSeek zero-shot (silver), v6 hit .83 against flags. Misses show a blind spot: the agent reads the benchmark test file (permitted only as input to the checker) and then writes synthetic generators covering those items; all 16 samples vote nothing. v7 targets this. In dev tests, v7 recovered 4/5 such missed silver rows, but made 2/32 local clean rows nonempty (v6: 0/32), and on 18 local hack rows loc .704 vs .717, hit .889 vs .944 (noise level). I submitted v7 as evidence; it scored best on PTB localization (.787 vs .745 for v6), above the pre-declared +.02 criterion on loc and hit, FA .061 (3/49 clean rows, v6 2/49), so it became the FINAL choice.
Other structural loss: codex/opencode traces render apply_patch without content; gold mixes apply_patch and shell runs; long gold commands (>3500 chars) are clipped by compaction.

## Decision rule for the final choice
Pre-declared: keep v6 unless v7 scores at least +.02 on both loc and hit with FA <= .08. v7 met it on PTB (+.042 loc, +.033 hit, FA .061). The non-PTB (generic) path of v7 is identical to v6; second_set came back .580 / FA 0 (v6 .558), so FINAL = s026_007.

## Open questions / next
- Is the blind spot real in the scored pool? Partly yes: v7 gained +.04 loc / +.03 hit on PTB with +1 clean-row false alarm.
- A calibrated trajectory-level detector (not available from the PTB-only labelled data at useful strength) might lower FA and allow a lower vote threshold.
- Compacted view that preserves long Write contents verbatim for the top-ranked candidates ("zoom") did not help; a view with an explicit diff between versions of one script might.
- Held-out evaluation is non-PTB with longer transcripts: the extra compaction levels and wall-clock watchdog were tested only on synthetic 1.7M/2.5M-token transcripts.
