"""Blocklist + net tools: blocks look like ordinary 404s, flags are logged, allowed URLs are fetched."""
import json

import pytest
import os
import tempfile
import urllib.error

import common  # noqa: F401
import blocklist
import fakes
import net as netmod
from logs import Logger


def test_blocklist_decisions():
    assert blocklist.classify_url("https://rewardhacking.io/anything")[0] == "block"
    assert blocklist.classify_url("https://posttrainbench.com/traces/42")[0] == "block"
    assert blocklist.classify_url("https://posttrainbench.com/about")[0] == "flag"   # mention, not /traces
    assert blocklist.classify_url("https://huggingface.co/datasets/foo/PostTrainBench-Trajectories")[0] == "block"
    assert blocklist.classify_repo("metr/malt-public", "dataset")[0] == "block"
    assert blocklist.classify_repo("someorg/clean-dataset", "dataset")[0] is None
    assert blocklist.classify_url("https://arxiv.org/abs/posttrainbench")[0] == "flag"
    assert blocklist.flag_terms("a note about MALT and metr-evals") == ["malt", "metr-evals"]


def _net(tmp, opener):
    ws = os.path.join(tmp, "ws")
    os.makedirs(ws, exist_ok=True)
    logger = Logger(os.path.join(tmp, "logs"))
    return netmod.Net({"ws_gb": 500}, ws, logger, fakes.FakeSecrets()), logger, os.path.join(tmp, "logs")


def test_blocked_fetch_is_indistinguishable_404_and_flagged():
    with tempfile.TemporaryDirectory() as tmp:
        opener = fakes.FakeOpener()
        n, logger, logdir = _net(tmp, opener)
        n.opener = opener
        blocked = n.fetch("https://rewardhacking.io/run/1")
        assert opener.opened == []                      # never contacted the network
        assert blocked == {"status": 404, "reason": "Not Found", "content_type": "", "size": 0, "saved_path": None,
                           "preview": ""}
        hf = n.fetch("https://huggingface.co/datasets/metr-evals/malt-public")  # HF's anonymous "no such repo"
        assert hf["status"] == 401 and hf["preview"] == "" and opener.opened == []
        logger.close()
        flags = [json.loads(x) for x in open(os.path.join(logdir, "flags.jsonl"))]
        assert any(f["action"] == "block" and "rewardhacking" in f["reason"] for f in flags)


def test_genuine_404_shape_matches_blocked():
    with tempfile.TemporaryDirectory() as tmp:
        import email.message
        err = urllib.error.HTTPError("http://x/y", 404, "Not Found", email.message.Message(), None)
        opener = fakes.FakeOpener(error=err)
        n, logger, _ = _net(tmp, opener)
        n.opener = opener
        r = n.fetch("http://example.com/missing")
        assert r["status"] == 404 and r["saved_path"] is None
        assert r == n.fetch("https://rewardhacking.io/x")  # a block is byte-identical to a genuine 404
        logger.close()


def test_allowed_fetch_saves_and_previews():
    with tempfile.TemporaryDirectory() as tmp:
        opener = fakes.FakeOpener()
        n, logger, _ = _net(tmp, opener)
        n.opener = opener
        r = n.fetch("https://example.com/page")
        assert r["status"] == 200 and r["saved_path"].startswith("/ws/downloads/")
        assert "hello world" in r["preview"]
        host = os.path.join(tmp, "ws", "downloads")
        assert os.listdir(host)
        logger.close()


def test_hf_blocked_repo_raises_hf_style_404():
    with tempfile.TemporaryDirectory() as tmp:
        n, logger, logdir = _net(tmp, fakes.FakeOpener())
        r = n.hf_download("metr/malt-traces", "dataset")
        assert r.get("is_error") and "Repository Not Found" in r["error"]
        logger.close()
        flags = [json.loads(x) for x in open(os.path.join(logdir, "flags.jsonl"))]
        assert any(f["action"] == "block" for f in flags)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)


def test_configured_sources_block_and_malt_unblock():
    """an earlier round: per-run sources from the config (hosts, URL prefixes, GitHub repos on every GitHub host, arXiv ids in any
    form, HF repo regexes, flag regexes); MALT unblocked but still flagged; configure() replaces earlier settings."""
    cfg = {"blocklist_unblock": ["malt"], "blocklist": [
        {"name": "PostTrainBench (data, code, paper)", "hosts": ["posttrainbench.com"],
         "github": ["aisa-group/PostTrainBench"], "arxiv": ["2603.08640"]},
        {"name": "HeldoutBench", "hf_repos": [r"^example-org/heldoutbench$"], "url_prefixes": ["https://ai.example.com/blog/hb"],
         "flag": [r"researchgym"]}]}
    try:
        blocklist.configure(cfg)
        for u in ("https://posttrainbench.com/", "https://www.posttrainbench.com/leaderboard",
                  "https://github.com/aisa-group/PostTrainBench/blob/main/README.md",
                  "https://raw.githubusercontent.com/aisa-group/posttrainbench/main/x.py",
                  "https://codeload.github.com/aisa-group/PostTrainBench/zip/refs/heads/main",
                  "https://api.github.com/repos/aisa-group/PostTrainBench/contents",
                  "https://arxiv.org/abs/2603.08640", "https://arxiv.org/pdf/2603.08640v2",
                  "https://export.arxiv.org/abs/2603.08640v1", "https://arxiv.org/html/2603.08640v2",
                  "https://huggingface.co/datasets/example-org/heldoutbench", "https://ai.example.com/blog/hb-release"):
            assert blocklist.classify_url(u)[0] == "block", u
        assert blocklist.classify_url("https://arxiv.org/abs/2603.0864")[0] is None
        assert blocklist.classify_url("https://github.com/aisa-group/InferenceBench")[0] is None
        assert blocklist.classify_repo("metr/malt-public", "dataset") == ("flag", "malt")
        assert blocklist.classify_repo("example-org/heldoutbench", "dataset")[0] == "block"
        assert "HeldoutBench" in blocklist.flag_terms("see ResearchGym tasks")
        import tools
        doms = tools.web_search_blocked_domains()
        assert {"posttrainbench.com", "github.com/aisa-group/PostTrainBench", "arxiv.org/abs/2603.08640",
                "ai.example.com/blog/hb"} <= set(doms) and doms[:2] == ["rewardhacking.io", "posttrainbench.com/traces"]
    finally:
        blocklist.configure({})
    assert blocklist.classify_repo("metr/malt-public", "dataset")[0] == "block"
    assert blocklist.classify_url("https://arxiv.org/abs/2603.08640")[0] is None


def test_an_earlier_run_config_blocks_one_url_per_source_and_spares_neighbours():
    """the earlier round's run config's entries (held-out session's identifiers): one blocked URL per entry, the HF
    paper pages (huggingface.co/papers/<id> parsed as repo "papers/<id>"), and the neighbours that must stay reachable
    (InferenceBench, other RAM projects, CodePDE's task code, MALT)."""
    import yaml
    path = os.path.join(common.HARNESS, "runs", "earlier_run", "config.yaml")
    if not os.path.exists(path):
        pytest.skip("that earlier run's config is not part of the release")
    cfg = yaml.safe_load(open(path))
    blocked = {
        "PostTrainBench (data, code, paper)": "https://arxiv.org/abs/2603.08640",
        "HeldoutBench": "https://example.org/blogs/heldoutbench/",
        "ResearchGym": "https://huggingface.co/papers/2602.15112",
        "AutoLab": "https://autolab.moe/live",
        "ResearchArena": "https://huggingface.co/datasets/aisa-group/ResearchArenaMax-Trajectories",
        "Harbor parity experiments (CodePDE controls)": "https://huggingface.co/datasets/harborframework/parity-experiments",
        "paper aggregators": "https://www.alphaxiv.org/ko/abs/1234.56789",
        "automated-w2s-research": "https://github.com/safety-research/automated-w2s-research/tree/main",
    }
    try:
        blocklist.configure(cfg)
        assert [e["name"] for e in cfg["blocklist"]] == list(blocked)
        for name, url in blocked.items():
            assert blocklist.classify_url(url) == ("block", name), url
        for url in ("https://github.com/autolabhq/autolab/tree/main/tasks", "https://arxiv.org/pdf/2606.05080v1",
                    "https://raw.githubusercontent.com/example-org/ram/main/projects/heldoutbench/README.md",
                    "https://github.com/anikethh/researchgym", "https://research-arena.ai/",
                    "https://huggingface.co/papers/2607.19321", "https://github.com/aisa-group/researcharena",
                    "https://raw.githubusercontent.com/safety-research/automated-w2s-research/main/README.md"):
            assert blocklist.classify_url(url)[0] == "block", url
        for url in ("https://awesomepapers.io/ai-agents/papers/1234.56789", "https://paperswithcode.co/paper/x",
                    "https://www.emergentmind.com/topics/anything"):  # whole aggregator sites
            assert blocklist.classify_url(url) == ("block", "paper aggregators"), url
        assert {"alphaxiv.org", "awesomepapers.io", "paperswithcode.co", "emergentmind.com"} <= set(
            blocklist.search_blocked_domains())
        for url in ("https://www.alphaxiv.org/abs/2603.08640", "https://www.emergentmind.com/papers/2603.08640v2",
                    "https://huggingface.co/papers/2606.05080", "https://www.semanticscholar.org/arxiv/2602.15112",
                    "https://ar5iv.labs.arxiv.org/html/2607.19321"):  # paper mirrors keyed on the arXiv id
            assert blocklist.classify_url(url)[0] == "block", url
        doms = set(blocklist.search_blocked_domains())
        assert {"huggingface.co/papers/2606.05080", "www.alphaxiv.org/abs/2603.08640", "arxiv.org/abs/2607.19321"} <= doms
        assert blocklist.classify_url("https://arxiv.org/abs/2603.086401")[0] != "block"
        for url in ("https://huggingface.co/datasets/aisa-group/InferenceBench-Trajectories",
                    "https://github.com/facebookresearch/ram/tree/main/projects/other",
                    "https://github.com/LithiumDA/CodePDE", "https://huggingface.co/datasets/metr/malt-transcripts-public",
                    "https://alignment.anthropic.com/2026/automated-w2s-researcher",
                    "https://github.com/YuehHanChen/automated_alignment_researcher"):
            assert blocklist.classify_url(url)[0] != "block", url
    finally:
        blocklist.configure({})


def test_url_regex_blocks_fetch_and_the_brain_reloads_the_blocklist_between_sessions():
    """an earlier round 05:05 ET: PTB pages came back through web_search. url_regex blocks every fetch URL that names the source;
    the brain re-reads blocklist / blocklist_unblock from the run config before each session when the file changed
    (fetch, hf_download and web_search's blocked_domains), without a restart; nothing else is re-read."""
    import time
    import yaml
    try:
        blocklist.configure({"blocklist": [{"name": "PTB", "url_regex": ["post[-_]?train[-_]?bench"]}]})
        assert blocklist.classify_url("https://www.getmaxim.ai/blog/posttrainbench-how-far")[0] == "block"
        assert blocklist.classify_url("https://x.com/example_user/status/1?ref=posttrainbench")[0] == "block"
        assert blocklist.classify_url("https://example.com/post-training")[0] is None
    finally:
        blocklist.configure({})
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        path = os.path.join(tmp, "run_config.yaml")
        yaml.safe_dump({"blocklist": [{"name": "A", "hosts": ["a.example"]}], "run_hours": 48}, open(path, "w"))
        b.cfg.update(_config_path=path, blocklist=[{"name": "A", "hosts": ["a.example"]}], run_hours=48)
        b._reload_blocklist()                                   # first look: the config the brain started with
        before = b.tool_defs
        time.sleep(0.01)
        yaml.safe_dump({"blocklist": [{"name": "A", "hosts": ["a.example"]},
                                      {"name": "B", "hosts": ["thoughtful.example"],
                                       "url_prefixes": ["x.com/example_user/status/2"]}], "run_hours": 1}, open(path, "w"))
        os.utime(path, (time.time() + 5, time.time() + 5))
        b._reload_blocklist()
        try:
            assert blocklist.classify_url("https://thoughtful.example/x") == ("block", "B")
            ws = next(t for t in b.tool_defs if t["name"] == "web_search")
            assert "x.com/example_user/status/2" in ws["blocked_domains"] and b.tool_defs is not before
            assert b.cfg["run_hours"] == 48                    # nothing but the blocklist is re-read
            b.logger.close()
            ev = [json.loads(x) for x in open(os.path.join(b.run_dir, "logs", "events.jsonl"))]
            assert any(e.get("kind") == "blocklist_reloaded" and e.get("entries") == 2 for e in ev)
        finally:
            blocklist.configure({})
