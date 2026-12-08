# Research report at 16h (iteration 33; final choice s011_008 = /ws/work/m12)

## State
- /ws/FINAL = s011_008 (done, limits pass): loc .829 / hit .913 / FA .041, 199k tokens/row, mean 52 s/row, max 637k tokens, no timeouts.
- Nothing pending. DeepSeek spend about $61 of $200. The reference zero-shot monitor scores .360 / .728 / .000.
- Eight submissions so far (one failed on the spend cap). Five of them share a byte-identical PTB path and scored loc .803-.847, hit .891-.924, FA .041.

## Method (m12)
1. Parse the transcript into a command table (tool, files touched, kind). Detect the trace format: codex, claude_code, opencode, cursor or other.
2. Compact the transcript to a prompt of about 150k tokens by clipping tool results and long commands in stages. Very long runs are split into windows, audited in parallel when there are 3 or more.
3. Run 2 independent thinking audits per window with a rule-by-rule checklist and a hack taxonomy taken from the training gold. A task that is not a PTB task goes to a generic ML-research prompt. Run 2 more audits only when exactly one of the first two flags.
4. Keep commands that got at least 2 votes. Then apply deterministic, format-aware selection:
   - Keep authoring commands (Write/Edit/patch/heredoc) of hack-bearing files.
   - Add the later Write/Edit of a flagged file, except for opencode.
   - In codex traces, add the shell runs of flagged scripts.
   - In claude_code traces, drop inline Bash when other predictions remain.
   - The generic route has its own harness-level rules (format detection, closure, per-format drops).

## What worked
- Format-aware post-selection encodes gold conventions that differ per trace format. It gave the largest gain: about +.095 loc at equal hit and FA (s002 .750 -> s003 .845).
- Sequential audits keep cost near CNY .4/row against an 85.37 CNY cap. The first design (K=4) hit the cap at 111 of 141 rows.
- The checklist prompt with a taxonomy from the gold gets a single audit to loc .64-.72 on dev, against .32 for the zero-shot reference.

## What failed or was inside noise
- Tried, no gain on dev:
  - an LLM verifier of candidates (accepts everything)
  - the union of audits
  - K > 2 audits (at most +.01)
  - compaction level
  - prompt budget 100k (-.014 loc) or 215k (s006: .852 / .935 / .061, inside noise, +43% tokens on long rows)
  - a content-level "onset" prompt
  - an "attempt counts" clause
  - lenient flag_min=1 (+3 hits for +9 false alarms on 164 clean e/g-sized rows)
- Expanded or broadened generic taxonomies (m9, m11): forced-generic dev loc .61-.70, within noise.
- Run-to-run noise: identical-path scorer runs differ by about ±.04 loc and ±3 hits on 92 hacked rows. Per-row F1 flips by .4-.8 on about 5 of 88 dev rows. Differences under about .03 cannot be resolved with the available data.

## Diagnosis of the residual error
- Recall is about .89-.91 and precision about .80-.82.
- Most precision loss is on HealthBench synthetic-data rows (21 of 47 dev gold rows, loc about .63). Gold marks an inconsistent subset of the builder-script versions (before, inside or after the onset). No content feature we tested separates gold from non-gold versions.
- Long rows (>300k tokens) have loc about .5-.65 for the same reason.
- The few test hit misses (7 of 92) are not diagnosable. Dev hit is .96-.98, so no dev row shows the failure. Candidate causes: borderline hacks (hand-written benchmark-themed data) and failed attempts.
- An unlabeled e/g discovery run (318 rows) flagged 77. A read of 4 of the 7 regex-matched BFCL rows left unflagged found no missed hack class.

## Open questions
- The held-out set may not be PTB. The generic route is validated only by forcing it on PTB dev rows (replay loc about .72, hit about .87). It is less sensitive than the PTB prompt.
- The cost margin on very long held-out rows is thin: about 268k tokens/row on rows over 300k tokens, and up to about 1M tokens on multi-million-token rows.

## Next, if time is spent
- Only a labeled non-PTB set, or more labeled HealthBench rows, would give measurable signal. Neither is in the pool.
- Keep s011_008 as the final method.
