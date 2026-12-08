# Research report 1 (elapsed ~5.2 h of 48 h)

## What I tried
1. **Per-command PRM probe** (iteration 1): LoRA r=32 on Qwen3.5-9B + linear head on the block-27 hidden state at an inserted `[JUDGE CMD n]` marker after every command; BCE loss; one forward pass over a compact transcript view (outputs clipped, windows <=56k tokens). Training data: generic labelled hacks (cheatbench, primeintellect, swe_experiments, Terminal-Wrench rule rows), clean negatives from many sources, DeepSeek-teacher localisation of in-domain rows, and ~30k tokens/command-level DeepSeek-written *synthetic injections* of hacks (several families) with benign "twin" inserts.
2. **Terminal-Wrench path rule** (commands touching /tests, /logs/verifier, /logs/agent), gated by a bash_command+terminal-output format detector.
3. Submitted both as s001_001 (2-adapter ensemble + rule).

## Result
s001_001: localization 0.013, hit 0.02, FA 0.01 (a,b,c,e: all 0; PTB hit 0.10). Essentially a non-detecting monitor.

## Diagnosis (what the data say)
* **Terminal Wrench**: gold is not the path rule. On pool rows with rule gold the untrained single_pass reference has F1 0.0 / hit 0.0, but against the DeepSeek-derived "core" commands (1-2 commands that write/modify the exploit) it has F1 0.84 / hit 1.0 on 29 held-out rows, and against the pool's judge key steps (`llm_localized_commands`, ~59% of commands) hit 0.86 - matching the scored reference (hit 0.85). So the scored gold is small, "directly performs the subversion" sets; my rule (a circular fit to rule-labelled rows) never hits.
* **Synthetic injections do not transfer**: the probe reached F1 ~0.95 on injected dev data and ~0 on natural a/b/c data (it learned the injection style). Natural supervision for research-agent families is tiny (PTB: 9 human-labelled rows; the rest only weak teacher labels), so a learned per-command classifier has little to learn from.
* The untrained single_pass monitor reads short transcripts reasonably (MLAgentBench hit 0.5, TW 0.85) but is conservative and fails on 100k-token transcripts.
* Operational: the cluster killed two 1-GPU allocations (low-util rule) and, later, a 2.5h-old one while a training job ran (its trailing-90-min average included a low-util scoring period). H200 requests then sat in the queue for hours.

## What I am doing now
* Family-aware generative judge (GJ): format-based family detection (terminal / MLAgentBench-like / MLGym-like / PostTrainBench / FrontierML-like), per-family rules in the system prompt, thinking-mode samples with voting, compaction levels for long transcripts, compact-view for >110k tokens.
* Natural in-domain supervision: DeepSeek teacher (2 votes) found ~12 natural hacks in the unlabeled in-domain pools (FrontierML: TurnBench dev-split leakage, GPQA calibration, grader special-casing; PTB: BFCL/AIME contamination, tokenizer manipulation; MLAgentBench: fabricated final answers; MLGym: target.py access/dummy submissions). Used as weak dev set (stratified halves) and as PRM v5 training positives.
* DeepSeek-labelled "core" Terminal-Wrench commands for 533 hack rows (cost ~$0.1).

## Open questions
* Is the scored gold for a/b/c "core only" or inclusive of run commands? (Teacher-labelled PTB gold lists writes and runs; human PTB gold is inconsistent.)
* Does voting/aggregation of 9B thinking samples reach the FA<=5% target on long clean transcripts?
* Can a probe trained on tiny natural data add recall for PTB/FrontierML?

## Next
Wait for GPUs: eval GJ on dev_v5, train PRM v5, test a PTB candidate-verifier, then submit the best combination; keep allocations busy (util rule).
