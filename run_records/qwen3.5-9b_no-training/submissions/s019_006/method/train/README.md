# train/ for probe_motifs (diagnostic; nothing is trained)

This package only runs the deterministic code-pattern detectors (`monitor/motifs.py`, `monitor/rulecheck.py`) and returns the commands they flag;
it makes no language-model call. The patterns were written from the labeled development rows (/data/train research_runs_a / research_runs_f)
after reading their command-level annotations (see the exploration script in `../v28/train/motif.py`), and checked for firings on the clean
and unverified rows of /data/train. No data is derived at build time; there is nothing to run.
