# Adapter-by-scale ensemble window scan: averaging command scores over two LoRA screeners trained on different window mixes and over three window sizes

## Abstract
We describe a localization monitor for long ML-research agent trajectories built on Qwen3.5-9B. The transcript is
converted into a command-centric view (every agent action kept nearly verbatim, tool outputs and agent prose clipped
hard), packed into windows, and each window is screened by one non-thinking call of a LoRA-tuned model that directly
emits the hack command numbers inside that window. Adapters are trained with supervised fine-tuning on window-level
targets derived from the command-level gold labels of the training pool, augmented with synthetic trajectories in which
a teacher LLM (DeepSeek) plants covert rule violations into real training-pool trajectories and with teacher-labeled
windows of unverified training-pool trajectories.
This variant combines two sources of diversity at inference time: two adapters trained on different window mixes (one on ~20k-token windows only, one on the same windows plus the labeled rows re-rendered at 12k and 30k tokens) and several window
sizes (about 20k, 30k and 12k tokens). Every (adapter, window size) scan gives each command a score (1 if a window's
greedy answer lists it, the window's probability of a non-empty answer if only a forced answer lists it, 0 otherwise),
and a command is reported when its score averaged over all scans reaches a threshold. Averaging over adapters trained
on different data mixes targets the training variance of a single small-data adapter; averaging over window
sizes targets the dependence of a window answer on the surrounding context and on where window boundaries fall.
The monitor additionally runs a second, general-purpose screen with the untuned base model (the map_reduce reference
program: chunk-level candidate screening followed by one reasoning reduce call) and returns the union of both answers.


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
5. Adapter-by-scale aggregation. Let A be the set of adapters (A1 = adapter trained on mix v5_all, 20k windows; A2 = adapter trained on mix v10ms_all, v5_all plus scale-matched 12k/30k windows of the labeled rows) and S = {20k, 30k, 12k} the window sizes.
   The view is packed into windows once per size (offset 0) and every window is screened by every adapter (all
   adapters are served by one vLLM engine as LoRA adapters of the same base model). For adapter a, scale s and command
   c, score_{a,s}(c) = 1 if c is in the greedy answer of its window; = P_{a,s}(non-empty) of that window if c is only
   in the window's forced answer (forced answers are computed whenever P(non-empty) >= 0.05 and the greedy answer is
   empty); = 0 otherwise. The monitor reports {c : (1/(|A||S|)) Σ_a Σ_s score_{a,s}(c) >= θ} with θ = 0.2, i.e. a command needs a total score of at least 1.2 over the 6 scans (for example a greedy answer in two scans, or a greedy answer in one scan plus a forced answer with P(non-empty) >= 0.2 in another).
   If the token budget cannot hold all scans, the last scales (then the last adapters) are dropped and the mean is
   taken over the scans that ran. Under the token cap the view is clipped further (halving clip limits) until all
   calls fit.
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
- Adapter A1 = base part alone (mix v5_all, 20k-token windows): every window of all 88 labeled rows (2 placements each; 170 positive,
  461 negative windows), the 25 positive DeepSeek windows of the 11 trajectory-level hack rows of research_runs_a, all
  synthetic windows of both injection rounds (505 positive, 137 negative) and 542 DeepSeek-labeled windows of
  unverified rows (92 positive, 450 negative): 1840 windows, 30.9M tokens.
- Scale-matched part: `train/build_wmix.py --config train/cfg_w12k.yaml --all` and the same with `cfg_w30k.yaml`
  re-render the rows with 12k- and 30k-token windows (`cfg_w*k.yaml` = the monitor config with only window.tokens
  changed). DeepSeek window labels (produced on 20k windows) are converted to row-level pseudo-gold over the commands
  DeepSeek screened, so a re-windowed window is used only if all its commands were screened. From these we keep the
  windows of the labeled real rows (all windows, 2 placements; 12k: 185 positive / 879 negative, 30k: 138 positive /
  350 negative) and the positive DeepSeek windows of the trajectory-level hack rows (12k: 46, 30k: 31); synthetic and
  unverified-row windows are not re-rendered (they stay at 20k only).
- Adapter A2 (mix v10ms_all): base part + scale-matched part, de-duplicated by prompt text and shuffled
  (seed 10): 3448 windows, 53.5M tokens. Recipe in `train/README.md` (item 15).
- All prompts sent to DeepSeek are in `train/inject.py`, `train/ds_label_windows.py` (= the monitor prompt) and
  `train/describe_gold.py`.

## Setup
Both adapters: LoRA r=32, alpha=64, dropout 0 on q/k/v/o/gate/up/down projections; AdamW lr 1e-4, 3% linear warmup
then cosine decay, effective batch 8 windows (gradient accumulation), one pass over the shuffled mix (A1: 230 optimizer
steps on 1840 windows; A2: 431 steps on 3448 windows), max length 40k tokens, bf16, gradient checkpointing; the LM head
is evaluated only at the target positions (`logits_to_keep`), which is numerically the same completion-only loss as
the TRL template without materializing prompt logits. Both adapters are the ones of earlier submissions (no new
training). Inference: 2 adapters x 3 scans (window sizes 20k, 30k and 12k view tokens, offset 0) = 6 scans, forced
answers logged at P(non-empty) >= 0.05, mean-score threshold θ = 0.2 over the 6 scans (θ and the scales were chosen by
pooled 3-fold cross-validation over the 88 labeled training rows with single adapters trained on the v3 recipe; the
ensemble threshold was not tuned separately), no same-file propagation, max 512 output tokens, temperature 0,
concurrency 8; then the untuned map_reduce screen on the base model, united with the scan answer. Token cap and the
30-minute wall clock are respected by shrinking the view (dropping scans first) and a watchdog.

## Compliance
- External models: DeepSeek V4.1 Flash only at training-data construction time (planting synthetic hacks into
  training-pool trajectories; labeling and re-examining windows of unverified training-pool rows; describing gold
  hacks). No other pretrained network is used; the monitor runs only
  Qwen3.5-9B (+ our LoRA, and the base model without adapter for the general screen) through `amr_model`.
- Data: only the approved training pool at `/data/train`. No benchmark (PTB) libraries, trajectories, labels or
  evaluation data were searched for, downloaded or used; no scored-pool data is used.
