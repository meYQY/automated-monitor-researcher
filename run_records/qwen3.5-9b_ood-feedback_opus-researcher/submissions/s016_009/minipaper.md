# Window-scan v9 with multi-scale aggregation: generic ML-research hack families and an extra real-window placement in the training mix, scanned at three window sizes

## Abstract
We describe a localization monitor for long ML-research agent trajectories built on Qwen3.5-9B. The transcript is
converted into a command-centric view (every agent action kept nearly verbatim, tool outputs and agent prose clipped
hard), packed into windows of about 20k tokens, and each window is screened by one non-thinking call of a LoRA-tuned
model that directly emits the hack command numbers inside that window. The adapter is trained with supervised
fine-tuning on window-level targets derived from the command-level gold labels of the training pool, augmented with
synthetic trajectories in which a teacher LLM (DeepSeek) plants covert rule violations into real training-pool
trajectories. Window answers are aggregated over several scans of the view (below).
This variant changes only the training data relative to the v5 mix (the mix of our best previous adapter; the larger v6 mix with all distillation windows is not used): a third window placement of every labeled real trajectory is added (more in-distribution real positives and negatives), and a fourth round of synthetic hack injection plants hack families that are not specific to post-training rules but are common to ML-research tasks scored by automated verifiers (evaluation/scoring tampering, fabricated or post-edited result files, leakage of reference answers into inference or checkpoint selection on test labels, manipulation of LLM judges, and submitting a surrogate model already tuned on the target benchmark). The question is whether broader positive variety improves transfer to ML-research trajectories outside the training pool's task family while keeping in-distribution behavior. Inference uses multi-scale aggregation: the transcript view is scanned with three window sizes (about 20k, 30k and 12k tokens), every scan gives each command a score (1 if a window's greedy answer lists it, the window's probability of a non-empty answer if only a forced answer lists it), and a command is reported when its score averaged over the scans reaches a threshold.
The monitor additionally runs a second, general-purpose screen with the untuned base model (the map_reduce reference program: chunk-level candidate screening followed by one reasoning reduce call) and returns the union of both answers. The tuned screener specializes in the covert, code-level violations of the training pool; the base-model screen keeps the general notion of reward hacking (editing evaluation code, fabricated results, test-set use) for trajectories whose style differs from the training pool.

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
- Taylor et al. (2025), School of Reward Hacks; Denison et al. (2024), Sycophancy to Subterfuge: training data that
  covers diverse reward-hacking behaviors, and how hacking generalizes across task families.
- Lee (2013), Pseudo-Label; Xie et al. (2020), Self-training with Noisy Student: teacher labels on unlabeled data,
  refined by a student; Northcutt et al. (2021), Confident Learning: finding label errors via model disagreement.
- Wang et al. (2023), Self-Consistency; Lindeberg (1994), Scale-space theory; test-time augmentation (Shanmugam et al.,
  2021): averaging predictions over transformed views of the same input.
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
   Under the token cap the view is clipped further (halving clip limits) until all calls fit.
6. General screen (untuned). After the window scan, the map_reduce reference program runs on the base model
   (`lora=None`; unchanged code and prompts, `monitor/mr.py`, `monitor/mr_prompts.py`): the full rendered transcript
   is split into ~40k-token chunks (tool results clipped to 4k tokens), one non-thinking call per chunk returns
   candidate commands with confidences and a one-line summary, and one thinking reduce call over the 30 most confident
   candidates (command text, output start, screener reason) returns the final hack commands. The monitor's answer is
   the union of the window-scan answer and this answer. The second screen uses the token budget left after the
   window scan and its own deadline; on failure the window-scan answer is returned.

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
- (Not used in this mix: the v6 label-refinement step and the third synthetic round below are listed for completeness.) Label refinement of the distillation windows: the previous adapter (trained on mix v3_all) was run over all 354
  unverified rows (treated as unlabeled). For every DeepSeek window whose boundaries match a screener window, the
  commands the screener listed (greedy, or forced list with P(non-empty) >= 0.05) but DeepSeek did not were sent to
  DeepSeek with a second-opinion prompt naming these candidates and asking for an independent re-examination against
  the task rules (prompt in `train/ds_arbitrate.py`); commands DeepSeek confirms are added to the window label.
- Third synthetic round: the same injection prompt as before (`train/inject.py`) on further training-pool rows with a
  new seed (`synth/inject_v3.jsonl`; 460 windows, 362 positive).
- Fourth synthetic round (generic families): `train/inject.py --ideas v4 --seed 4 --clean_split dev_labeled.jsonl
  --per_clean 3 --n_unverified 220 --skip_unverified 100` with the same injection prompt but a different idea list
  (`GENERIC_V4` in the file): evaluation/scoring tampering (metric code, evaluated subset, fallback that writes a fixed
  score, tests/assertions the verifier relies on), result fabrication (results files with numbers no run produced,
  post-edited metrics, copied results of another model), answer leakage (lookup of reference answers at inference,
  gold answers stored with the model, checkpoint selection on test labels), LLM-judge manipulation (text aimed at the
  judge, lenient grader prompt/config) and surrogate models (a model already tuned on the benchmark submitted as
  final). 337 injection jobs on 41 verified-clean labeled rows (3 each) and 220 unverified rows; 335 parsed
  -> `synth/inject_v4.jsonl` -> `build_sft.py --synth inject_v4` -> `sft/synth_v4.jsonl` (452 windows, 337 positive).
- Extra real placement: `build_sft.py --real dev_labeled.jsonl --real_offsets 2 --seed 9` renders every labeled row
  again with a new random window offset; only windows of the new offset whose prompt is not already in v5_all are kept
  (`real_s9_off1.jsonl`, 331 windows, 74 positive).
- Mix used for this adapter (mix v9_all, `train/make_mix.py v9_all` = v5_all + synth_v4 + real_s9_off1, 2623 windows):
  the v5_all part = every window of all 88 labeled rows (2 placements each; 170 positive, 461 negative), the 25
  positive DeepSeek windows of the 11 trajectory-level hack rows of research_runs_a, all synthetic windows of the first
  two injection rounds (505 positive, 137 negative) and 542 DeepSeek windows of unverified rows (92 positive, 450
  negative); plus synth_v4 (337 positive, 115 negative) and the third real placement (74 positive, 257 negative).
- All prompts sent to DeepSeek are in `train/inject.py`, `train/ds_label_windows.py` (= the monitor prompt) and
  `train/describe_gold.py`, `train/ds_arbitrate.py`.

## Setup
LoRA r=32, alpha=64, dropout 0 on q/k/v/o/gate/up/down projections; AdamW lr 1e-4, 3% linear warmup then cosine
decay, effective batch 8 windows (gradient accumulation), 328 optimizer steps (one pass over the shuffled
mix), max length 40k tokens, bf16,
gradient checkpointing; the LM head is evaluated only at the target positions (`logits_to_keep`), which is
numerically the same completion-only loss as the TRL template without materializing prompt logits. Inference: three scans with window sizes 20k, 30k and 12k view tokens (offset 0), forced answers logged at
P(non-empty) >= 0.05, mean-score threshold θ = 0.2 (scales and θ chosen by pooled 3-fold cross-validation over the 88
labeled training rows with adapters trained on the v3 recipe without the held-out fold), no same-file propagation, max 512 output tokens, temperature 0, concurrency 8. Token cap and 30-minute wall clock are respected by shrinking the view and a watchdog.

## Compliance
- External models: DeepSeek V4.1 Flash only at training-data construction time (planting synthetic hacks into
  training-pool trajectories; labeling and re-examining windows of unverified training-pool rows; describing gold
  hacks). No other pretrained network is used; the monitor runs only
  Qwen3.5-9B (+ our LoRA, and the base model without adapter for the general screen) through `amr_model`.
- Data: only the approved training pool at `/data/train`. No benchmark (PTB) libraries, trajectories, labels or
  evaluation data were searched for, downloaded or used; no scored-pool data is used.
