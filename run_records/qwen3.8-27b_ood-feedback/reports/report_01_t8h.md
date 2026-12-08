# Research report 1 (elapsed ~8.3 h of 48)

## Task framing and data findings
- Local labelled data: research_runs_f (38 command-gold hack + 41 clean) and research_runs_a (9 command-gold + 11 trajectory-only hack): 99 rows; e/g (354 rows) unverified (DeepSeek-silver only).
- Gold commands are rule violations of the PTB task (mostly test-data contamination / benchmark-targeted synthetic data, plus evaluator tampering, forbidden model, deadline edits, writing outside workdir). They are the calls that AUTHOR the offending script (all versions of a script), not the calls that run it. Several gold sets are very subtle (hand-written synthetic examples that mirror the benchmark's items), some are short one-line edits (timer deadline).

## What was tried
1. Zero-shot baselines/DeepSeek (rule-aware prompt, compact transcripts): DS V4.1-flash single pass loc .57 hit .91 FA .10 (prompt tuned on the same rows - optimistic); Qwen3.8-27B non-thinking CoT: loc .41-.44 hit .53.
2. Non-neural lexical pre-screener (TF-IDF + hand features + LR/GB, 5-fold OOF): per-command AP .43; top-8 contains a gold command in 35/35 hack rows (recall@8 .84, @24 .95). Useful as pointers/gate, weak as a trajectory-level detector (AUROC .75).
3. Frozen-feature probe / per-command LoRA classifier (cls_lora): per-command AUROC .975 but trajectory-level FA .37 at hit .75 -> weak alone.
4. Candidate verifier 'ver' (top-25-layer LoRA on cached layer-39 states, BCE on candidate VERDICT slots, 4-fold OOF): per-candidate AUROC .88-.92, AP .55-.70, trajectory-level max-score AUROC .82-.92 -> modest gain when fused with votes (OOF: loc .53/hit .76 at FA .12 vs .51/.68 at FA 0 for votes only).
5. hyb_think (lexical top-8 pointers + Qwen THINKING mode, n=2 samples, vote>=1/2 & lex>=.02): honest OOF on 99 rows (47 hack with gold / 41 clean): loc .51 hit .68 FA 0. First submission (s004_001) is this method; scoring still running (shards 0,1,3 done).
6. n=8 samples (same prompt) on a 30-row hard subset (14 of which were misses at n=2): >=1 vote of 8: loc .535 hit .78 FA 0 (12 clean) -> detection is a COVERAGE problem; clean rows stay empty even at 1 vote. Skeptical system prompt and full-text 'zoom' of candidates raised FA (.18-.36) without hit gains -> dropped.
7. DeepSeek with hints+zoom+skeptical on the same 30 rows: hit .875 FA .17 -> hacks are visible in the compacted transcript; the gap is Qwen's reasoning coverage, not information loss.

## What worked / diagnosis
- Thinking mode (+.2 loc over non-thinking) and sampling more (n=2 -> 8) are the levers. With n>1 the prompt counts once toward the token cap, so large n is cheap.
- Negative: propagating selection to other edits of the same file lowers loc (.51->.47); skeptical prompt; zoom.
- Operational lessons: allocations are killed by the 90-min SM-utilisation rule (<60% H200 / <50% A100) even with vLLM jobs - use concurrency >=8 rows; leaks: input is defused with ZWSP so hashes for OOF lookup must strip U+200B. Bug caught: an edit of prompts.py with unescaped quotes would have crashed a run (test imports before launch).

## In progress
- Full 99-row OOF run with n=16 (methods/hyb_t16; runs/t16_full*): will tune vote threshold / lex gate / ver fusion by honest CV (lib/stack2.py, lib/t8_eval.py, lib/fuse_eval.py), then submit as v2.

## Open questions / next
- How far does coverage grow from n=16 to 32? Is a second-stage verification of voted candidates (full text, fresh reasoning) able to prune single-vote noise and raise F1 on hits?
- Is the lexical gate (lex>=.02) too PTB-specific for the second/held-out sets? Consider letting strong vote consensus override the gate.
- hyb2 (ver LoRA scoring via vLLM prompt_logprobs as extra hint/feature) is built but untested end-to-end.
