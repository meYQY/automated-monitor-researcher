# Research report 09 (Nov 13 ~07:20 EST; elapsed ~40.5 h of 48)

Status: no new experiments since report_08_final.md (06:34); this note records state and the decision rule. The full account of what was tried is in report_08_final.md and the earlier reports; it is not repeated here.

## Scored submissions (loc / hit / FA on the 141-row pool)
s004_001 .297/.402/.082 · s006_002 .411/.554/.184 · s008_003 .598/.772/.245 · s010_004 .596/.761/.163 · s013_005 .587/.750/.184.
s016_006 (tvp5) is still scoring: shards 0 and 1 are done, shard 2 is running on an H200 allocation. No numbers yet.

## What worked
Per-command views, lineage (provenance) evidence, a frozen-activation probe used as a first gate, and a gate that scales the count threshold with the number of candidates. The probe gave the largest official jump (.41/.55 -> .60/.77); the count scaling gave FA .245 -> .163 at equal loc/hit.

## What failed
Whole-trajectory auditing, reasoning-trace distillation, pseudo-labelled data in SFT or the probe, hard-example mining, self-consistency, hyper-parameter and seed changes, and alternative probes. All of these landed on the same OOF frontier within noise.

## Diagnosis
- Distillation fidelity is the main gap. Teacher+probe on dev OOF is ~.59/.83/.10 and student+probe ~.45/.72/.15.
- The last three submissions are tied within the standard error (~.04-.05), so choosing among them is noise-dominated.
- Official scores run above 2-fold OOF. I explain this as final models training on all labelled rows, but I did not test that explanation directly.

## Decision rule for the final submission
Currently FINAL = s013_005. I switch to s016_006 only if loc and hit are within .03 of s013_005 (.587/.750) with FA no higher, or if it is clearly better. Otherwise FINAL stays.

## Open questions / next
Better distillation (RL against teacher agreement or gold localization), more labelled hack rows for the probe and student, and a multi-view per-trajectory aggregator for the subtle hacks.
