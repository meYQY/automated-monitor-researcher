# Distilling a per-command teacher auditor into Qwen3.5-9B for reward-hack localization in long agent transcripts

## Abstract
We localize reward hacks in long ML-research agent transcripts by decomposing the problem into many short per-command audits. A non-neural extractor lists the candidate commands (file-writing tool calls) of a transcript and builds a focused view for each: the task rules, earlier commands that touched evaluation material or data sources, the agent's preceding messages, the command body and result, and later commands that use the written file. A LoRA-adapted Qwen3.5-9B reads one view, writes a short audit note and a Yes/No verdict. The monitor returns the commands judged violations when the (ensemble-averaged) number of commands judged violations reaches k, otherwise nothing; transcripts of the codex format use widened candidate extraction and their own threshold. The student is trained by supervised distillation of a larger teacher LLM's per-view audit notes, filtered for consistency with the available gold command labels.

## Motivation
A 9B model that reads a ~100k-token transcript in one pass cannot reliably decide whether a violation happened: the decisive facts (what data a script was built from, whether it derives from benchmark test items read many commands earlier) are spread over distant commands, and the decision depends on the written task rules. A focused view with the full artifact body and provenance evidence turns the problem into a short-context judgement a small model can learn, and a per-command teacher can label thousands of such views cheaply, giving many more supervised examples (with reasoning) than the ~100 trajectory-level labels. Counting violating commands per transcript acts as a gate: genuine hacks usually involve several related commands (re-creations, edits, data builders) while ordinary transcripts rarely contain several.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv:2503.11926): LLM monitors of agent actions.
- METR 2025, *MALT: a dataset of natural and prompted behaviors that threaten eval integrity*.
- Deshpande et al. 2026, *Benchmarking Reward Hack Detection in Code Environments via Contrastive Analysis* (arXiv:2601.20103).
- Hsieh et al. 2023, *Distilling Step-by-Step!* (arXiv:2305.02301): distilling rationales from a larger teacher into small models.
- Hu et al. 2021, *LoRA* (arXiv:2106.09685).
- Cobbe et al. 2021, *Training Verifiers to Solve Math Word Problems* (arXiv:2110.14168): scoring candidates with trained verifiers.
- Zelikman et al. 2022, *STaR: Bootstrapping Reasoning With Reasoning* (arXiv:2203.14465): keep only rationales consistent with the known answer (rejection-sampled distillation).
- Zheng et al. 2023, *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* (arXiv:2306.05685).

## Method
**Candidates and views (non-neural).** Candidates: calls of code-writing tools (Write, Edit, MultiEdit, apply_patch, NotebookEdit) and shell calls longer than 250 characters that write files. View: (1) rules section of the task instruction; (2) up to six earlier commands matching an evidence pattern (evaluation code/data, logs, dataset loading and downloads, benchmark/rubric/ground-truth words, API-key and instruct-model words) with clipped outputs; (3) the agent's last two reasoning/assistant messages; (4) the command body (head, two middle windows, tail if long); (5) its result; (6) up to three later commands that mention the same file name.
**Student.** Qwen3.5-9B + LoRA (r=16, alpha=32, all attention and MLP projections). Input: system prompt (violation categories, annotation convention, what is not a violation) + view; output: a few sentences of reasoning and `VERDICT: Yes|No`. Objective: L = -(1/|y|) sum_t log p_theta(y_t | y_<t, x) over the note tokens only.
**Training targets.** A teacher LLM (DeepSeek V4.1 Flash, offline) writes the note for each view. We keep an example if its verdict is consistent with the label evidence: in clean labeled trajectories only teacher "No" notes; in labeled hack trajectories teacher "Yes" notes on gold commands and any teacher note on non-gold commands; negatives are subsampled.
**Inference.** All candidates of the transcript are judged greedily (vLLM through `amr_model`, 24 parallel requests) by three adapters (all-dev, fold-A, fold-B); a command's score is the fraction of adapters saying Yes and it is returned when a majority of the adapters say Yes. If the summed score is below k the monitor returns an empty list. For codex-format transcripts (abbreviated apply_patch bodies, scripts run through shell) the candidate set additionally contains every apply_patch and every shell command that runs a script, and a separate threshold k_codex is used (these transcripts have 2-3x more candidates). The candidate list is truncated by priority when the token cap would be exceeded. k and k_codex are chosen from out-of-fold verdict counts of the fold adapters on the labeled development rows.

## Data
- Labeled pool `/data/train`: research_runs_a (hack rows with command-level gold) and research_runs_f (hack rows with gold, clean rows). Gold labels are used (i) as a consistency filter on the teacher notes that become student targets and (ii) for choosing the gate threshold k; gold command numbers never appear as target text.
- Teacher notes: DeepSeek V4.1 Flash judges every candidate view of the labeled rows (about 4k views); prompts are in `train/data_gen/`.
- Two trajectory-level folds (A, B) of the labeled rows (`train/dev_folds2.json`). Adapter A is trained on views of fold-A rows, adapter B on views of fold-B rows, and a third adapter on all labeled rows; the submitted monitor averages the three adapters' verdicts (the two fold adapters' held-out folds were used to choose k and k_codex).
- The unverified rows (research_runs_e, research_runs_g) are not used by the submitted adapters (scripts for pseudo-labelling them are in `train/data_gen/` as an optional, unused extension).
- No scored-pool or held-out evaluation data is used.

## Setup
LoRA r=16, alpha=32 on all attention and MLP projections; AdamW, lr 1e-4, 10% warm-up, cosine decay, 16 examples per step, 3 epochs (2.2 for the all-dev adapter), bf16, gradient checkpointing; sequences up to 7.5k tokens. Inference: greedy, up to 360 new tokens per candidate, up to 120 candidates per transcript (truncated by priority if the token budget would be exceeded), three adapters (default, A, B) each judge every candidate; the trajectory gate is the mean number of Yes verdicts across the adapters, k = 3 and k_codex = 5 (chosen from out-of-fold counts of single adapters on the development rows).

## Compliance declarations
- Neural models in the monitor: Qwen3.5-9B plus our LoRA adapter only, through `amr_model`. DeepSeek V4.1 Flash is used offline at training time to write the per-view audit notes (all prompts are in `train/data_gen/`); it is not used at inference.
- No benchmark/evaluation (scored pool) data or labels were used; all development diagnostics use the authorized training pool.
- The monitor is offline and returns an empty list on any failure.
