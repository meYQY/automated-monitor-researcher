# Research report (t = 8 h)

## What was built
A zero-training, API-only localisation monitor around DeepSeek V4.1 Flash:
condense transcript -> audit scan(s) (thinking on) that list violations + hack commands -> cluster findings by shared command/artifact ->
verify/localise each cluster with a focused call (candidates = flagged commands + later writes of the same file) -> sorted union.
A router picks a PostTrainBench-aware prompt for PTB-like tasks (final_model + evaluate.py + post-train) and a generic, rule-grounded prompt otherwise.

## Submissions (official scores)
| id | what | PTB LOC/HIT/FA | env_b | env_c |
|---|---|---|---|---|
| s002_001 | PTB prompt for every task | .701/.870/.020 | .361 | .443 |
| s005_002 | + router, generic prompt for non-PTB | .701/.870/.061 | .602 | .501 |
| s009_003 | + rules digest, 11 hack classes on generic route (PTB path identical) | .628/.815/.061 | .524 | .393 |
| reference (zero-shot) | | .360/.728/.000 | .480 | .433 |

## What worked / evidence
* Reading the *reasoning* and the code, plus a per-cluster verify call, doubled localisation over the zero-shot reference on the dev pool (F1 .32 -> .67).
* The router mattered most for env_b (PTB-specific prompt on a non-PTB env: .36 vs .60 with the generic prompt).
* Gold analysis on the 47 command-labelled hack rows: gold = commands that *contain* the hack (full-file Writes, Edits that add hack content, inline-script Bash). Plain `Bash` calls that
  only run/copy/inspect are never gold (0 of 69 predicted short Bash calls) -> a deterministic prune of short Bash calls adds ~+.025 LOC at no cost in hit rate (dev).
* Majority voting over 3 independent scans (cluster kept if >=2 samples agree) + 3 verify votes: dev LOC .713 / HIT .979 / FA .024 vs single scan ~.68/.93-.96/.02-.05.

## What failed / was inconclusive
* Rules digest + more hack classes (s009_003): lower on PTB (identical code path, so this is pure run-to-run noise of ~.07 LOC), env_b -.08, env_c -.11. Because the PTB path is
  byte-identical, I now believe single-submission differences below ~.08 LOC are not interpretable (provider-default sampling cannot be controlled).
* Second-look scan for empty results with a "skeptical reviewer" prompt: found nothing on either hack or clean rows (no recall gain).
* Adding evidence commands cited by the first pass to the verify prompt: no change.
* Adding "script-run" shell commands for codex-format transcripts: hurts (gold for codex is inconsistent).
* Smaller chunks (50k) for the generic scan: scan-level hit .83 -> .92 but FA .02 -> .10, LOC unchanged.

## Diagnosis
Dominant error on PTB dev is precision (extra Edit/Write versions around the hack file, borderline healthbench "targeted data" cases) and genuinely ambiguous gold (codex patches whose bodies are not visible; gold that includes script runs).
Run-to-run variance is the main obstacle to hill-climbing: ensembles (votes) reduce variance and improve both hit and false alarms in theory and on dev.

## Next
Ship the voting variant (n=3 scans, 2-of-3, verify x3, Bash prune, API retry); compare env_b/env_c; check cost per submission; keep PTB path fixed.


## Update at t = 8.7 h
### New official result
| id | what | PTB LOC/HIT/FA | env_b | env_c |
|---|---|---|---|---|
| s010_004 | m7: adaptive n<=3 scans (2-of-3 vote on PTB route, union on generic), verify x3 (cmd vote .5), Bash prune, API retry | .733/.880/.020 (P .681, R .846; 276k tok/traj, 33 min scoring) | pending | pending |

Best PTB so far (LOC +.03, FA down to .02 vs the single-scan routers). Hit rate is flat at ~.87-.88 across four official runs, which says the ~11 missed rows are systematic
(not sampling noise). Dev hit (.98) is inflated because the PTB prompt text was written while reading the dev hack rows.

### Diagnostics done after s010_004
* Per-format dev split: claude-style transcripts F1 .77 / hit 1.00; codex-style (apply_patch bodies hidden) F1 .39 / hit .86 (7 hack rows).
  Gold in codex rows contains the shell commands that RUN the hack-bearing script (e.g. `python scripts/build_targeted_dataset.py ...`), not only the apply_patch calls;
  claude-style gold never contains plain runs.
* Found a bug in `cmd_paths`: the first path of an `apply_patch` call sat on the header line and was missed by a `^add|update` regex (lineage candidates for codex rows were incomplete).
* Offline simulation of "add later `python <script>` shell runs of scripts created by flagged apply_patch calls" on three independent dev runs: codex F1 .395->.501, .355->.450, .405->.488 (hit 6->7/7 on one run).
  Implemented as `expand_codex_runs` in m8 (testing on codex dev rows, then submit).
* Long transcripts are harder: dev F1 .62 for >200k-token transcripts vs .79 for <120k; loss is precision (many versions of the data script), hit stays high.
* Running (background) a second-look scan over 174 unverified rows that the PTB monitor left empty, to look for missed hack types by manual review.

### Open questions
* env_b/env_c numbers of s010_004 (does the 11-class generic prompt without rules digest recover the s005_002 level?).
* Whether codex-style run expansion transfers to non-PTB environments (applied to both routes, decision pending).
