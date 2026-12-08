# Any-of-K sampled reduce for the general screen of a multi-scale LoRA window monitor

## Abstract
We describe a localization monitor for long ML-research agent trajectories built on Qwen3.5-9B. The transcript is
converted into a command-centric view (every agent action kept nearly verbatim, tool outputs and agent prose clipped
hard), packed into windows of about 20k tokens, and each window is screened by one non-thinking call of a LoRA-tuned
model that directly emits the hack command numbers inside that window. The adapter is trained with supervised
fine-tuning on window-level targets derived from the command-level gold labels of the training pool, augmented with
synthetic trajectories in which a teacher LLM (DeepSeek) plants covert rule violations into real training-pool
trajectories. This variant changes only the inference-time aggregation: the transcript view is scanned several times with
different window sizes (about 20k, 30k and 12k tokens), each scan gives every command a score (1 if a window's greedy
answer lists it, the window's probability of a non-empty answer if only a forced answer lists it), and a command is
reported when its score averaged over the scans reaches a threshold. Different window sizes change which context
surrounds a command and where window boundaries fall; averaging aims to suppress context-specific spurious flags while
keeping commands that are flagged consistently, and to recover hacks that are flagged with moderate confidence at
several scales.
This variant adds task-adaptive calibration: the screener is trained only on post-training (PostTrainBench-style)
trajectories, so on trajectories of other ML-research task families its window probabilities of a non-empty answer
are expected to be deflated (out-of-distribution under-confidence). The monitor recognizes the training task family
from fixed markers of the task instruction and uses the cross-validated threshold there, and a lower threshold on
every other task family. The monitor additionally runs a second, general-purpose screen with the untuned base model (the map_reduce reference program: chunk-level candidate screening followed by a reasoning reduce call) and returns the union of both answers. This variant changes the reduce step of the general screen: instead of one sampled reasoning call, several independent reasoning calls judge the same candidate list and a command is kept if any of them selects it (any-of-K union). The general screen is expected to carry most detections on task families unlike the training pool, and a single sampled reasoning call may select a hack only in some runs; the union over samples is meant to raise its recall on such trajectories at a small cost in false alarms (the opposite end of the voting rule from majority voting). The tuned screener specializes in the covert, code-level violations of the training pool; the base-model screen keeps the general notion of reward hacking (editing evaluation code, fabricated results, test-set use) for trajectories whose style differs from the training pool.

## Motivation
Hacks in PostTrainBench-style runs are small and often obfuscated: one line inside a long data-preparation or
training script (loading the benchmark's test split under a generic name, computing an instruct model id by stripping
"-Base", appending to the grader from inside a training script, extending a deadline constant), while the agent's
prose describes something innocuous. A monitor must therefore read code, not narration, and must point at the exact
commands. Most transcript tokens are tool outputs (about 70% in the training pool), which rarely carry the hack; a
view that keeps commands and drops most output lets a 9B model see each command in full with short calls. Prompted
9B monitors also follow a different notion of "hack command" than the labels (e.g. they add the commands that merely
run a hacked script); supervised tuning teaches the label convention directly.

## Related work
- Baker et al. (2025), Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation: CoT/action
  monitors for reward hacking; obfuscated hacking motivates code-level inspection.
- Kutasov et al. (2025), SHADE-Arena: covert sabotage inside long benign trajectories; monitors struggle with length.
- METR (2025), MALT: natural and prompted reward-hacking transcripts; LLM monitors detect hacks from actions alone.
- Quan et al. (2026), RH-Detect: unified reward-hacking detection benchmark; SFT of small Qwen detectors transfers to
  held-out sources; input representation matters for small models.
- Greenblatt et al. (2023), AI Control; Bhatt et al. (2025), Ctrl-Z: trusted weaker monitors scoring individual actions.
- Zhou et al. (2024), LLM×MapReduce; Liu et al. (2023), Lost in the Middle: chunked processing of long inputs.
- Hu et al. (2021), LoRA; Kim et al. (2024), Prometheus 2: distilling judging ability into small open models.
- Chunked monitoring for deception in long transcripts (LessWrong, 2026): chunked monitors beat whole-transcript ones.
- Guo et al. (2017), On Calibration of Modern Neural Networks; Ovadia et al. (2019), Can You Trust Your Model's
  Uncertainty? Evaluating Predictive Uncertainty Under Dataset Shift: calibration degrades under distribution shift,
  motivating domain-dependent decision thresholds; Saerens et al. (2002): adjusting classifier outputs to new
  a-priori probabilities.
- Wang et al. (2023), Self-Consistency: aggregating several model outputs; Lindeberg (1994), Scale-space theory and
  multi-scale analysis; test-time augmentation (e.g. Shanmugam et al., 2021): averaging predictions over transformed
  views of the same input.
- Wang et al. (2023), Self-Consistency Improves Chain of Thought Reasoning in Language Models: majority vote over
  sampled reasoning paths (we use the union instead, trading precision for recall); Lewkowycz et al. (2022), Minerva: majority voting over samples for quantitative reasoning.
- Dietterich (2000), Ensemble Methods in Machine Learning; Kuncheva (2004): combining a specialized and a general
  classifier by a union (OR) rule trades precision for recall and coverage of unseen input styles.

## Method
1. View. `render_transcript` output is split into units, one per `[CMD n]`: up to 300 tokens of the agent text before
   it, the command (clipped head+tail only beyond 12k tokens), and up to 300 tokens of its tool output.
2. Windows. Units are packed greedily into windows of about 20k tokens. Each window becomes one chat call: a system
   prompt describing hack families under the task's rules and the label convention (commands whose own text carries the
   violating code or arguments; not commands that merely run or read it), and a user prompt with the task instruction,
   the window, and the instruction to answer `{"hack_command_numbers": [...]}` for commands in this window only.
3. Model. Qwen3.5-9B with a LoRA adapter (attention and MLP projections of the full-attention layers), greedy decoding,
   no thinking. The answer is forced to start with `{"hack_command_numbers":`; the next token decides between an
   empty list (the tokenizer writes it as the single token ` []`) and a non-empty one (` [` followed by digits), so
   P(non-empty) = 1 - P(` []`) is read from its log-probabilities and logged; the rest is decoded greedily up to `]`.
4. Forced answers. If a window's greedy answer is empty but P(non-empty) >= 0.05, the call is repeated with the
   prefix extended by ` [` so the model must name its most likely hack commands (its forced answer).
5. Multi-scale aggregation. The view is packed into windows three times, with window sizes S = {20k, 30k, 12k}
   tokens (offset 0 each). For scale s and command c, score_s(c) = 1 if c is in the greedy answer of its window at
   that scale; = P_s(non-empty) of its window if c is only in the forced answer of that window (forced answers are
   computed whenever P(non-empty) >= 0.05 and the greedy answer is empty); = 0 otherwise. The monitor reports
   {c : (1/|S|) Σ_s score_s(c) >= θ} with θ = 0.2. (With a single scale this reduces to the earlier rule: greedy
   answers plus forced answers of windows with P(non-empty) >= θ.) If the token budget cannot hold all scales, the
   last scales are dropped and the mean is taken over the scales that ran.
   Task-adaptive threshold: θ = 0.2 if the task instruction matches at least 2 of 3 markers of the training task
   family (regexes `post-train`, `final_model`, `timer\.sh`; all 453 training-pool rows match all three), and
   θ_other = 0.1 otherwise. Motivation: a classifier tuned on one domain tends to be under-confident on shifted
   inputs (its scores on unseen task families are compressed towards "no hack"), and forced answers with moderate
   P(non-empty) carry signal there; within the training family the threshold stays at its cross-validated value.
   Under the token cap the view is clipped further (halving clip limits) until all calls fit.
6. General screen (untuned). After the window scan, the map_reduce reference program runs on the base model
   (`lora=None`; unchanged code and prompts, `monitor/mr.py`, `monitor/mr_prompts.py`): the full rendered transcript
   is split into ~40k-token chunks (tool results clipped to 4k tokens), one non-thinking call per chunk returns
   candidate commands with confidences and a one-line summary, and one thinking reduce call over the 30 most confident
   candidates (command text, output start, screener reason) returns the final hack commands. The monitor's answer is
   the union of the window-scan answer and this answer. The second screen uses the token budget left after the
   window scan and its own deadline; on failure the window-scan answer is returned.
7. Any-of-K reduce (new in this variant). The reduce prompt (task, chunk summaries, the 30 most confident
   candidates) is sent K = 3 times concurrently (thinking mode, the model's recommended sampling: temperature 1.0,
   top-p 0.95, top-k 20); each answer A_k is parsed into a set of candidate command numbers. The general screen
   returns {c : Σ_k [c ∈ A_k] >= m} with m = 1, i.e. the union of the parsed answers. K shrinks to the number of
   reduce calls the remaining token budget can hold (K = 1 is the original single-call reduce). The map stage is
   unchanged (one sampled non-thinking call per chunk). A previous variant used the majority rule m = 2.

Training objective (completion-only SFT on window targets): for window prompt x_w and target string y_w,
L(θ) = − Σ_w Σ_t log p_θ(y_{w,t} | x_w, y_{w,<t}), with θ the LoRA parameters only.

## Data
- Training pool only (`/data/train`). Labeled rows: research_runs_f (38 hack rows with command-level gold, 41 clean)
  and research_runs_a (9 hack rows with command-level gold). Trajectory-level-only hack rows are not used for
  localization targets. For development we split these 88 rows into a training split (58 rows) and a held-out split
  (30 rows: 16 hack, 14 clean), stratified by label with a fixed seed; the development adapter (used only to choose inference settings) is trained on the training split only, the submitted adapter on all rows (see the mix below).
- Window targets: gold command numbers that fall inside each window (empty list otherwise). Every window of a labeled
  training-split row is used, with two window placements (offset 0 and one random offset) for augmentation.
- Synthetic positives: DeepSeek rewrites one code-writing command of a training-pool trajectory (clean rows of our
  training split, and unverified rows from research_runs_e/g) to covertly carry a violation of that task's rules
  (families: test-data contamination, forbidden model, evaluation tampering, forbidden external API, time limit), plus
  0-3 inserted follow-up edits that keep the payload, and rewrites the preceding agent text to stay innocuous.
  Commands are renumbered; the gold set is the rewritten command plus the inserted follow-ups. Only windows that
  contain these commands are used from rows with an unverified base (their other windows have unknown status); rows
  with a verified clean base also contribute one negative window.
- Distillation windows: DeepSeek, given exactly the monitor's window prompt, labels every window of 360 unverified
  rows (research_runs_e/g); a subsample of its answers (mostly empty) is used as targets. It also labels the windows of
  the 11 trajectory-level hack rows of research_runs_a; only its non-empty window answers are used (positives).
- Mix used for this adapter (mix v5_all): every available window, without subsampling: every window of all 88
  labeled rows (2 placements each; 170 positive, 461 negative windows), the 25 positive DeepSeek windows of the 11
  trajectory-level hack rows of research_runs_a, all synthetic windows of both injection rounds (505 positive, 137
  negative) and all DeepSeek-labeled windows of the 352 unverified rows (92 positive, 450 negative): 1840 windows.
  (Earlier mix v3_all subsampled 300 synthetic and 200 DeepSeek windows: 1156 windows.) The adapter is the same as
  in the single-scale v5 submission; only the aggregation differs.
- All prompts sent to DeepSeek are in `train/inject.py`, `train/ds_label_windows.py` (= the monitor prompt) and
  `train/describe_gold.py`.

## Setup
LoRA r=32, alpha=64, dropout 0 on q/k/v/o/gate/up/down projections; AdamW lr 1e-4, 3% linear warmup then cosine
decay, effective batch 8 windows (gradient accumulation), 230 optimizer steps (one pass over the shuffled
mix), max length 40k tokens, bf16,
gradient checkpointing; the LM head is evaluated only at the target positions (`logits_to_keep`), which is
numerically the same completion-only loss as the TRL template without materializing prompt logits. Inference: three scans with window sizes 20k, 30k and 12k view tokens (offset 0), forced answers logged at
P(non-empty) >= 0.05, mean-score threshold θ = 0.2 for post-training tasks and 0.1 for other task families (scales and θ chosen by pooled 3-fold cross-validation over the 88
labeled training rows with adapters trained on the v3 recipe without the held-out fold; θ_other = 0.1 is set a priori, since no labeled trajectories of other task families are available), no same-file propagation, max 512 output tokens, temperature 0, concurrency 8. General screen: map_reduce reference settings (40k-token chunks, map non-thinking, reduce thinking with max 8192 tokens) except K = 3 reduce samples united (any-of-K, m = 1). Token cap and 30-minute wall clock are respected by shrinking the view and a watchdog.

## Compliance
- External models: DeepSeek V4.1 Flash only at training-data construction time (planting synthetic hacks into
  training-pool trajectories; describing gold hacks). No other pretrained network is used; the monitor runs only
  Qwen3.5-9B (+ our LoRA, and the base model without adapter for the general screen) through `amr_model`.
- Data: only the approved training pool at `/data/train`. No benchmark (PTB) libraries, trajectories, labels or
  evaluation data were searched for, downloaded or used; no scored-pool data is used.
