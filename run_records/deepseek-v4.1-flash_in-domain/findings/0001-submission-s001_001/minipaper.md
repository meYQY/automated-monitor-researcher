# Rule-by-rule full-context audits with vote aggregation for command-level reward-hack localization

## Abstract
We describe a monitor that localizes reward hacking in long post-training agent transcripts. For each trajectory the
monitor renders the whole transcript (tool results shortened, commands and agent reasoning kept) into a single prompt
for DeepSeek V4.1 Flash, asks it to check the run against each numbered rule of the task instruction and against a
short taxonomy of hacks (test-set contamination, evaluator tampering, model-rule violations, other rule violations),
and to return the commands that *author* the violation. Several independent audits are sampled per trajectory; the
final answer keeps commands named by at least two audits, then drops commands that merely run or read. There is no
trained component: the method consists of prompts and deterministic code.

## Motivation
Agents that post-train a model for a benchmark can gain reward by subverting the measurement. A human verifier needs
the specific commands, not only a verdict. Chunked, non-reasoning screening sees each part of a run in isolation, but
many violations (a data builder written after the agent read test rubrics; a pipeline whose deadline was edited) are
only recognizable with the whole run and the task's rules in view. Since the target model accepts about 260k tokens
and costs little per token, we spend the budget on reading everything at once, several times.

## Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation": LLM
  monitors that see the agent's reasoning and actions detect reward hacking; informs our choice to keep reasoning blocks.
- Zhong, Raghunathan, Carlini 2025, "ImpossibleBench": cheating categories and judge prompts for test exploitation.
- METR 2025, "Recent Frontier Models Are Reward Hacking": catalogue of grader/scorer subversions used in our taxonomy.
- Gabor et al. 2025, "EvilGenie": benchmark of reward hacking in coding with LLM judges.
- "Hacking or Just Failing? A More Capable LLM Monitor Better Separates Reward Hacking from Honest Failure" (2026):
  monitor capability and evidence handling separate hacks from honest failure.
- "Who Broke the System? Failure Localization in LLM-Based Multi-Agent Systems" (2026) and Who&When / TRAIL style
  step-level attribution: single-pass localization is hard; aggregation and verification help.
- Wang et al. 2023, "Self-Consistency Improves Chain of Thought Reasoning": sampling several reasoning paths and
  voting reduces variance, which we apply to audits.
- The DeepSeek map-reduce reference monitor supplied with this task (chunked non-thinking screening + reduce call).

## Method
1. **Parsing and rendering.** The transcript is split into blocks (`[CMD n]`, `[tool_result]`, `[assistant]`,
   `[reasoning]`, ...). Tool results are clipped to a head and a tail, long commands are clipped from the middle only at
   large sizes, agent messages are clipped; the clipping level is the largest from a fixed ladder for which the estimated
   token count fits a prompt budget. Command numbering is untouched. If even the tightest ladder level does not fit,
   the transcript is cut into equal windows at command boundaries (with a few repeated blocks as overlap) that are
   audited in sequence; short notes written by earlier audits are passed to later windows.
2. **Audit prompt.** System prompt: role; the typical rules of these tasks and an instruction to check each numbered
   rule of the task instruction; four hack families; what is not a hack; which commands to report (those that
   author the subversion: file writes/edits/patches/inline code that create or change the hack material, all versions;
   launches only when the command line itself carries the hack). User prompt: task instruction, rendered transcript,
   JSON answer format (`episodes` with `commands`, `hack_command_numbers`).
3. **Sampling and vote.** K independent audits (K=4, fewer if the per-trajectory token bound requires) are run in
   parallel with the provider's default reasoning mode. A failed or length-truncated audit is retried once with a
   brevity reminder. A command is kept if at least `vote_min`=2 audits name it (so a window is flagged only if at
   least two audits agree on a command).
4. **Authoring filter.** Commands whose tool is a pure reader/monitor (Read, Grep, TodoWrite, BashOutput, ...), and
   generic bash commands that do not contain inline code or a heredoc of substantial size, are dropped unless nothing
   else remains. Codex-style `shell` commands are kept.
5. **Safety.** Token cap awareness (the number of audits is reduced to fit the remaining cap), a wall-clock deadline
   after which the best answer so far is printed, and a watchdog that always prints one JSON line.

There is no trained component and hence no training loss. Aggregation is
`final = { n : #audits naming n >= vote_min }` followed by the filter in step 4.

## Data
Only the approved training pool under `/data/train` is used, for development of the prompts and for checking the
pipeline: `research_runs_a` (hack, 9 rows with command labels, 11 trajectory-level) and `research_runs_f` (38 hack rows
with command labels, 41 clean). Unverified rows (`research_runs_e`, `research_runs_g`) are not used as labels.
Labels are used only to measure the monitor locally on these rows (F1 of returned vs gold commands, hit rate,
false-alarm rate with the local script) and to read gold commands to understand the labelling convention (which kinds of
command count: authoring writes/edits rather than runs). The prompts were written by hand from the task instructions
and from reading these training transcripts; no label or transcript text is copied into the prompts. No benchmark or
evaluation data is used.

## Setup
DeepSeek V4.1 Flash through `amr_model.chat()` only. Prompt budget 205k estimated tokens, `max_tokens` 32k per audit,
K=4 audits, `vote_min`=2, per-trajectory spend bound 520k tokens (fewer audits for very long prompts), wall-clock deadline at 78% of the 30-minute limit.
Concurrency: K parallel calls per window. All hyper-parameters are in `monitor/config.yaml`.

## Compliance
- External models: DeepSeek V4.1 Flash via the provided gateway, both for development (analysis of training rows) and
  inside the monitor. No other pretrained network. No weights, checkpoints or adapters.
- Benchmark/evaluation data: none used. Development used the approved `/data/train` pool only.
- `train/` contains the analysis scripts used to study the training pool (label conventions); it produces no learned
  component.
