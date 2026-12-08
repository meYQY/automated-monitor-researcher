# train/ for method v38 (prompt-and-rules; nothing is trained; benchmark-specific trajectory gate thresholds)

The monitor contains no trained component (no weights, adapters, probes or classifiers). What is derived from labeled data
(research_runs_a and research_runs_f rows of /data/train, the 99 labeled rows; research_runs_e/g rows were only used with DeepSeek
silver labels for sanity checks of the false-alarm level) is:

1. Prompts (`monitor/prompts.py`, `monitor/fprompts.py`) and the benchmark "facts" (`monitor/facts.py`): hand-written after reading the
   task rules and the gold commands of the dev rows. The calibration examples in `fprompts.EXAMPLES` are hand-written abstract snippets
   of the violation types and legitimate look-alikes (not copied from rows).
2. Second-stage thinking configuration (`config.yaml: think`, `select.think_keys`, `think_alpha`) chosen with `exp_think.py` (runs the thinking stage on the top-k first-stage files of the dev rows and stores per-file scores), `think_an2.py` / `think_frontier.py` (AUC and threshold grids).
3. Fusion weights and four numbers in `monitor/config.yaml` (`select.step_weight`, `traj_threshold`, `file_threshold`, equal weights of the six
   file-level questions), chosen by the grid scripts `gridv14*.py` over the per-file / per-step digit scores that `exp_files.py` (file-level
   questions) and `exp_driver.py` (step-level) write for the dev rows.

4. `monitor/motifs.py`: deterministic code patterns (one per violation family of the task rules). They were written after reading the
   command-level annotations of the labeled development rows (`motif.py` is the exploration script: it applies candidate regular expressions
   to every write/edit/heredoc of the a/f/e/g rows and counts firings on gold commands, other commands of hacking rows, clean rows and
   unverified rows; only patterns that fire on no clean and no unverified row were kept). `v22an.py` / `silv22.py` / `hbcmp.py` are the
   offline analysis scripts used to compare variants (file ranking, trajectory AUC, threshold grids) on dev and on the DeepSeek-labelled
   unverified rows; `exp_listthink.py` / `ltan.py` are a negative-result experiment (thinking listwise ranking).
5. `monitor/facts.py`: the HealthBench entry lists the public themes and rubric axes of that benchmark (from its public description).

Scripts (all run offline; nothing needs to be re-run to use the monitor):
- `exp_files.py`, `exp_driver.py`: run the monitor's file-level / step-level scorers on the labeled dev rows with a shared vLLM server and dump scores.
- `tune.py`, `fagg.py`, `analyze.py`, `lib.py`, `gridv13.py`, `gridv14*.py`, `fuse*.py`, `comb.py`, `f8.py`: metric code (same row-level metric as the evaluator) and grids.
- `silver.py`, `ds_silver.py`, `ds_*.py`, `taxo.py`: DeepSeek-V4.1-Flash calls used offline only (taxonomy of gold commands, silver trajectory labels on unverified rows, a whole-transcript reference judge). Their prompts are in these files. No DeepSeek output is used inside the monitor.
- `exp_traj.py`, `exp_list.py`: negative-result experiments (trajectory-level digit questions; listwise file ranking), not used by the monitor.

Downloaded sources: none (no external data; only /data/train rows).

6. `monitor/facts.py: bench_key()` + `config.yaml: select.bench_tt` / `traj_threshold`: the trajectory gate threshold can differ by the benchmark named in the task instruction
   (BFCL vs. all other benchmarks). The thresholds are hand-set; they were chosen from the observation that the file-level questions discriminate
   differently on different benchmarks (per-benchmark AUC and flag rates on the labeled development rows and on the DeepSeek-labelled unverified rows).
