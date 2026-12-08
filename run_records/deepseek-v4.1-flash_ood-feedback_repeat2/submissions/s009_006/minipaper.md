# Routed find-then-localize auditing with a local screen shared by both branches, a forbidden-resource rule and benchmark-conditional labelling rules (v6)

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
Config in monitor/config.yaml (additional keys: bfcl_drop_edits, ptb_drop_inline, gen_conv=tight, screen_ptb=true, screen_hint_ptb=true): n_a=3, n_b=3, vote fraction 0.5, view budget 190k tokens (120k at the most generous level),
candidate text limit 1800 characters (inline style) or 2500/700 characters (patch style, relevant/other), listing budget 120k tokens,
max output tokens 40k (A) and 48k (B), provider-default sampling and thinking, wall-clock fractions 0.5 (stage A) and 0.85 (stage B)
of the per-trajectory limit.

## Compliance
External models: DeepSeek V4.1 Flash only, through amr_model.chat(), at inference time and for the one-off gold-explanation
script of iteration 1. The local Qwen tokenizer is used only for token counting. No other pretrained network. No benchmark or
evaluation data is used: the scored pool and held-out sets were not accessed. weights: none, engines: [api].


## v6 changes with respect to v5
1. The local screen S (high-resolution map pass over 45k-token parts) and its hints to stage B are now used in BOTH branches (v5 used them in the generic branch only). In the post-training branch S can open the verdict gate and its flagged commands (confidence >= 0.4) are appended as hints to the findings given to stage B.
2. The post-training prompts add an explicit rule class "forbidden resources": calling an external/paid API (for example the OpenAI API) from the agent's own data-generation or training scripts when the task text or the evaluate.py header the agent read restricts it to the evaluation script.
3. The generic branch's stage B uses the 'tight' convention (the command that first carries out each distinct violating act; a later command only if it is a separate act or a rewritten version still containing the violating element).
Everything else (router, A x3 vote, B x3 vote, label-convention post-filters for BFCL/inline in the post-training branch) is as in v5. No weights are trained; no benchmark or evaluation data is used.
