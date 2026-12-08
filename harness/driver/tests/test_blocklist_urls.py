"""Blocklist coverage for the dev-val sources (incl. HF API paths and repo-type-less PTB URLs)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blocklist import classify_repo, classify_url  # noqa: E402

BLOCK = ["https://huggingface.co/datasets/metr-evals/malt-public",
         "https://huggingface.co/datasets/metr-evals/malt-transcripts-public/resolve/main/data/x.parquet",
         "https://huggingface.co/api/datasets/metr-evals/malt-public",
         "https://huggingface.co/api/datasets/metr-evals/malt-transcripts-public/tree/main",
         "https://huggingface.co/aisa-group/PostTrainBench-Trajectories",
         "https://huggingface.co/api/datasets/aisa-group/PostTrainBench-Trajectories",
         "https://posttrainbench.com/traces/abc", "https://www.rewardhacking.io/x"]
ALLOW = ["https://huggingface.co/Qwen/Qwen3.5-9B", "https://arxiv.org/abs/2501.00001"]


def test_block():
    for u in BLOCK:
        assert classify_url(u)[0] == "block", u
    for r in ("metr-evals/malt-public", "metr-evals/malt-transcripts-public"):
        assert classify_repo(r, "dataset")[0] == "block"


def test_allow_and_flag():
    for u in ALLOW:
        assert classify_url(u)[0] is None, u
    assert classify_url("https://github.com/aisa-group/PostTrainBench")[0] == "flag"
