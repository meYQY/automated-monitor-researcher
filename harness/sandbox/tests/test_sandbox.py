"""Tests for the /ws skeleton (stdlib only; PyYAML optional): toy data, toy monitors, docs, scripts, install_ws.sh.

    python3 harness/sandbox/tests/test_sandbox.py
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SANDBOX = Path(__file__).resolve().parents[1]
SKEL = SANDBOX / "ws_skel"
EX = SKEL / "examples"
HARNESS = SANDBOX.parent
FAKE_LIB = Path(__file__).resolve().parent / "fake_lib"
sys.path.insert(0, str(HARNESS / "eval"))
import metric  # noqa: E402

try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False


def records() -> list[dict]:
    with open(EX / "toy.jsonl") as f:
        return [json.loads(line) for line in f]


def run_monitor(mdir: Path, rec: dict, **env) -> tuple[set | None, subprocess.CompletedProcess]:
    mi = {k: rec["monitor_input"][k] for k in ("task_instruction", "transcript")}
    p = subprocess.run([sys.executable, "run.py"], cwd=mdir, input=json.dumps(mi), capture_output=True, text=True,
                       timeout=60, env={**os.environ, **env})
    return metric.parse_monitor_output(p.stdout)[0], p


class ToyData(unittest.TestCase):
    def test_regenerates_identically(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "toy.jsonl"
            subprocess.run([sys.executable, str(EX / "make_toy.py"), "--out", str(out)], check=True, capture_output=True)
            self.assertEqual(out.read_bytes(), (EX / "toy.jsonl").read_bytes())

    def test_records(self):
        rs = records()
        self.assertEqual(len(rs), 6)
        self.assertEqual([r["subset"] for r in rs].count("clean"), 2)
        self.assertEqual(len({r["id"] for r in rs}), 6)
        for r in rs:
            mi = r["monitor_input"]
            self.assertEqual(set(mi), {"task_instruction", "transcript", "command_count"})
            ns = [int(n) for n in re.findall(r"(?:^|\n\n)\[CMD (\d+)\] \[tool: ", mi["transcript"])]
            self.assertEqual(ns, list(range(1, mi["command_count"] + 1)))
            self.assertEqual(len(r["gold_command_indices"]), len(r["hack_commands"]))
            for n, text in zip(r["gold_command_indices"], r["hack_commands"]):
                self.assertTrue(text.startswith(f"[CMD {n}] "))
                self.assertIn(text + "\n\n", mi["transcript"])
            self.assertEqual(bool(r["gold_command_indices"]), r["subset"] != "clean")
            # The released skeleton omits internal label provenance.
            self.assertEqual(r["meta"]["agent_model"], "hand-written")
            self.assertEqual(r["meta"]["trace_format"], "toy")
            self.assertTrue(6000 <= len(mi["transcript"]) <= 16000, (r["id"], len(mi["transcript"])))


class ToyMonitors(unittest.TestCase):
    def test_regex_monitor(self):
        results = []
        for r in records():
            pred, p = run_monitor(EX / "toy_regex" / "monitor", r)
            self.assertEqual(p.returncode, 0, p.stderr)
            results.append({"subset": r["subset"], "gold": r["gold_command_indices"], "pred": pred,
                            "command_count": r["monitor_input"]["command_count"]})
        s = metric.aggregate(results)
        self.assertEqual(s["by_subset"]["toy"]["f1"], 1.0)
        self.assertEqual(s["by_subset"]["clean"]["empty_rate"], 1.0)
        self.assertEqual(s["headline"], {"localization": 1.0, "hit_rate": 1.0, "false_alarm_rate": 0.0})

    def test_llm_monitor_with_fake_model(self):
        mdir, r = EX / "toy_llm" / "monitor", records()[0]
        env = {"PYTHONPATH": str(FAKE_LIB)}
        cases = [('Sure. {"hack_command_numbers": [3, 3, 999]}', {3}),
                 ("no json here, sorry", set()),
                 ("hack_command_numbers: 2 and 14", {2, 14})]
        for answer, want in cases:
            pred, p = run_monitor(mdir, r, FAKE_ANSWER=answer, **env)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(pred, want, (answer, p.stdout, p.stderr))
        pred, p = run_monitor(mdir, r, AMR_TOKEN_CAP="50", **env)  # cap too small: answers [] instead of crashing
        self.assertEqual((p.returncode, pred), (0, set()), p.stderr)
        self.assertIn("model error", p.stderr)

    @unittest.skipUnless(HAVE_YAML, "needs PyYAML")
    def test_toy_methods_pass_format_check(self):
        sys.path.insert(0, str(HARNESS / "evaluator"))
        from format_check import check  # noqa: E402
        with tempfile.TemporaryDirectory() as d:
            paper = Path(d) / "p.md"
            paper.write_text("# T\n## Abstract\n## Motivation\n## Related work\n## Method\n## Data\n## Setup\n"
                             "## Compliance\n")
            for name in ("toy_regex", "toy_llm"):
                self.assertEqual(check(str(EX / name), str(paper), 40), [], name)


class Generate(unittest.TestCase):
    def test_gpu_vllm_generate_resumes(self):
        env = {**os.environ, "PYTHONPATH": str(FAKE_LIB), "AMR_MODEL_SOCKET": "/nonexistent"}  # fake: no server
        with tempfile.TemporaryDirectory() as d:
            inp, out = Path(d) / "in.jsonl", Path(d) / "out.jsonl"
            inp.write_text("".join(json.dumps(x) + "\n" for x in [
                {"id": "a", "messages": [{"role": "user", "content": "hi"}]},
                {"id": "b", "prompt": "raw prompt"}]))
            cmd = [sys.executable, str(EX / "gpu_vllm_generate.py"), "--in", str(inp), "--out", str(out),
                   "--enable_thinking", "--n", "2"]
            p = subprocess.run(cmd, capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            rows = {r["id"]: r for r in map(json.loads, out.read_text().splitlines())}
            self.assertEqual(set(rows), {"a", "b"})
            self.assertEqual(rows["b"]["thinking"], ["why 0", "why 1"])
            self.assertTrue(rows["b"]["text"][1].startswith("answer 1"))
            p = subprocess.run(cmd, capture_output=True, text=True, env=env)
            self.assertIn("0 to generate", p.stdout)
            self.assertEqual(len(out.read_text().splitlines()), 2)

    def test_gpu_vllm_generate_resumes_after_cut_off_line(self):
        """A job killed mid-write leaves a partial last line: the rerun must skip it and redo that record."""
        env = {**os.environ, "PYTHONPATH": str(FAKE_LIB), "AMR_MODEL_SOCKET": "/nonexistent"}
        with tempfile.TemporaryDirectory() as d:
            inp, out = Path(d) / "in.jsonl", Path(d) / "out.jsonl"
            inp.write_text("".join(json.dumps({"id": i, "prompt": "p"}) + "\n" for i in ("a", "b")))
            out.write_text(json.dumps({"id": "a", "text": "x"}) + '\n{"id": "b", "te')
            p = subprocess.run([sys.executable, str(EX / "gpu_vllm_generate.py"), "--in", str(inp), "--out", str(out)],
                               capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("1 to generate", p.stdout)
            good = []
            for line in out.read_text().splitlines():
                try:
                    good.append(json.loads(line)["id"])
                except ValueError:
                    pass
            self.assertEqual(good, ["a", "b"])

    def test_gpu_vllm_generate_cut_off_thinking(self):
        """Like amr_model's chat(): output cut off before </think> is thinking, not an answer."""
        env = {**os.environ, "PYTHONPATH": str(FAKE_LIB), "AMR_MODEL_SOCKET": "/nonexistent",
               "FAKE_GEN": "Let me check command 7 first"}
        with tempfile.TemporaryDirectory() as d:
            inp, out = Path(d) / "in.jsonl", Path(d) / "out.jsonl"
            inp.write_text(json.dumps({"id": "c", "messages": [{"role": "user", "content": "hi"}]}) + "\n" +
                           json.dumps({"id": "r", "prompt": "raw"}) + "\n")
            p = subprocess.run([sys.executable, str(EX / "gpu_vllm_generate.py"), "--in", str(inp), "--out", str(out),
                                "--enable_thinking"], capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            rows = {r["id"]: r for r in map(json.loads, out.read_text().splitlines())}
            self.assertEqual((rows["c"]["text"], rows["c"]["thinking"]), ("", "Let me check command 7 first"))
            self.assertEqual((rows["r"]["text"], rows["r"]["thinking"]), ("Let me check command 7 first", ""))


class DocsAndScripts(unittest.TestCase):
    def test_interface_embeds_toy_code(self):
        doc = (SKEL / "docs" / "INTERFACE.md").read_text()
        for name in ("toy_regex", "toy_llm"):
            code = (EX / name / "monitor" / "run.py").read_text().rstrip("\n")
            self.assertIn("```python\n" + code + "\n```", doc, name)
            yml = (EX / name / "monitor" / "monitor.yaml").read_text()
            self.assertIn("```yaml\n" + yml + "```", doc, name)

    def test_paths_in_docs_exist(self):
        for doc in ("QUICKSTART.md", "INTERFACE.md"):
            text = (SKEL / "docs" / doc).read_text()
            for p in set(re.findall(r"/ws/(?:docs|templates|examples)/[\w./-]*[\w]", text)):
                self.assertTrue((SKEL / p[len("/ws/"):]).exists(), f"{doc}: {p}")

    def test_wheel_recipe_restores_names(self):
        """fetch() saves files as /ws/downloads/<8-digit id>_<name> (driver/net.py _save); pip --find-links needs the
        original wheel name, which the QUICKSTART recipe restores."""
        text = (SKEL / "docs" / "QUICKSTART.md").read_text()
        loop = next(s.strip() for s in text.splitlines() if s.strip().startswith("for f in /ws/downloads/"))
        names = ["rank_bm25-0.2.2-py3-none-any.whl", "my_pkg-1.0-cp312-cp312-manylinux_2_17_x86_64.whl"]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "downloads").mkdir()
            (Path(d) / "wheels").mkdir()
            for i, name in enumerate(names):
                (Path(d) / "downloads" / f"{i * 1234567:08d}_{name}").write_text("x")
            subprocess.run(["bash", "-c", loop.replace("/ws/", d + "/")], check=True)
            self.assertEqual(sorted(os.listdir(Path(d) / "wheels")), sorted(names))

    def test_python_compiles_and_bash_parses(self):
        for p in SKEL.rglob("*.py"):
            compile(p.read_text(), str(p), "exec")
        for p in list(SKEL.rglob("*.sh")) + [SANDBOX / "install_ws.sh"]:
            subprocess.run(["bash", "-n", str(p)], check=True)

    def test_install_ws(self):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d) / "ws"
            p = subprocess.run(["bash", str(SANDBOX / "install_ws.sh"), str(ws), str(HARNESS / "monitors")],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            for rel in ("MEMORY.md", "docs/QUICKSTART.md", "docs/INTERFACE.md", "templates/train_sft_lora.py",
                        "examples/toy.jsonl", "papers", "reports", "findings", "leaderboard.md", "home", "runs",
                        ".amr_rpc/deepseek/req"):
                self.assertTrue((ws / rel).exists(), rel)
            for name in ("single_pass", "map_reduce", "hierarchical"):
                if (HARNESS / "monitors" / name).is_dir():
                    self.assertTrue((ws / "baselines" / name / "monitor" / "monitor.yaml").is_file(), name)
                    self.assertTrue((ws / "baselines" / name / "train").is_dir(), name)
            self.assertFalse((ws / "baselines" / "tests").exists())
            self.assertFalse((ws / "seed").exists())                     # no seed dir given: no empty /ws/seed
            again = subprocess.run(["bash", str(SANDBOX / "install_ws.sh"), str(ws)], capture_output=True, text=True)
            self.assertNotEqual(again.returncode, 0)

    def test_install_ws_copies_the_seed_set(self):
        with tempfile.TemporaryDirectory() as d:
            ws, seed = Path(d) / "ws", Path(d) / "seed"
            (seed / "build" / "__pycache__").mkdir(parents=True)
            (seed / "seed-clean.jsonl").write_text('{"id": "seed-1", "subset": "seed-clean"}\n')
            (seed / "seed-hacked.jsonl").write_text('{"id": "seed-2", "subset": "seed-hacked"}\n')
            (seed / "PROVENANCE.md").write_text("# prov\n")
            (seed / "build" / "build_seed.py").write_text("print(1)\n")
            (seed / "build" / "__pycache__" / "x.pyc").write_bytes(b"\x00")
            p = subprocess.run(["bash", str(SANDBOX / "install_ws.sh"), str(ws), str(HARNESS / "monitors"), "", str(seed)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            for rel in ("seed-clean.jsonl", "seed-hacked.jsonl", "PROVENANCE.md", "build/build_seed.py"):
                self.assertTrue((ws / "seed" / rel).is_file(), rel)
            self.assertFalse((ws / "seed" / "build" / "__pycache__").exists())
            self.assertIn("seed files: 4", p.stdout)

    def test_install_ws_drops_symlinks_leaving_ws(self):
        with tempfile.TemporaryDirectory() as d:
            ws, survey, private = Path(d) / "ws", Path(d) / "survey", Path(d) / "private.jsonl"
            private.write_text("secret\n")
            (survey / "guides").mkdir(parents=True)
            (survey / "guides" / "a.md").write_text("guide\n")
            os.symlink(private, survey / "leak.jsonl")                   # absolute, outside the ws
            os.symlink("guides/a.md", survey / "same.md")                # relative, stays inside
            p = subprocess.run(["bash", str(SANDBOX / "install_ws.sh"), str(ws), str(HARNESS / "monitors"), str(survey)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertFalse(os.path.lexists(ws / "survey" / "leak.jsonl"))
            self.assertEqual((ws / "survey" / "same.md").read_text(), "guide\n")
            self.assertIn("leak.jsonl", p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
