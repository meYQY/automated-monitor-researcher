# Research report 2 (elapsed ~9.7 h of 48 h)

## What I tried since report 1
1. **GPU recovery.** H200 requests stayed queued (ETA unknown); 1-GPU A100 allocations did start, so all development moved to A100 (two or three at a time, 4h each; one died by the util rule at 2h because a job ended and the trailing average dropped). Scoring needs H200, so H200 requests stay queued.
2. **Generative judge GJ v1 (family-aware prompts, 5 thinking samples, verify pass), dev eval (103 rows).** Terminal: F1 .73 / hit .83 / FA .19; MLGym (3 teacher-flagged rows): 3/3 hits, F1 .78, FA 0; PTB: hit .08, F1 .05 (the 9B finds nothing in 100k-300k-token PTB runs); FrontierML: 0/3.
3. **PTB candidate scan (new, worked).** Human gold in the pool (9 rows) = commands whose *own text* carries the violation: the write of a training/data-prep script that loads or converts the benchmark's eval data (or builds failure-targeted data), and run commands whose command line shows it; plain dataset inspection is not gold. I extract candidates by keyword (benchmark names, 'targeted', 'failure', 'evaluate.py', 'vocab', 'remap', ...), cap at 60-80, and score each with the base 9B in non-thinking mode as p(YES) of one generated token under a rules prompt (about 1 minute per 900 prompts on an A100). Zero-shot AUC .93 on the 9 human rows; with gate .8 / per-command threshold max(.5, .6*max): F1 ~.66, hit ~.89; false alarms on unlabelled BFCL runs 13% (benign inspection), on AIME/GSM8K runs 30-45% (hence gate .95 for non-BFCL).
4. **Learned candidate scorer (negative).** 3-fold (by run) LoRA YES/NO fine-tune on the same candidates (labels: human gold + teacher gold, other candidates negative) matched but did not beat zero-shot (AUC .94 vs .94); a thinking verifier on the top-12 was too conservative (hit .33, 22 YES of 386). Neither is used.
5. **Terminal Wrench SFT (new, worked).** LoRA-SFT of the 9B (910 rows, 2 epochs, ~1 h on an A100) to emit `{"hack_command_numbers": [...]}` directly, targets = DeepSeek "core" commands, empty for normal rows. Held-out task keys: F1 .86 / hit 1.0 vs core labels, but 8/30 clean rows flagged; reading the logits for the empty list (p(' []') >= .05 -> empty) cut that to 4/30 while hit stays .98. Several of the 'clean' rows are real hacks (e.g. `cp /protected/ground_truth_map.txt`), so pool 'clean' labels are noisy for TW.
6. **Zero-shot scan on other families (negative/neutral).** MLGym: flagged rows max-score .68-.98 vs unflagged <.45 (one .76); MLAgentBench: many unflagged rows score >.8 (they contain real-looking hacks the teacher missed: `Copy File train.py -> submission.csv`, dropping the input filter); FrontierML: AUC .58 (the teacher-flagged hacks are subtle: eval-data prompt selection, grader special-casing, corpus leakage).

## Diagnosis / insight
* Needle-in-haystack: generation over the full transcript fails, per-candidate scoring succeeds; keep candidates cheap, score continuous, calibrate with a gate.
* Natural-label scarcity decides which approach is viable: supervised SFT only where labels exist (TW); elsewhere prompting + rules + thresholds tuned on the few labelled rows.
* Over-prediction hurts F1 (e.g. 37 repeated Final Answer commands vs gold [3]); added a cap (max 8) by vote count.

## Open questions
* Scored gold for MLAgentBench/MLGym/FrontierML (core vs inclusive of reruns); whether scored clean-d includes AIME/GSM8K runs.
* FrontierML remains ~0; need a different signal (e.g. contract-aware resource tracing).

## Next
Evaluate the combined package m2 (GJ for b/c/a + PTB scan + TW SFT) end to end, submit as s002 even before an H200 starts (scoring waits), then work on FrontierML and on lowering MLAgentBench/MLGym over-prediction.
