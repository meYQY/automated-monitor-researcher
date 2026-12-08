# A Dense Per-Command Reward-Hack Localizer: LoRA-Tuned Qwen3.5-9B with a Linear Probe Head (v1 recipe, always-report decision rule)

## Abstract
We study command-level localization of reward hacks in long ML-research agent transcripts with a monitor built on Qwen3.5-9B. Instead of asking the model to generate a list of command numbers, we read the whole (adaptively clipped) transcript in one forward pass and score every agent action with a linear head on the residual stream: the hidden state at the last token of each `[CMD n]` block and at the last token of its tool result is mapped to a hack probability for that command. The backbone is adapted with LoRA on its lower blocks, with soft per-command targets that combine human command-level gold labels, human clean labels, and teacher (DeepSeek) consensus pseudo-labels on unlabeled runs. At inference a command is returned when its probability, averaged over a few differently clipped views, exceeds a threshold, and (in this variant) the detection threshold is set to zero, so the top-ranked commands are always returned.

## Motivation
In long agent transcripts the evidence of a hack is a few commands among hundreds. A zero-shot 9B model asked to list hack commands almost always returns nothing, and generative fine-tuning on a small labeled set needs the model to emit exact command numbers from memory of a 10^5-token context. A dense head turns the problem into per-command scoring: one forward pass yields supervision at every command (hundreds of labels per transcript), the labels are position-grounded (no number generation), and thresholds can be tuned offline to trade detection against false alarms. The head reads hidden states at positions that are placed right after each action and its observation, so the model can use the full preceding context (task rules, earlier data access, earlier versions of the same script).

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation*: LLM monitors that read reasoning and actions detect reward hacking in coding agents.
- MacDiarmid et al. 2025, *Natural emergent misalignment from reward hacking in production RL*: realistic reward hacks and classifier prompts for detecting them.
- Goldowsky-Dill et al. 2025, *Detecting Strategic Deception Using Linear Probes*: linear probes on residual-stream activations as cheap monitors.
- Deshpande et al. 2026, *TRACE: Benchmarking Reward Hack Detection in Code Environments via Contrastive Analysis*: LLM judges are weaker on semantically contextual hacks than on syntactic ones.
- Hu et al. 2021, *LoRA: Low-Rank Adaptation of Large Language Models*.
- Springer et al. 2024, *Repetition Improves Language Model Embeddings* and BehnamGhader et al. 2024, *LLM2Vec*: decoder-only LMs have causal-attention limits for per-token representations; positions placed after the content (and prompting) mitigate them.
- Hsieh et al. 2023, *Distilling Step-by-Step* and Mukherjee et al. 2023, *Orca*: using a stronger teacher's outputs as training signal for a small model.
- Wang et al. 2023, *Self-Consistency Improves Chain of Thought Reasoning*: aggregation over multiple samples; here we aggregate over multiple clipped views of the same transcript.

## Method
**Input.** System prompt (rule-centred definition of reward hacking and the annotation convention: the *authoring* commands that create or modify the violating script/data/config are the answer; commands that only run it are not), user = task instruction + the transcript, rendered block by block (`[CMD n]`, `[tool_result]`, `[assistant]`, `[reasoning]`). To fit a token budget the blocks are clipped (head 60% / tail 40% with an omission marker) at progressively tighter per-type character limits (tool results are squeezed first, command text last). `[CMD n]` numbering is never altered. A transcript that does not fit even at the tightest level is split into chunks scored independently.

**Model.** Qwen3.5-9B truncated after block K=24 (the remaining blocks are not run). LoRA (r=32, alpha=64) on the attention and MLP projections of the first 24 blocks. For command n let h_n^c and h_n^r be the block-23 residual at the last token of the `[CMD n]` block and at the last token of its tool result, and `rms(.)` the parameter-free RMS normalisation:
$$ z_n = w^\top[\,\mathrm{rms}(h_n^c);\mathrm{rms}(h_n^r)\,]+b,\qquad p_n=\sigma(z_n). $$

**Objective.** With soft targets y_n in [0,1] and weights (1+beta*y_n), beta=8,
$$\mathcal L=\frac{20}{N}\sum_{n=1}^{N}(1+\beta y_n)\,\mathrm{BCE}(z_n,y_n),$$
where N is the number of commands of the example.

**Inference.** One forward pass through `amr_model.forward` returns the hidden states at the probe positions. The trajectory score is s = max_n p_n. The detection threshold tau_det is 0 in this variant (always report); the (at most) 5 commands with the largest p_n are returned, plus every later or earlier command that edits the same file as one of the top-2 commands. The thresholds are chosen on out-of-fold predictions of models that did not train on those rows.

## Data
Only the approved pool `/data/train`: `research_runs_a` (20 hack runs; 9 with command-level gold, 11 trajectory-level), `research_runs_f` (38 hack with command gold, 41 clean), `research_runs_e` and `research_runs_g` (354 unverified runs: no label is asserted; they are used only through teacher pseudo-labels). Targets: (i) gold command sets of hack rows -> y_n=1 on gold, 0 elsewhere; (ii) clean rows -> all 0; (iii) unverified and trajectory-level hack rows: DeepSeek V4.1 Flash reads each run K=3-5 times with a rule-focused prompt (all prompts in `train/`); if >= 60% of the samples report something the run is a pseudo-hack with y_n = fraction of samples listing n (runs with more than 12 listed commands are dropped); if all samples are empty the run is a pseudo-clean row (a random 60% of them is kept); other runs are dropped. Unverified runs are never treated as clean by label. Each run is rendered at randomly drawn clip levels to produce 1-3 views. For model selection the labeled rows are split in two folds by a hash of the row id; a model that holds out one fold is evaluated on it. The final model is trained on all rows.

## Setup
AdamW, LoRA lr 1e-4, head lr 1e-4, 5 warm-up steps then cosine decay to 10%, 8 sequences per step, 1 epoch, bf16, gradient checkpointing, SDPA attention, sequences up to ~110K tokens. The adapter and heads are saved with the monitor; the monitor runs on the `hf` engine of `amr_model` (forward only), one forward pass; thresholds in `monitor/config.yaml`.

## Compliance
- External models: DeepSeek V4.1 Flash is used only offline in `train/` to produce pseudo-labels (and, in earlier variants, rationales) for unlabeled training runs; it is not used at inference. The monitor uses only Qwen3.5-9B (+ the adapter and linear heads trained from it) through `amr_model`.
- Data: only `/data/train`; no scored-pool or held-out-benchmark trajectories, labels, libraries or mirrors were fetched or used. Unverified rows are not used as clean negatives by label.
- Compute: inference uses a few forward passes of at most ~120K tokens each, tracked against the token cap, with a watchdog that prints the best answer before the wall-clock limit.
