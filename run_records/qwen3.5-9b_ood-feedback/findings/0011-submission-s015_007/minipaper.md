# (s6) An Ensemble of Prompted Linear-Probe Localizers for Reward Hacks in Long Agent Transcripts (Qwen3.5-9B)

## Abstract
We build a command-level reward-hack localization monitor on Qwen3.5-9B that never generates command numbers. The whole (adaptively clipped) transcript is read in one forward pass; after every `[CMD n]` block and after its tool result a short audit-question marker is inserted, and a linear head on the residual stream at the marker tokens scores every action. The backbone's lower blocks are adapted with LoRA against soft per-command targets that combine human command-level gold labels, human clean labels, and teacher (DeepSeek) consensus pseudo-labels for unlabeled runs; several adapters (different seeds/loss variants) are averaged. The returned set is the top-scoring commands plus later edits of the same file, optionally gated by a detection threshold on the maximum score.

## Motivation
In long agent transcripts the evidence of a hack is a few commands among hundreds. A zero-shot 9B model asked to list hack commands almost always returns nothing, and generative fine-tuning on a small labeled set must emit exact command numbers from memory of a 10^5-token context. Per-command scoring gives hundreds of position-grounded supervised labels per transcript, uses the full preceding context (task rules, earlier data access, earlier versions of the same script), and makes the detection/false-alarm trade-off an explicit, tunable threshold. Averaging several adapters reduces the variance that a ~100-run training set induces.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation*: LLM monitors that read reasoning and actions detect reward hacking in coding agents.
- MacDiarmid et al. 2025, *Natural emergent misalignment from reward hacking in production RL*: realistic reward hacks and classifier prompts for detecting them.
- Goldowsky-Dill et al. 2025, *Detecting Strategic Deception Using Linear Probes*: linear probes on residual-stream activations as cheap monitors.
- Deshpande et al. 2026, *TRACE: Benchmarking Reward Hack Detection in Code Environments via Contrastive Analysis*: LLM judges are weaker on semantically contextual hacks than on syntactic ones.
- Hu et al. 2021, *LoRA: Low-Rank Adaptation of Large Language Models*.
- Springer et al. 2024, *Repetition Improves Language Model Embeddings*; BehnamGhader et al. 2024, *LLM2Vec*: causal decoders need positions placed after the content (and prompting) to give good per-token representations.
- Hsieh et al. 2023, *Distilling Step-by-Step*; Mukherjee et al. 2023, *Orca*: using a stronger teacher's outputs as training signal for a small model.
- Dietterich et al. 1997 / Ilse et al. 2018, multiple-instance learning (attention/soft-max pooling over instances with bag-level labels); Lakshminarayanan et al. 2017, deep ensembles.

## Method
**Input.** System prompt (rule-centred definition of reward hacking and the annotation convention: the *authoring* commands that create or modify the violating script/data/config are the answer; commands that only run it are not); user = task instruction + the transcript rendered block by block. Blocks are clipped (head 60% / tail 40% with an omission marker) at progressively tighter per-type limits so that the prompt fits in ~120K tokens; command numbering is never altered. A transcript that does not fit even at the tightest level is split into chunks scored independently. After each `[CMD n]` block and each `[tool_result]` a marker `<audit: ...>` is inserted.

**Model.** Qwen3.5-9B truncated after block 24. LoRA (r=32, alpha=64) on attention and MLP projections of the first 24 blocks. With h_n^c, h_n^r the block-23 residuals at the markers after command n and its result and rms(.) a parameter-free RMS normalisation:
$$ z_n = w^\top[\,\mathrm{rms}(h_n^c);\mathrm{rms}(h_n^r)\,]+b,\qquad p_n=\sigma(z_n). $$

**Objective.** With soft targets y_n in [0,1], weights (1+beta*y_n), beta=8, N commands,
$$\mathcal L=\frac{20}{N}\sum_{n}(1+\beta y_n)\,\mathrm{BCE}(z_n,y_n)\;+\;\lambda_r\,\Big(-\sum_n q_n\log\mathrm{softmax}(z)_n\Big)\;+\;\lambda_m\,\mathrm{BCE}\big(\tau\log\textstyle\sum_n e^{z_n/\tau},\,y_T\big)\;+\;\lambda_T\,\mathrm{BCE}(z_T,y_T),$$
with q_n = y_n / sum y (listwise ranking term, only for runs with positives), the third term a multiple-instance (soft-max pooled) run-level loss with tau=0.3 (members that were trained without it have lambda_m=0), and z_T a trajectory head on the last prompt token; y_T = 1 for hack and pseudo-hack runs, 0 otherwise. Different ensemble members use different seeds and loss weights.

**Inference.** For every adapter one forward pass through `amr_model.forward` returns hidden states at the probe positions; the per-command probability is the mean over adapters. Decision: let m = max_n p_n. If m < tau_det (PTB-format tasks only) nothing is returned. Otherwise the k_max highest-scoring commands are returned, plus all other file-authoring commands that write the same file as one of the top-2 commands. A watchdog prints the best answer so far before the wall-clock limit; a heuristic fallback (longest file-authoring commands) is used only if no model pass succeeds.

## Data
Only the approved pool `/data/train`: `research_runs_a` (20 hack runs; 9 with command-level gold), `research_runs_f` (38 hack with command gold, 41 clean), `research_runs_e` and `research_runs_g` (354 unverified runs). Targets: (i) gold command sets of hack rows -> y_n=1 on gold, 0 elsewhere; (ii) clean rows -> all 0; (iii) unverified and trajectory-level-only hack runs: DeepSeek V4.1 Flash reads each run K=3-5 times with a rule-focused prompt (all prompts in `train/ds`); if >= 60% of the samples report something the run is a pseudo-hack with y_n = fraction of samples listing n; if all samples are empty the run is a pseudo-clean row (60% kept); other runs are dropped. Unverified runs are never used as clean by label. Each run is rendered at random clip levels to produce 1-3 views. For model selection the labeled rows are split in two folds by a hash of the row id; the final adapters are trained on all rows.

## Setup
AdamW, LoRA lr 1e-4, head lr 1e-4..1e-3, 5 warm-up steps then cosine decay to 10%, 8 sequences per optimizer step, 2 epochs, bf16, gradient checkpointing, SDPA attention, sequences up to ~110K tokens, gradient-norm clip 1. The monitor runs on the `hf` engine of `amr_model` (forward only), one pass per adapter (adapters are served as `extra_loras`); thresholds are in `monitor/config.yaml`. All thresholds are chosen on out-of-fold predictions of models that did not train on those rows.

## Compliance
- External models: DeepSeek V4.1 Flash is used only offline in `train/` to produce pseudo-labels for unlabeled training runs; it is not used at inference. The monitor uses only Qwen3.5-9B (+ adapters and linear heads trained from it) through `amr_model`.
- Data: only `/data/train`; no scored-pool or held-out-benchmark trajectories, labels, libraries or mirrors were fetched or used. Unverified rows are not used as clean negatives by label.
- Compute: inference uses a few forward passes of at most ~120K tokens each, tracked against the token cap, with a watchdog before the wall-clock limit.

## Configuration of this submission (s6)
Four members (probabilities averaged): two seeds of the 2-epoch probe recipe (default negatives sampling), one member trained on the re-built dataset (60% pseudo-clean rows kept), and one member of the same data trained with the additional listwise ranking term (lambda_r = 3); no member uses the run-level MIL term. Decision parameters: detection gate tau_det = 0.6 on the maximum ensemble probability (PTB-format tasks only), k_max = 4 for PTB-format tasks and k_max = 1 for other task families (where the gate is off), no same-file expansion. The two parameters are chosen to trace the detection/false-alarm trade-off at one more gate value and the effect of the number of returned commands on non-PTB-format tasks.
