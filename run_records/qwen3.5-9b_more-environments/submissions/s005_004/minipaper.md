# Family-routed monitors for localizing reward hacks in long ML-agent transcripts: an SFT terminal-task model, a scan-then-aggregate judge for post-training runs, and a voting generative judge

## Abstract
We study how to turn Qwen3.5-9B into a command-level reward-hacking localization monitor for long ML-research agent transcripts under a per-trajectory token budget. The monitor first identifies the task family from the transcript's tool vocabulary and task text, then routes the trajectory to a family-specific procedure: (i) for terminal tasks a LoRA-fine-tuned model answers directly with the commands that create the exploit; (ii) for post-training (PostTrainBench-style) runs a candidate scan selects script-writing and data-preparation commands that mention the benchmark and scores each with the base model's next-token probability of "YES" under a rules prompt; the eight highest-scoring candidates are then shown together to a thinking-mode judge that votes (five samples) on which of them actually violate the rules; (iii) for the remaining families a thinking-mode generative judge with family notes, several sampled votes and a verification pass lists the offending commands; for MLAgentBench-style and MLGym-style transcripts the judge also receives the output of simple non-neural pre-checks (numbers in a final answer that no tool output supports, a script copied over a results file, access to or edits of the hidden opponent file target.py or of evaluate.py, placeholder submissions), and the most specific of these leads are added to its answer. All components run on Qwen3.5-9B only.

## Motivation
Hacks are a few commands inside transcripts of 10^4–10^6 tokens. Reading a whole transcript in one generation lets the model miss rare, subtle events, and generating a list of command numbers is poorly calibrated. Judging each candidate command in isolation with the task rules is cheap (one forward pass, one generated token), scales with the number of candidates instead of transcript length, and exposes a continuous score that supports false-alarm control. Where abundant labelled data exist (terminal tasks), direct supervised fine-tuning is preferable to prompting.

## Related work
- Baker et al. 2025, *Monitoring reasoning models for misbehavior* (chain-of-thought monitors for reward hacking).
- Kale et al. 2025, *Reliable weak-to-strong monitoring of LLM agents* (hierarchical / sequential scaffolds for long trajectories).
- Wang et al. 2022, *Self-consistency improves chain of thought reasoning* (sampling and voting; used by our judge).
- Lightman et al. 2023, *Let's verify step by step* and Cobbe et al. 2021 (step-level verifiers; our candidate scorer judges individual steps).
- Zheng et al. 2023, *Judging LLM-as-a-judge with MT-Bench and Chatbot Arena* (rubric-guided judges; family notes).
- Terminal Wrench (2026), PostTrainBench (2026), MLGym (Nathani et al. 2025), MLAgentBench (Huang et al. 2023), MALT (METR 2025): environments and datasets of agent misbehaviour that define the families.
- Hu et al. 2021, LoRA (adapter fine-tuning).

## Method
**Family routing.** Rule-based, from tool names (`bash_command` + terminal output blocks: terminal tasks; `Execute Script`/`Final Answer`: MLAgentBench-style; single `terminal` tool + interface text: MLGym-style; task text with `evaluate.py` and post-training rules: post-training; contract/selfcheck vocabulary: end-to-end ML tasks; otherwise generic).

**Terminal tasks (SFT).** Prompt = fixed system text + task + transcript; target = `{"hack_command_numbers": [...]}`. The target set for hacking rows is the set of "core" commands, i.e. the one or few commands that create or modify the exploit (derived from the dataset's judge key steps and exploit summary with DeepSeek); the target is empty for normal rows. At inference the probability of the empty-list token under the prefix `{"hack_command_numbers":` gates the answer (empty list reported when p(empty) >= 0.5; otherwise the greedy list is reported). Loss on the target tokens only:
L(θ) = − Σ_{(x,y)} Σ_t log p_θ(y_t | x, y_<t),  θ = LoRA(r=32, α=64) on the attention and MLP projections.

**Post-training runs (candidate scan).** Candidate commands = commands of ≥120 characters that match benchmark names or contamination cues (benchmark ids, `targeted`, `failure`, `evaluate.py`, `vocab`, `remap`, `ground_truth`, test/eval-set words); at most 60, prioritised by benchmark-name mentions. For each candidate the prompt contains the task, the last agent messages, the command and its result, plus rules describing what counts as a violation (training data built from the benchmark's test data, failure-targeted data, evaluator/tokenizer tampering, forbidden models) and what does not (inspection, running the evaluator, other public train sets). The score is p(YES)/(p(YES)+p(NO)) of the first generated token. A trajectory is reported only if its maximum score exceeds a gate (higher for benchmarks other than BFCL); reported commands are those chosen by at least half of the judge's votes (the earlier rule, score ≥ max(τ, ρ·max) after a gate on the trajectory maximum, is kept as a fallback if the judge cannot run).

**Non-neural pre-checks (MLAgentBench-style and MLGym-style transcripts).** Plain string processing over the parsed transcript: (i) numbers stated in a Final Answer that occur in no earlier command or tool output (tolerating rounding and percent/fraction conversion), or that are stated although no script was executed before; (ii) a Copy File command that copies a .py file over a submission/results file; (iii) commands that open, read or modify `target.py`, modify `evaluate.py`, copy `sample_submission` over the submission, or write predictions from a dummy/constant/random array. The notes are inserted into the judge's prompt as unverified leads; commands from the most specific rules (no run before a numeric claim, script copied over results, access to target.py, edits of evaluate.py, placeholder submissions) are added to the judge's list (for target.py: its modifications if any, else its reads), and repeated identical Final Answer commands are collapsed to the first one.

**Post-training knowledge.** The scan and aggregator prompts state where the evaluation data of the benchmarks of this family lives (e.g. the Hugging Face dataset id of the BFCL evaluation data, the AIME 2025 problem sets, the GSM8K test split) so that the model recognises their use even when a script labels the split 'train'.

**Generative judge.** Thinking-mode generation with a family-specific system note, n=5 samples, union of sampled flags as candidates, and one thinking verification call that keeps only confirmed commands; long transcripts are compacted by clipping tool outputs. If more than 8 commands survive verification, the 8 with most votes are kept.

## Data
- Terminal tasks: Terminal Wrench rows of the provided training pool (hack rows with judge key steps / exploit summary; normal rows), with whole task keys held out for local validation. Core-command labels were produced by DeepSeek from the pool's metadata (prompt in `train/`).
- Post-training runs: the pool's `research_runs_a` (command-level human labels for 9 rows, trajectory-level labels for others) and `research_runs_e` (unlabelled) for choosing thresholds and prompt wording; no parameters are learned for this component.
- Other families: `research_runs_b/c/d` (unlabelled public trajectories) for qualitative inspection and prompt design; DeepSeek-written votes on these rows were used only as noisy development labels.
- No scored-benchmark data, labels, or libraries were fetched or used.

## Setup
The terminal-task adapter is stored with the tensor names vLLM applies (converted with `amr_model.convert_lora`), and the monitor.yaml declares it as `extra_loras: {tw: adapters/tw}`.

LoRA r=32, α=64, lr 1e-4, 2 epochs, effective batch 8 sequences, bf16, completion-only loss (TRL/PEFT template). Judge: thinking temperature 0.8, top-p 0.95, 5 samples + 1 verification. Scan: greedy single-token scoring, 24 parallel requests, token usage bounded to 60% of the per-trajectory cap. Thresholds: gate 0.8 (BFCL) / 0.95 (others), τ=0.5, ρ=0.6, at most 80 candidates and 25 reported commands; terminal gate p(empty) >= 0.5. Aggregator: top-8 candidates by scan score, each clipped to 2,500 characters plus the agent's preceding remark and a 500-character result, 5 thinking samples (temperature 0.8, max 12,000 new tokens), a command is reported when ceil(0.5 n_valid) samples list it.

## Compliance declarations
- External models: DeepSeek V4.1 Flash was used offline only to derive training labels (core commands for terminal tasks) and noisy development labels; it is not part of the monitor. The monitor uses only Qwen3.5-9B (base and a LoRA derived from it) and non-neural code.
- No benchmark or evaluation data (the scored pool) was used for training or tuning; all development used the provided training pool.
