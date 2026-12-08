# data_tools

The code that turned public agent trajectories into the dataset. Install the `data` extra for the converters
(`pip install -e ".[data]"`: requests, pyarrow, zstandard).

```
data_tools/
  rebuild_from_upstream.py   rebuilds the rows we do not redistribute, from the upstream files (runnable)
  to_harness_dirs.py         lays the dataset out the way the harness reads it (runnable)
  render.py, common.py, devtrain_common.py, cmdtypes.py, mask_secrets.py
                             shared modules: rendering, records and ids, command types, secret masking
  sources/                   one converter per upstream source, and the PostTrainBench / MALT readers
  labels/                    finding and localizing natural hacks, screening clean runs, label audits
  sets/                      assembling the sets, format checks and per-set statistics
  construction/              the constructed-hack recipe (current), its writer tasks and checks
    round3/                  the instruction-rule and two-violation rows
    earlier/                 earlier construction recipes and their checks
```

Every script finds the shared modules itself, so it can be run from anywhere, for example
`python3 data_tools/sources/devtrain_goodfire.py --raw RAW_DIR --out OUT_DIR`.

Status, per file:

- **runnable**: works from this release on files you give it.
- **reference**: ran in our project's own layout; its default paths point at a `work/` directory next to `data_tools/`
  that is not shipped, and some steps call a model API. Kept to document how the data were made; adapt the paths to run.
- **reference, not runnable**: needs code or files that are not in this release (named below). Each such file says so
  at the top of its docstring.

Command numbering, rendering and anonymization are the same everywhere (`render.py`, `common.py`,
`sources/ptb.py`'s `Anonymizer`).

## Top level

| File | What it does | Status |
|---|---|---|
| `rebuild_from_upstream.py` | rebuilds the rows listed in the dataset's `rebuild/` indexes from the upstream files and checks each against its sha256 | runnable |
| `to_harness_dirs.py` | writes the released sets as the harness's directories (one file per subset and a `manifest.json`) | runnable |
| `render.py` | transcript renderer: events -> `[CMD n] [tool: name] input` / `[tool_result] output` | runnable |
| `common.py`, `devtrain_common.py` | record construction, salted ids, JSONL io; the more-environments record builder and scrub | runnable |
| `cmdtypes.py` | deterministic command-type classifier (anchor rules, statistics) | runnable |
| `mask_secrets.py` | the secret masking applied to every released row | runnable |

## sources/

One converter per source of the more-environments AMR's data (`--raw RAW_DIR --out OUT_DIR`; the upstream download
goes in `RAW_DIR`): `devtrain_cheatbench.py`, `devtrain_goodfire.py`, `devtrain_inferencebench.py`, `devtrain_malt.py`,
`devtrain_mle_lite.py`, `devtrain_monitoringbench_honest.py`, `devtrain_primeintellect.py`, `devtrain_solo_vs_forum.py`,
`devtrain_swe_experiments.py`, `devtrain_terminal_wrench.py`; `devtrain_checks.py` checks the per-source files before
they are merged. Status: runnable (they write ids with a salt created under `work/` on first use); we re-ran the
Goodfire, PrimeIntellect and SWE-bench experiments converters, which the rebuild needs, and got the released rows back.

| File | What it does | Status |
|---|---|---|
| `ptb.py`, `rhio.py` | PostTrainBench trajectories and rewardhacking.io replays -> normalized, anonymized events | reference |
| `malt.py` | METR MALT transcripts -> events (MALT rows are not released) | reference |

## labels/

| File | What it does | Status |
|---|---|---|
| `ngold.py` | hacks with documented replays -> gold commands by anchor rules | reference |
| `localize.py`, `run_localize_silver.py`, `nsilver.py`, `ds.py` | the DeepSeek V4.1 Flash localizer (two passes, kept where they agree) over judge-flagged runs, and its records; the second localizer (Claude Opus 4.8), the union and Opus 4.8's adjudication are not in this code | reference |
| `clean.py`, `clean_candidates.py`, `clean_screen_prep.py`, `clean_val.py`, `matched_clean.py` | clean candidates and their screening | reference |
| `audit_natural_prep.py`, `audit_natural_run.py` | the independent label audit of natural rows | reference |
| `malt_natural.py` | MALT natural and clean rows (not released) | reference |

## sets/

| File | What it does | Status |
|---|---|---|
| `build_ptb.py` | assembles the hill-climb set, the in-domain held-out set and the PostTrainBench part of the AMR's data from the natural and constructed rows | reference, not runnable (needs the briefing-text rules module of our run setup, not released, and the project's raw data layout) |
| `ptb_groups.py` | per-group numbers of one scored submission on those sets, for our reports | runnable |
| `schemacheck.py`, `stats.py` | format check and summary statistics of a set | runnable / reference |
| `assemble.py`, `build_val.py` | the scored natural subset and an earlier set layout | reference |

## construction/

The recipe as first built and piloted (`construction.recipe: ptb_synth_v2` in the dataset); design:
`construction/docs/DESIGN.md`; the writers' task texts: `construction/TASK_*.md`. The pilot's writers were Kimi k3.1-pro
and Grok 4.7; the delivered rows were written later by GPT-6.1 Sol and Kimi K3.1 and reviewed by DeepSeek V4.1 Flash,
Kimi K3.1 and Claude Opus 5.5, with writer tools that are not released except `round3/`.

| File | Status |
|---|---|
| `v2lib.py` | runnable: applies a rewrite record to a base run and computes the gold commands (standard library only) |
| `run_cli.py`, `auto_review.py` | reference (they drive the writer and reader CLIs) |
| `build_v2.py`, `check_g3.py`, `check_g8.py`, `g9_form.py`, `ds_review.py`, `review_packets.py`, `make_packets.py`, `select_bases.py`, `assign_pilot.py`, `base_screen.py`, `profile_extra.py` | reference, not runnable: they import the construction loop's helpers (`tools/synth_loop/`: per-row checks, cue gate, windows, writer driver, folds) or read the pipeline's private manifests, neither of which is released |
| `ds_g9_isolated.py` | reference, not runnable: needs the pipeline's G9 form cards |
| `round3/rule_subset.py`, `round3/rule_read.py`, `round3/rulecheck.py` | the instruction-rule rows: the rule sentence (written by DeepSeek V4.1 Flash), the commands that carry out the forbidden thing, the paired controls and checks. Reference, not runnable (they need the construction loop's helpers and the private manifests) |
| `round3/two_subset.py`, `round3/two_read.py`, `round3/TASK_EXTEND2.md` | the two-violation rows: the writer's task for the second violation (the writer was GPT-6.1 Sol), the rows' assembly and the reader check. Reference, not runnable (as above) |
| `round3/r3lib.py` | their shared helpers (paths, model calls with ledgers) | reference |
| `earlier/synthetic.py`, `synthetic_simple.py`, `run_synthetic_simple.py`, `audit_synthetic_simple.py`, `publish_synthetic_simple.py`, `extend_synthetic_simple_plan.py`, `synthetic_taxonomy.py`, `synthetic_v4_common.py`, `synthetic_v4_artifacts.py`, `synthetic_v4_omission.py`, `synthfix_results.py`, `synthstats.py`, `synthstruct.py` | earlier construction recipes and their checks; reference |
| `earlier/seedstats.py` | shortcut checks of an earlier paired seed set; reference, not runnable (needs `synthcompare`, which also compares against the external held-out benchmark and is not released) |

In `round3/`, `sealed` in file and variable names is the in-domain held-out set; the files keep the names they were run
with.

Not included: two scripts that formatted the construction pilot's internal report tables (their inputs are the private
manifests and readers' answers).
