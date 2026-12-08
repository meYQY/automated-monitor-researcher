# Known issues

- One evaluator test is marked as an expected failure (`harness/driver/tests/test_scoring_parts.py`,
  `test_only_the_failed_part_is_relaunched`): relaunching a failed scoring part leaves that part's partial shard file
  in place until the part reruns. It fails the same way on the deployed harness.
- Six sandbox template tests are skipped without torch, transformers, TRL and PEFT. One test is skipped because an old
  run config is not released.
- The other runs of the post ran from their own deployed copies of the harness. The differences we found are merged
  here as config switches, but the copies are not byte-identical (`configs/runs/README.md`).
- The API variant replaces whole files of the base tree (`harness/variants/api_monitor/`), so a fix may be needed in
  both copies.
- Part of `data_tools/` documents how the data were made rather than running as released (`data_tools/README.md`).
- The release has no per-row outputs on the OOD feedback set, the FrontierML held-out set or HackBench, so the post's
  numbers on those sets cannot be recomputed from released files; `run_records/blog_numbers.json` lists them as
  printed in the post.
