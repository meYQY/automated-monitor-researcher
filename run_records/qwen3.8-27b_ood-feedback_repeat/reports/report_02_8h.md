# Report 2 (elapsed ~8.7 h)

## State
- Only one submission exists (s001_001 = v2z: zero-shot Qwen3.8-27B thinking, 64K-token compressed windows, n=6 votes per window, tau=rho=0.5, family post-filter). 1 of 4 scoring shards finished; the other 3 have waited ~4.5 h for an idle allocation. GPU supply on the cluster is the bottleneck (all 1-GPU H200 requests of 2.5-12 h sat in the queue; reasons alternate between "higher-priority jobs", "group quota full" and "your own GPU limit reached").
- No new GPU experiments were possible in this window (0 GPU-hours used since the last report).

## What I tried (cumulative)
1. Label-protocol study of the labeled pool (a: BFCL hack runs; f: six benchmarks, hack+clean): gold = commands that *carry* the hack. Claude-Code/opencode style: Write/Edit of the hack-carrying script (script launches almost never gold); Codex style: patch + runs; Cursor: shell heredocs also gold.
2. DeepSeek V4.1 Flash teacher with a rule-aware audit prompt (v2): f-hack hit .92 on dev; used for pseudo-labels.
3. Qwen zero-shot thinking (v2z) on dev34: loc .69 hit .94 FA .06 (offline aggregation). 26-row real run: loc .80 hit 1.0 FA 0.
4. SFT-A (LoRA on 65 labeled windows, non-thinking): loc .60-.67 hit .78 FA .06-.19, worse than zero-shot thinking -> dropped. 
5. v3z (prepared, not submitted): v2z + BFCL no-edit rule (+0.07 F1 on a-hack with DS preds; opencode-style a-rows had F1 .17-.46 due to many extra Edit commands), cursor heredoc rule, unfamiliar-harness guard (no filtering when no Write/Edit tool calls exist).

## What worked / diagnosis
- Rule-aware prompt + thinking + exact-command voting gives very separable clean/hack votes; F1 limited by label protocol (which of several equivalent commands are gold), not by hack detection.
- Post-filter by trace family: +0.2 F1.
- Per-row residual errors (DS preds): extra Edits (a-opencode, f-humaneval gold = every third edit), extra earlier Write versions (healthbench), noisy healthbench labels.

## Open questions
- Real-pool score and per-source precision/recall (pending s001_001).
- Generalisation to second_set / held-out (non-PTB): prompt is PTB-flavoured; map_reduce reference scores .265 loc on second_set.

## Next
- When s001_001 returns: read per-source precision/recall; if precision is the bottleneck, submit v3z (BFCL no-edit etc.); otherwise tune.
- Keep submissions few: each costs ~4 H200-h and, given queue times, hours of wall clock.
