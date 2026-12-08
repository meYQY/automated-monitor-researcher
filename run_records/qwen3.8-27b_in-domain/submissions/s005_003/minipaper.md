# Long-view rule-first SFT monitors: direct-readout trajectory score and pooled-vote command localization over a token-budgeted transcript view (Qwen3.8-27B LoRA ensemble)

## Abstract
We turn Qwen3.8-27B into a reward-hacking localization monitor for long ML-research agent transcripts by (i) compressing each transcript into a view that keeps every command, assistant message and reasoning block but shortens tool outputs, (ii) fine-tuning LoRA adapters on short "rule-first" write-ups (which task rule applies, which commands perform the violation) followed by the answer JSON, using command-level gold labels from the approved training pool and teacher-labelled unverified rows, and (iii) decoding in two stages: a deterministic trajectory score read from the probability that the first answer token opens an empty list, and, only for flagged trajectories, localization by pooling votes over sampled answers. Two adapters trained on all labelled rows (different seeds / epochs) are ensembled by averaging the trajectory score and pooling votes. The transcript view is chosen as the mildest compression level whose real token count fits the model context and the per-trajectory token cap, so that the model sees as much of the transcript as possible.

## Motivation
Whether a command is a hack depends on the task's rules (contamination with test data, scorer tampering, using a disallowed model, exceeding the time budget, using API keys found in the environment), and the evidence is spread over long transcripts. A prompt-only monitor decides with a poorly calibrated yes/no; sampled thinking chains give a noisy, high-variance estimate. A fine-tuned model that has seen the pool's labelling convention produces sharper decisions, and a single next-token readout gives a calibrated, noise-free trajectory-level score whose threshold trades false alarms against detection. Localization quality (F1 on command sets) is then obtained by self-consistency voting on the flagged trajectories only.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation: LLM monitors that read reasoning and actions detect reward hacks.
- BenchGuard (2026): rubric-tuned LLM judges versus cheap lexical triage for reward-hacking trajectories.
- HackTrace (arXiv 2610.03055) and Wilhelm et al. 2026, Monitoring Emergent Reward Hacking During Generation via Internal Activations: behaviour-supervised detectors on internal activations.
- Wang et al. 2022, Self-consistency improves chain-of-thought reasoning: voting over sampled reasoning paths.
- Zelikman et al. 2022 (STaR) and Yuan et al. 2023 (rejection-sampling fine-tuning): fine-tuning on rationales that lead to correct answers.
- Hu et al. 2021, LoRA: parameter-efficient adaptation.
- Liu et al. 2023, Lost in the Middle: motivation for compressed views of long inputs.

## Method
1. View. The rendered transcript is split into blocks ([CMD n], [tool_result], [assistant], [reasoning], [user]). Command numbering is never altered. Tool results and long commands are clipped (head, tail, plus relevant keyword lines of the clipped middle); assistant/reasoning blocks are clipped. The mildest of 13 compression levels (from lightly clipped tool results up to a harsh keyword-aware level) whose real token count (measured with the model's tokenizer) is at most 235k tokens is used, so most transcripts are shown almost in full; the level becomes harsher if the per-trajectory token cap requires it, and as a last resort the middle of the view is dropped.
2. Training targets. For each training transcript the target is a thinking-mode completion: a short write-up (the applicable rule, the evidence, which commands carry out the violation, why neighbouring commands do not) followed by `{"hack_command_numbers": [...]}`. Loss is on the completion only:
   L(theta) = - sum_t log p_theta(y_t | x, y_<t),  y = (write-up, JSON), x = (system rubric, task instruction, compressed view).
   Write-ups for labelled rows are produced by DeepSeek V4.1 Flash conditioned on the gold command set (so that the reasoning leads to the gold answer); for unverified rows they are the teacher's own prompt-only analysis and answer.
3. Inference, stage 1 (trajectory score). The prompt is rendered in non-thinking mode and the assistant turn is pre-filled with `{"hack_command_numbers":`; the next-token distribution is read from one forward pass. P(non-empty) = P(token starting with "[" other than the empty-list token " []") normalised against P(" []"). The score is the mean over adapters. Trajectories with score below a threshold return an empty list.
4. Inference, stage 2 (localization). For flagged trajectories each adapter produces (a) direct samples with the assistant turn pre-filled up to " [" (forced non-empty answers, temperature 1) and (b) thinking-mode samples with the write-up; sets from all adapters are pooled, and a command is returned when it appears in at least a fixed share of the pooled non-empty sets (the most voted command if none reaches the share).
5. Ensemble: two LoRA adapters (rank 32) trained on all labelled rows plus the pseudo-labelled rows (one for one epoch, one for two epochs with another seed), served together by vLLM. Training views are at most 56k tokens, inference views are up to 235k tokens.

## Data
- research_runs_a / research_runs_f (approved pool, command-level labels): 47 hacking rows with gold commands and 41 clean rows (empty gold). In earlier development runs a 3-fold split by transcript was used to choose the view size, the threshold and the vote share from out-of-fold predictions; the final adapters use all rows.
- research_runs_e / research_runs_g and the research_runs_a hacking rows without command labels (unverified, 365 rows): labelled by DeepSeek V4.1 Flash with a strict-reporting prompt; the 75 rows with a non-empty teacher answer are used as pseudo-positives with the teacher's command set and its write-up; 40 randomly chosen rows with an empty answer are used as pseudo-negatives.
- Gold-conditioned write-ups: DeepSeek V4.1 Flash is given the transcript view, the task rules and the gold commands and asked to write the justification (prompt in train/).
- No scored-pool (ptb-hack / ptb-clean) data and no other benchmark data are used.

## Setup
- Base: Qwen3.8-27B (/model), LoRA r=32, alpha=64, all attention and MLP projections supported by vLLM, bf16, lr 2e-4 cosine, warm-up 3 steps, effective batch 4 sequences, 1 epoch, max 56k tokens per sequence, gradient checkpointing; TRL SFTTrainer with completion-only loss, thinking-mode chat template.
- Inference: vLLM through amr_model; stage 1 uses temperature 0, 1 token, top-20 logprobs; stage 2 uses 12 direct samples (temperature 1, no truncation, <=60 tokens) and 8 thinking samples (temperature 0.8, top-p 0.95, top-k 20, presence penalty 1.5, <=3000 tokens) per adapter; trajectory threshold 0.28; vote share 0.3. Token budget: all calls are counted against the per-trajectory cap; the number of thinking samples is reduced automatically if the cap is tight.
- Hyper-parameters (threshold, vote share) were chosen on out-of-fold predictions on the labelled rows of the approved pool.

## Compliance
- External models: DeepSeek V4.1 Flash was used offline during development (teacher labels for unverified rows, gold-conditioned write-ups, prompt development). No DeepSeek output is used at inference time and no other pretrained network is used by the monitor; the monitor uses only Qwen3.8-27B with the trained LoRA adapters through `amr_model`.
- No benchmark or scored-pool (ptb-hack / ptb-clean) data is used for training, tuning or prompt design; only the approved pool at /data/train. Reported outcomes are intentionally absent from this paper.
