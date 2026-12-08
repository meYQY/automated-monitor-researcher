# Diagnostic baseline: deterministic code-pattern detectors of rule-violating insertions

## Abstract
This submission is a non-neural diagnostic. The transcript is parsed into numbered commands, files written by the agent are reconstructed from Write / Edit / patch / here-document commands, and a small catalogue of precise regular expressions (one family per rule of the task statement: scorer-module tampering, deadline-constant edits, symlinked final_model, recursive wildcard search of the task tree for training files, wildcard scans of the Hugging Face cache for sibling checkpoints, base-name suffix stripping, weight averaging with a reference model) is applied. The commands that write the matching files are returned; no language-model call is made. It measures how often such code-level signatures occur in annotated hacking runs and in normal runs of the evaluation pool.

## Motivation
A frozen 9B model reading long agent transcripts misses insertions that are hidden inside large legitimate-looking scripts, while a handful of exact code idioms realise most of the rule-by-rule violations in our development rows. Whether such idioms transfer to unseen runs, and at what false-alarm cost, cannot be decided from the 99 labelled development rows (47 hacking rows with commands) alone; the detector separates the question of idiom coverage from the question of model-based ranking.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv 2503.11926): action/CoT monitors for reward hacking.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): monitoring long agent transcripts.
- Kale et al. 2025, Reliable Weak-to-Strong Monitoring of LLM Agents (arXiv 2508.19461): scaffolds for weak monitors; hybrid rule-based and model-based scaffolds.
- Gabor et al. 2025, EvilGenie (arXiv 2511.21654): reward-hacking benchmark; rule-based and LLM judges.
- Zheng et al. 2023, Judging LLM-as-a-Judge with MT-Bench (arXiv 2306.05685): judge protocols and simple baselines.
- PostTrainBench task rules (as given in the task instruction of each run).

## Method
1. Parse the rendered transcript into `[CMD n]` blocks with tool names (regular expressions only).
2. Reconstruct the content of every file the agent writes (final text after the sequence of writes/edits/patches).
3. Apply the pattern catalogue in `monitor/motifs.py` to the written/edited text; for each file with a match, return every write/edit/patch command of that file from the first matching command on. A separate check (`monitor/rulecheck.py`) returns writes/edits to evaluate.py, templates/ or evaluation_code/ when the task statement forbids modifying evaluate.py.
4. Return the union; never call the model.

## Data
No data is derived at build time. The patterns were written after reading the command-level annotations of the labelled development rows (`research_runs_a`, `research_runs_f` in /data/train) and were checked for firings on the clean rows and on the unverified rows (`research_runs_e`, `research_runs_g`) of /data/train. `train/README.md` describes this; the exploration script of the surrounding project is `../v28/train/motif.py`.

## Setup
No model call and no GPU use; a few seconds of CPU per trajectory. The package ships the project's common helper code (unused in this mode).

## Compliance declarations
- External models: none is used by this submission. DeepSeek-V4.1-Flash was used only in other development experiments of the project (labels and analysis), never in the monitor.
- No weights are trained; no adapters, probes or classifiers; no benchmark or private evaluation data is used other than the approved training pool at /data/train.
