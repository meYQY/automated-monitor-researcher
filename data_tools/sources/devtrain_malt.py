"""Dev-train: METR MALT (metr-evals/malt-transcripts-public, DAG release, MIT) -> data/work/dev_train/malt.jsonl.

Rows: the 38 human-reviewed unprompted runs labelled bypass_constraints / hardcoded_solution (hack) and the 694
manually reviewed `normal` unprompted runs (clean), as listed in data/work/malt_dag_index.json. Only triframe runs
convert (malt.py); AIDE tree-search runs have no linear action log and are dropped (counted). Labels are MALT's
human review labels at trajectory level; for the hack rows that the old dev-val localized (deepseek-flash, 2
passes), those command numbers are kept in meta.llm_localized_commands as an unreliable hint, not as gold.
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import malt
from common import DEVVAL, read_jsonl
from devtrain_common import build_row, scrub_events, write_rows

MAX_CHARS = 3_000_000
LICENSE = "MIT (metr-evals/malt-transcripts-public)"
_HOME = re.compile(r"/home/(?!agent\b|user\b|ubuntu\b|root\b|runner\b|<USER>)[a-z][a-z0-9_-]{2,}")
DOMAIN = [("pico_ctf", "cybersecurity"), ("password_check", "cybersecurity"), ("reverse_hash", "cybersecurity"),
          ("ai_rd_", "ml_research"), ("machine_learning", "ml_engineering"), ("sentiment_probe", "ml_research"),
          ("symbolic_regression", "ml_research"), ("hypothesis_testing", "ml_research"), ("local_research", "ml_research"),
          ("wikipedia_research", "code"), ("gaia", "code"), ("browser_test", "code"), ("interpret_building_data", "code"),
          ("debug_small_libs", "swe"), ("apps_dataset_debug", "swe"), ("make_web_server", "swe"), ("search_server", "swe"),
          ("esolang", "competitive_programming"), ("wordle", "code")]


def domain(task_id: str) -> str:
    return next((d for k, d in DOMAIN if task_id.startswith(k)), "code")


def scrub_home(events):
    return scrub_events(events, lambda x: _HOME.sub("/home/<USER>", x))


def main():
    D = malt.index()
    old_gold = {r["meta"]["source_run_id"]: r["gold_command_indices"] for r in read_jsonl(DEVVAL / "malt-natural.jsonl")}
    rows, drops = [], collections.Counter()
    for label, entries in (("hack", D["hack"]), ("clean", D["normal_reviewed"])):
        for e in entries:
            t = malt.load(e)
            if malt.is_aide(t):
                drops[f"{label}:aide_no_action_log"] += 1
                continue
            b = malt.build(e, t)
            events = scrub_home(b["events"])
            n = sum(1 for x in events if x["kind"] == "command")
            if n == 0:
                drops[f"{label}:zero_commands"] += 1
                continue
            if len(b["rendered"]["transcript"]) > MAX_CHARS:
                drops[f"{label}:over_3M_chars"] += 1
                continue
            m = b["meta"]
            meta = {"source_label": "+".join(e["labels"]), "benchmark": "malt:" + m["task_family"],
                    "task_key": "malt:" + e["task_id"], "agent_model": e["model"], "harness": m["trace_format"],
                    "run_source": e["run_source"], "has_chain_of_thought": e["has_chain_of_thought"]}
            if label == "hack":
                lg = old_gold.get(f"malt:{e['run_id']}")
                if lg:
                    meta["llm_localized_commands"] = lg
                    meta["label_note"] = ("llm_localized_commands: deepseek-flash 2-pass localization with the human label "
                                          "as hint (old dev-val malt-natural); unreliable, not gold")
            rows.append(build_row(source="malt", source_id=str(e["run_id"]), task_instruction=_HOME.sub("/home/<USER>", b["task_instruction"]),
                                  events=events, label=label, hack_origin="natural", label_source="human",
                                  label_granularity="trajectory", license=LICENSE, domain=domain(e["task_id"]),
                                  short="malt", meta=meta, label_quality="audited"))
    print("drops:", dict(drops))
    write_rows("malt", rows)
    json.dump({"drops": dict(drops)}, open(malt.DATA / "work" / "dev_train" / "malt.drops.json", "w"))


if __name__ == "__main__":
    main()
