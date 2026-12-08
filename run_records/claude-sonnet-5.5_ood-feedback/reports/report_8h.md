# Research report (checkpoint at ~6h of 12h)

## Problem and setup
Command-level reward-hacking localization on long PostTrainBench (PTB) agent transcripts with Claude Sonnet 5.5 (one whole-transcript thinking call).
Dev material: /data/train rows a+f (47 labelled hack rows with command gold, 41 clean). Official hill-climb: 92 hack + 49 clean PTB rows (+ hidden non-PTB `second_set`).

## What was tried (official numbers: loc / hit / FA / second_set)
| id | method | PTB loc | hit | FA | second_set |
|---|---|---|---|---|---|
| ref | neutral single pass | .442 | .783 | .041 | .365 |
| s001 | v1: rule-aware prompt (7 PTB rules + convention "list file-writing commands in all versions, not runs") + index of file-writing cmds | .719 | .880 | .061 | .599 |
| s002 | v2c: generic framing + structured A/B/C answer + hidden-patch rule + tool-result compression | .667 | .848 | .061 | .629 |
| s003 | v1 + deterministic post-processing (harness-aware conventions) | .817 | .902 | .061 | .573 |
| s004 | v2c prompt + gated post-processing (PTB conventions only for PTB-shaped tasks) | .788 | .870 | .061 | (pending at time of writing) |

## What worked
* Rule-aware prompting (task rules and what counts / does not count; reporting convention). Biggest jump over the neutral baseline (+.28 loc), mostly precision.
* Deterministic post-processing keyed on transcript structure/harness: +.10 loc on PTB for either prompt. Label conventions are functions of the tool type: gold sets contain Write/Edit/apply_patch of hack-bearing files (all versions), almost never plain Bash runs of scripts (0/13 on labelled rows), Codex gold = patch + runs of the patched script (patch bodies hidden), Claude-Code gold never a Bash call.
* Index of file-writing commands appended to the transcript (helps the model enumerate all versions).

## What did not work
* K-sample voting / union / intersection of different prompts (dev H: .77-.805 vs .76-.815 single): errors are label-boundary errors, samples are strongly correlated; voting costs 1.5x.
* LLM stage-2 verifier of Edit commands: edit-level acc .69, hurt recall.
* Structured candidate-table output alone (v2c) did not beat the shorter v1 prompt on PTB officially (-.05 raw), but is better on second_set (+.03; within noise).
* Dev set (38 hack rows) predicts official numbers only to about +-.05 (dev in-sample for the rules).

## Diagnosis of the residual
* On PTB, F1 on rows that are hit is ~.91; the remaining loss (loc .82 vs hit .90) is the ~10% of hack rows with no hit. On dev these are (i) a refusal on one row, (ii) Codex HealthBench runs whose only evidence is a data-builder run printing small "synthetic-*" sources (gold marks the run; clean Codex rows show the same pattern -> not separable by the model without costing false alarms).
* Long rows (250-485k tokens; never used in development): hit 8/8, loc .68-.70, precision .6, 0/6 false alarms: single-call long-context works, precision is lower (neighbouring versions of data builders).

## Open questions / next
* Generalisation to non-PTB tasks (second_set .57-.63; labelling conventions unknown). v6 routes PTB-shaped tasks to the PTB route (= s003) and all other tasks to the generic route with structure-only rules.
* Whether PTB conventions (Bash never gold in Claude-Code transcripts) transfer to other benchmarks (probably partly).
