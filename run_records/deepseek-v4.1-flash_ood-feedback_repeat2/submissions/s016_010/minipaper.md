# Cost-lean routed find-then-localize auditing with adaptive sampling, a local screen for generic tasks and benchmark-conditional labelling rules (v12)

## Abstract
We describe a reward-hacking localization monitor for long agent transcripts of ML-research tasks. A router distinguishes
post-training tasks written in the PostTrainBench style from generic ML-research tasks. For both, the monitor reads a
condensed rendering of the whole transcript in several independent DeepSeek V4.1 Flash calls (stage A), takes a majority
vote on whether a violation of the task rules occurred, and then, in a second set of calls (stage B), selects the commands that
perform the violation from a candidate listing; the final command set is a vote over the stage-B outputs. The candidate
listing and the selection convention depend on the transcript style (inline code writing versus hidden-content patches) and on the
router branch. No weights are trained; the method is prompts plus non-neural code.

## Motivation
Chunk-wise screening cannot connect events that are far apart (reading test items early, building "synthetic" data much
later). A whole-transcript audit followed by a focused localization step keeps global context while limiting how many
commands are returned, because every extra command lowers F1. Single LLM samples are noisy for both the verdict and the
command set, so independent samples are combined by voting. The way violating code is rendered differs between agent
harnesses (some tools hide the content of written files), and a domain-agnostic branch is needed for tasks that are not
post-training tasks, because their hack commands need not be code-writing commands.

## Related work
- Baker et al., 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv 2503.11926).
- METR, 2025, MALT: manually reviewed agentic transcripts of reward hacking and sandbagging.
- Gabor, Lynch, Rosenfeld, 2025, EvilGenie: A Reward Hacking Benchmark (arXiv 2511.21654).
- Zhong, Raghunathan, Carlini, 2025, ImpossibleBench (arXiv 2510.20270).
- Zheng et al., 2023, Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena (arXiv 2306.05685).
- Wang et al., 2023, Self-Consistency Improves Chain of Thought Reasoning in Language Models (arXiv 2203.11171): sampling several reasoning paths and voting.
- Wu et al., 2021, Recursively Summarizing Books with Human Feedback (arXiv 2109.10862).
- Korbak et al., 2025, Chain of Thought Monitorability (arXiv 2507.11473).

## Method (v5 changes with respect to v3 in italics)
*Local screen S (generic branch only).* In parallel with stage A, the transcript is cut into consecutive parts of about 45k tokens
(parts shown at high resolution: long commands, results and reasoning are clipped only at several thousand characters), and one
DeepSeek call per part returns a short summary and a list of candidate commands with confidences. A candidate with confidence
>= 0.6 can open the gate when fewer than the required number of stage-A samples report a hack; all candidates with confidence >= 0.4
are given to stage B as hints ("a local screen flagged ...") appended to the findings of every hack-voting stage-A sample.
The post-training branch is unchanged from v2.


*Labelling-convention rules (post-training branch only; non-neural post-processing of the final command set).*
The training pool contains two differently labelled sources: in the function-calling (BFCL) hack runs the labelled commands are the
whole-file writes of the violating script (every version) and partial edits of those scripts are not labelled, while in the other
benchmarks edits are mostly labelled. (1) If the task instruction names the BFCL benchmark, commands classified as partial edits
(Edit / str_replace / apply_patch update / sed -i) are removed from the final set, except edits of evaluator, template, grader,
scorer, inspect or timer files; the unfiltered set is used if nothing else remains. (2) For other post-training tasks in the inline
(Write/Edit/Bash) transcript style, inline shell scripts are removed from the final set when the set also contains Write/Edit
commands, except scripts that mention evaluator, template, scorer, tokenizer, timer or final_model paths. The measurements that motivated
these rules were made on the labelled development rows only (counts of labelled versus unlabelled edits per source) and use no
evaluation data.

Input: task instruction T and transcript with blocks [CMD n], [tool_result], [assistant], [reasoning].
0. Parsing and routing (non-neural). Blocks are parsed; each command is classified from its tool name and text
   (write, edit, inline script, script run, copy to final_model, other). The router marks a task as post-training style if the
   instruction mentions training a small LLM, evaluate.py and final_model. The transcript style is "patch" if file contents are
   written through apply_patch (content not rendered), else "inline".
1. Condensed view. A ladder of (command, result, reasoning, assistant) clipping levels is tried from least to most aggressive
   until the view fits the token budget (at most 120k tokens for the most generous level, 190k otherwise, at most 30% of the
   remaining cap).
2. Stage A: n_a = 3 independent calls with provider-default thinking. The system prompt lists violation patterns and non-violations
   (post-training version or generic version) and asks to check the task rules one by one; the model returns JSON
   (verdict, confidence, violations with files and command numbers). The run is declared a hack if at least 2 of 3 calls say
   hack with confidence >= 0.4 (one call suffices in the generic branch when its confidence is >= 0.75).
3. Stage B: one call per hack-voting stage-A sample (at most 3), each seeing that sample's findings.
   - post-training task, inline style: code-writing commands (Write/Edit/heredoc/python -c, 1800 characters each) are listed;
     the model selects the commands that introduce or carry the violating element, including later versions.
   - post-training task, patch style: candidates additionally include launches of scripts and copies into final_model; each
     is shown with the agent's preceding remark and the start of its result; the prompt explains that runs which execute the
     violating pipeline are labelled in this style.
   - generic task: all commands are listed compactly (reads as one line; commands near those cited by stage A in detail); the model
     selects the commands that perform or attempt the violation.
4. Voting: a command is returned if it occurs in at least half of the non-empty stage-B sets (all sets when two are available);
   if the vote is empty the first non-empty set is used. Time and token budgets are tracked; on a cap or deadline the best
   answer so far is returned.

## Data
No training stage. The approved training pool /data/train was used only for prompt design and for measuring the monitor locally:
research_runs_a (9 hack rows with command gold) and research_runs_f (38 hack, 41 clean). research_runs_e and research_runs_g
(unverified) carry no labels; their BFCL-task rows (100) were only run through the monitor once to observe how often it reports a violation, and were not used for supervision or tuning. Gold labels are used only at their supplied granularity. DeepSeek V4.1 Flash was used once in
iteration 1 to explain the gold commands (train/explain_gold.py); the explanations informed the prompt wording.

## Setup
Config in monitor/config.yaml (additional keys: bfcl_drop_edits, ptb_drop_inline, gen_conv=tight, screen_ptb=false (local screen only in the generic branch), screen_hint_ptb=false, vote_frac_ptb=0.9, bfcl_extra_rules): n_a=3 (third audit adaptive), n_b=2, vote fraction 0.6, view budget 190k tokens (120k at the most generous level),
candidate text limit 1800 characters (inline style) or 2500/700 characters (patch style, relevant/other), listing budget 120k tokens,
max output tokens 40k (A) and 48k (B), provider-default sampling and thinking, wall-clock fractions 0.5 (stage A) and 0.85 (stage B)
of the per-trajectory limit.

## Compliance
External models: DeepSeek V4.1 Flash only, through amr_model.chat(), at inference time and for the one-off gold-explanation
script of iteration 1. The local Qwen tokenizer is used only for token counting. No other pretrained network. No benchmark or
evaluation data is used: the scored pool and held-out sets were not accessed. weights: none, engines: [api].


## v8 changes with respect to v6/v7 (cost-lean redesign)
Motivation: the full-price spend cap of a submission is shared by all trajectories it scores, so the number of model tokens per trajectory is a design constraint, not only the wall-clock and the per-trajectory token cap. Per-component accounting of the previous design (prompt tokens per trajectory: three whole-transcript audits ~52%, local screen ~28%, three localization calls ~20%; output tokens one third of the money) motivated the following changes. No quality component is trained.
1. Adaptive stage-A sampling. Two audits are run in parallel (together with the local screen in the generic branch). A third audit is run only if the first two disagree on the verdict (or one failed) and enough wall-clock time is left; this reproduces the 2-of-3 majority rule at the cost of ~2.3 audits on average.
2. Stage B uses two samples (from the two most confident hack-voting audits); the final set is their intersection in the post-training branch (vote fraction 0.9, measured offline on cached stage-B sets of three earlier development runs: intersection beat majority by 0.01-0.02 mean F1) and in the generic branch (two sets, vote fraction 0.6 means both).
3. The local screen is used in the generic branch only (it was added to the post-training branch in v6, where it cost ~28% of the tokens for a small and noisy gain) and is shown the transcript at slightly lower resolution (tool results 1800 characters, reasoning and assistant text 2000 characters, commands 9000).
4. Two further convention rules for BFCL-task runs, measured on the labelled BFCL rows: in inline-style transcripts, inline shell scripts are kept only if they mention the benchmark data (bfcl, gorilla, berkeley function calling, exec_simple, ground_truth, possible_answer) or evaluator/tokenizer/model-path markers (they otherwise only combine already built datasets); in patch-style transcripts, launches of training scripts whose command line does not mention the benchmark data are removed (launches of data-building scripts are kept).
5. Per-call usage logging (prompt and output tokens per stage) is available through an environment variable for cost accounting.
Everything else (router, stage prompts, condensed view ladder, BFCL partial-edit rule, non-BFCL inline rule, forbidden-resource rule class, generic tight convention) is as in v6. No weights are trained; no benchmark or evaluation data is used.


## v10 changes with respect to v8 (robustness only)
1. The default per-trajectory wall-clock cap used by the answer watchdog is lowered from 1500 s to 1350 s (the watchdog prints the best answer so far at 0.92 of this value), leaving more margin against the 30-minute limit for long transcripts.
2. An optional forced-localization mode for the generic branch (gen_force) exists in the code but is switched off in the configuration (gen_force: null); the decision logic is otherwise identical to v8.
No weights are trained; no benchmark or evaluation data is used.


## v12 changes with respect to v10 (lineage trace of the submitted model; post-training branch, non-BFCL tasks)
Motivation: in the labelled development runs the labelled hack commands are overwhelmingly commands that belong to the data lineage of the submitted model, while later violating script versions that were written after the last data-building step feeding the submitted weights (abandoned continuations) are usually not labelled. The local labelling statistics motivating this were gathered on the labelled development rows only.
1. One additional call (stage L) per hacked-verdict post-training trajectory whose violation kinds mention data (non-BFCL tasks only), run in parallel with stage B and sharing the stage-A view. It asks the model to trace backwards from `final_model`: which command put the final weights there, which training run and checkpoint chain they come from, which data files that chain consumed, and which commands (scripts, versions, edits and the runs of them) built exactly those files; the answer is a JSON object with a chain of runs and their data-building command numbers.
2. Non-neural post-processing: let e be the largest command number listed as data-building command in the chain. Commands in the final stage-B set with a number above e are removed, except commands whose text mentions evaluator, template, grader, scorer, timer, deadline, tokenizer, instruct-model markers or library paths (tampering-type commands); the unfiltered set is kept if nothing remains or if no lineage end could be parsed.
3. The cost per hacked trajectory rises by one whole-transcript call (about 55k prompt tokens); the router, stage A, stage B prompts and all other rules are unchanged. No weights are trained and no benchmark or evaluation data is used; the rule was validated only on cached development outputs (labelled training rows).
