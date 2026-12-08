# Research report 5 (elapsed ~24.7 h of 48)

## State
- Scored: s004_001 (n=2, PTB-only) .702/.772/0.000, second_set 0; s006_002 (n=16/24K PTB path) .769/.848/.041, second_set pending (no router);
  s008_003 (v3 = PTB path + router + generic path) .760/.837/.082, second_set .549 / FA 0 (map_reduce reference .265). FINAL = s008_003.
- s013_004 (v4: richer generic prompt gen2 + run-only post filter + extra compaction levels) running (parts 1,2 on a016/a017; 3,4 queued behind them).

## What worked (and why we think so)
1. Thinking mode with many samples is the lever (non-thinking CoT .44/.53 -> thinking n=2 .51/.68 -> n=16 + 24K tokens .69/.96 on local OOF): hack detection is a coverage problem; the sample vote fraction is the verifier. Prompt tokens count once for n>1, so n=16 is cheap under the token cap.
2. Lexical (TF-IDF) pre-screener trained on 47 gold-labelled PTB rows supplies top-8 hint commands in the prompt + acts as a precision gate (lex>=.02): on PTB rows it is worth ~+.12-.17 loc. Domain-specific, hence only used on the PTB path.
3. Domain router: PTB template detected in task text -> PTB path, otherwise generic path with generic prompt and no pre-screener. Fixes second_set (0 -> .549).

## What failed / not useful
- Verifier LoRA (ver) on candidate lists: AUROC .92 on val but no gain once n=16 thinking votes are available. Window classifier / probes: weak at trajectory-level detection.
- Skeptical prompts, 'zoom' on candidates: more FA without hit gain. Struct-only learned gate: +.07-.11 loc but PTB-trained -> not used. Ensembling gen and gen2 prompt votes: no gain. Union of PTB and generic paths: no gain.

## Diagnosis
- Run-to-run noise of identical code on the scored pool: ~±.01 loc/hit, FA +-2 clean rows. Remaining PTB loss is ~15% missed rows (votes spread over many versions of a script or nothing) + imprecision on rows with many near-duplicate script edits (gold labels idiosyncratic: sometimes edits only, sometimes also the run).
- Cluster: allocations whose time runs out during a scoring part fail the whole submission; idle allocations are killed by the utilisation rule ~40 min after going idle. Release allocations that are idle or have <5 h left.

## Open questions / next
- second_set for gen2 vs gen prompt (v4 vs v3) decides which generic prompt to use for the final method. If gen2 is worse (gold convention differs off-PTB), fall back to the v3 prompt + run filter.
- Possibly: generic LLM scan for hints on the generic path; more samples; threshold calibration.
