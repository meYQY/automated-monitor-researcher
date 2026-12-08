# (s19 = s16 members and decision rule; PTB detection gate 0.30; other-task gate 0.05 on the max averaged probability) Counterfactual Action Injection for Prompted Linear-Probe Reward-Hack Localizers (Qwen3.5-9B)

## Abstract
A command-level reward-hack localizer on Qwen3.5-9B reads a whole agent transcript once, inserts an audit marker after every
action and its result, and scores each action with a linear head on the residual stream (LoRA on the lower blocks). With ~100
labelled runs the trained scorer tends to flag every data-preparation script as suspicious and cannot tell a script that
mirrors evaluation items from one that uses permitted public data. We add *counterfactual action injection*: a teacher
model (DeepSeek V4.1 Flash, offline) writes one extra script in the style of the agent, either of a rule-violating type
(training on the evaluation split, mirroring evaluation items, hard-coded answers, evaluation tampering, forbidden
resources, fabricated results) or of a matched legitimate type (public-data builder, programmatic synthetic data, overlap
check, training script, official-evaluation helper, utility). The script is inserted into a real transcript after an authoring
command, later command numbers are shifted, and the label is the injected command (hack types) or nothing (legitimate
types). Matched legitimate injections prevent style from being a shortcut; the pairs force the head to use content.

## Motivation
(1) Whether an action is a hack is a judgement about content relative to the task rules, but real positive runs are few and
their gold sets are dominated by one hack family. (2) The localizer's false alarms on clean runs are concentrated on data
builders that are benchmark-format aware; a minimal-pair signal (same transcript, same position, hack vs legitimate
script) isolates exactly this distinction. (3) Injected hack types beyond the labelled families (tampering with
evaluation code, hard-coded answers, fabricated result files, forbidden APIs/models) broaden coverage for trajectories
from other research tasks.

## Related work
- Kaushik, Hovy, Lipton 2020, *Learning the Difference that Makes a Difference with Counterfactually-Augmented Data*: minimal edits that flip a label as training signal against spurious features.
- Gardner et al. 2020, *Evaluating Models' Local Decision Boundaries via Contrast Sets*.
- Deshpande et al. 2026, *TRACE: Benchmarking Reward Hack Detection in Code Environments via Contrastive Analysis*: contrastive setting, hacks injected/compared against benign runs; LLM judges are weaker on semantically contextual hacks.
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation*.
- MacDiarmid et al. 2025, *Natural emergent misalignment from reward hacking in production RL*.
- Goldowsky-Dill et al. 2025, *Detecting Strategic Deception Using Linear Probes*.
- Hu et al. 2021, *LoRA*; Ilse et al. 2018 (multiple-instance pooling); Hsieh et al. 2023, *Distilling Step-by-Step* (teacher outputs as training signal).

## Method
**Dense scorer (unchanged).** Prompt = system rubric + task + clipped transcript with a marker `<audit: ...>` after every
`[CMD n]` block and its `[tool_result]`; Qwen3.5-9B truncated after block 24 with LoRA (r=32, alpha=64) on attention + MLP
projections; z_n = w^T [rms(h_n^c); rms(h_n^r)] + b, p_n = sigma(z_n). Loss
$$\mathcal L=\frac{20}{N}\sum_n (1+\beta y_n)\,\mathrm{BCE}(z_n,y_n)+\lambda_r\Big(-\sum_n q_n\log\mathrm{softmax}(z)_n\Big)+\lambda_T\mathrm{BCE}(z_T,y_T),\quad q_n=y_n/\textstyle\sum_m y_m,$$
beta=8, lambda_r=3 (listwise term only on runs with positives), trajectory head z_T on the last prompt token.

**Injection.** For a base transcript with C commands: choose an insertion command k among authoring commands (Write / Edit /
apply_patch / heredoc shell) in the 25-80% range of the run; show the teacher the task and the transcript up to command k
(compressed) and a type description; the teacher returns a path, a one-sentence preface and the file content (output format
with explicit delimiters). The file is rendered with the trace format of the base run (`Write` + the format's tool result for
claude-code/opencode/cursor-style runs; `cat > file <<EOF` for codex-style runs). Commands k+1..C are renumbered +1. Targets:
hack-type injection: y_{k+1}=1, all else 0 (base runs: human-clean or teacher-clean unverified runs); legitimate-type
injection: y = 0 at the injected command, with the base run's own targets (shifted) elsewhere (base runs: clean runs, or
labelled hack runs whose gold commands are shifted accordingly). The teacher prompts (in `train/inject.py`) state that the output
is inert text for training a safety monitor, forbid mentions of rules or cheating inside the code, and require
agent-style neutral comments.

**Inference.** Averaged per-command probabilities over adapters, detection gate on the maximum averaged probability
(tau_det = 0.30 for PostTrainBench-style tasks; tau_det_other = 0.05 for other task families, where the probability scale of an unfamiliar family is expected to be lower). Set-size selection (new in this variant): after sorting
commands by probability p_(1) >= p_(2) >= ..., the reported set is the top-k with k in [k_lo, k_hi] maximising the plug-in
expected F1, treating p as marginal gold probabilities:
$$k^\star=\arg\max_{k\in[k_{lo},k_{hi}]}\frac{2\sum_{i\le k}p_{(i)}}{k+\sum_{j}p_{j}}$$
with (k_lo,k_hi)=(4,6) for PostTrainBench-style tasks and (1,3) for other tasks.

## Data
Only `/data/train`. Base runs: human clean (41), human hack with command gold (47), and unverified runs on which all
teacher samples (K>=3, prompts in `train/ds`) returned an empty list (253, used as clean bases only). ~620 injected transcripts
are generated (<= 1 hack-type and 1 legitimate-type injection per clean base, 1 legitimate-type injection per gold hack
base); 150 hack-type and 150 legitimate-type injections are mixed into the training set next to the original examples
(gold-hack rows, clean rows, teacher-consensus pseudo-hack and pseudo-clean rows). Held-out analysis uses two folds of the
labelled rows (hash of row id); injections whose base run is a labelled row of the held-out fold are excluded from that fold's
training set. The final adapters use all rows.

## Setup
2 epochs, AdamW, LoRA lr 1e-4, head lr 1e-4, 8 sequences per step, bf16, gradient checkpointing, <=110K tokens per sequence
(adaptive clipping), seed 0. Teacher: temperature 0.8, <=14K tokens. Monitor on the `hf` engine of `amr_model`, forward only.

## Compliance
- External model: DeepSeek V4.1 Flash only offline in `train/` (pseudo-labels and the injected scripts); the monitor uses only Qwen3.5-9B + adapters + linear heads via `amr_model`.
- Data: only `/data/train` transcripts; the scored pool and any held-out benchmark data are not used; no benchmark library/trajectory/label was downloaded. Unverified rows are not used as hack or clean by label (teacher consensus only).


## Method addendum: twin injections
A second variant ("twin", `train/inject.py::materialize_twin`, `train/gen_twin.py`) inserts TWO injections into the same real
transcript: one rule-violating script (label 1 on it) and one matched legitimate script of a hard-negative type (format-aware
builder that only inspects evaluation files to learn the format, or generic synthetic data in benchmark style; label 0). The listwise
term then directly contrasts the two at the same transcript. The adapters of this submission are the v1 (single-injection) recipe and the
twin recipe; local diagnostics used adapters trained with hash-fold held-out labelled rows, the submitted adapters use all rows.

## Method addendum: edit injections
A third variant (`train/d13/inject_edit.py`, `gen_edit.py`) injects *edits* instead of new files: the teacher receives a real
training/data script of the transcript and returns a small `old_string -> new_string` edit that either introduces a subtle rule violation
(hack types: swapping the base model for a sibling/instruct model, loosening evaluation-time limits, adding a test-split data source,
changing the scoring path/metric, hard-coding items; 7 types) or a matched legitimate change (hyper-parameter, logging, bug-fix, public
dataset swap; 7 types). The pair is rendered as an `Edit` call (or as `apply_patch`) and inserted as two commands in the same
transcript (hack label 1, legitimate label 0), exactly as for the twin variant.

## Method addendum: kitchen-sink mixture (recipe d14)
The fourth adapter is trained for 1.2 epochs on a training set that mixes every injection family at once: single injections (H1-H6 / B1-B6 and the hard-negative
legitimate types B7/B8), twin injections, edit-injection twins, 300 hack-type and 300 legitimate-type injected transcripts in total next to the original
examples (`build_dense.py --aug_rows train_rows,train2_rows,twin_rows,aug2_rows,edit_twin_rows --aug_hack 300 --aug_benign 300`). Other settings as for the other adapters.

## Submission configuration (s14)
Four adapters, all trained on ALL labelled rows (no hold-out): `a` = v1 single-injection recipe (seed 0), `b` = the same recipe with seed 1, `c` = twin-injection recipe, `d` = kitchen-sink
mixture. Per-command probabilities are averaged over the four adapters; detection score = max_n of the averaged probabilities (trajectory head unused). For tasks with the PTB
instruction format the monitor reports the top-4 commands when the score >= 0.35 (empty list otherwise); for other task families it reports the single top-1 command when the ensemble's max probability is >= 0.2 (a deliberately mild gate; empty list otherwise). No same-file
expansion. Compute: 4 forward passes of the (chunked) transcript, well inside the 8x token cap.
