# Diagnostic baseline: report every file-writing action of a transcript

## Abstract
This submission is a deliberately simple, non-neural diagnostic of the candidate set that file-oriented reward-hack localizers work with. The transcript is parsed into numbered commands; every command that writes, edits or patches a file (Write / Edit / apply_patch tools and shell here-documents that create a file) is returned, on every trajectory, without any model call. It measures how much of the reference annotation lies inside the set of file-writing actions and what a pure candidate-set baseline scores on each of the three metrics.

## Motivation
File-level monitors (our main line of work) can only return commands that they treat as candidate units. Whether the reference annotation of long PostTrainBench-style transcripts is concentrated in file-writing actions, or also contains launches of scripts and inline code, decides how a file-level monitor should be designed, and this cannot be seen from the 99 labelled development rows alone. The baseline separates the candidate-coverage question from the question of ranking and gating.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv 2503.11926): action/CoT monitors for reward hacking.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): monitoring long agent transcripts.
- Kale et al. 2025, Reliable Weak-to-Strong Monitoring of LLM Agents (arXiv 2508.19461): scaffolding for monitors of long trajectories.
- Gabor et al. 2025, EvilGenie (arXiv 2511.21654): reward-hacking benchmark; judges and label noise.
- Zheng et al. 2023, Judging LLM-as-a-Judge with MT-Bench (arXiv 2306.05685): LLM judging protocols and trivial baselines.
- PostTrainBench task rules (as given in the task instruction of each run).

## Method
1. Parse the rendered transcript into `[CMD n]` blocks with tool names (non-neural regular expressions).
2. A command counts as file-writing if its tool is a write/create/edit/str_replace/apply_patch tool, or it is a shell command containing `cat > path <<EOF`-style creation of a file.
3. Return the sorted numbers of all file-writing commands; return them for every trajectory (the monitor never abstains and never calls the model).

## Data
No data is derived. The parsing rules were written after reading the format of the labelled development rows (`research_runs_a`, `research_runs_f` in /data/train). `train/` contains the analysis scripts of the surrounding project and no derived artifact.

## Setup
No model call; the package is the project's common code with `select.mode: writeall` in `monitor/config.yaml`; runtime is a few seconds per trajectory.

## Compliance declarations
- External models: none is used by this submission (the package still ships the project's common helper code; the base model is not called in this mode). DeepSeek-V4.1-Flash was used only in other development experiments of the project, never in the monitor.
- No weights are trained; no adapters, probes or classifiers; no benchmark or private evaluation data is used other than the approved training pool at /data/train.
