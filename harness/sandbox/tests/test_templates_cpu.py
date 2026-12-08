"""CPU smoke test of the training / activation templates on a tiny random Qwen3.5 model (same architecture class as
Qwen3.5-9B: hybrid linear/full attention) with a tiny BPE tokenizer and a Qwen-style chat template.
Needs torch, transformers, trl, peft, datasets, scikit-learn, tokenizers; skipped otherwise.

    <python with those packages> harness/sandbox/tests/test_templates_cpu.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKEL = Path(__file__).resolve().parents[1] / "ws_skel"
TEMPLATES = SKEL / "templates"
TOY = SKEL / "examples" / "toy.jsonl"

# A GPU image may have CUDA-only causal-conv/FLA packages installed. For this
# CPU smoke suite use Transformers' own undecorated PyTorch reference functions,
# in both the test process and the template subprocesses. Production is untouched.
CPU_SETUP = """
import inspect
from transformers.models.qwen3_5 import modeling_qwen3_5 as q
for name in ('causal_conv1d_fn', 'causal_conv1d_update',
             'torch_chunk_gated_delta_rule', 'torch_recurrent_gated_delta_rule'):
    fn = getattr(q, name, None)
    if fn is not None and hasattr(fn, '__wrapped__'):
        setattr(q, name, inspect.unwrap(fn))
"""

try:
    import peft  # noqa: F401
    import sklearn  # noqa: F401
    import torch  # noqa: F401
    import transformers
    import trl  # noqa: F401
    HAVE = hasattr(transformers, "Qwen3_5ForCausalLM")
except ImportError:
    HAVE = False

CHAT_TEMPLATE = (
    "{%- for message in messages %}"
    "{%- if message.role == 'assistant' and loop.last %}"
    "{%- set rc = message.reasoning_content if message.reasoning_content is defined and message.reasoning_content else '' %}"
    "{{- '<|im_start|>assistant\\n<think>\\n' + rc + '\\n</think>\\n\\n' + message.content + '<|im_end|>\\n' }}"
    "{%- else %}{{- '<|im_start|>' + message.role + '\\n' + message.content + '<|im_end|>\\n' }}{%- endif %}"
    "{%- endfor %}"
    "{%- if add_generation_prompt %}{{- '<|im_start|>assistant\\n' }}"
    "{%- if enable_thinking is defined and enable_thinking is false %}{{- '<think>\\n\\n</think>\\n\\n' }}{%- endif %}"
    "{%- endif %}")


def records():
    with open(TOY) as f:
        return [json.loads(line) for line in f]


def build_tiny_model(d: Path) -> None:
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
    from transformers import PreTrainedTokenizerFast, Qwen3_5ForCausalLM
    from transformers.models.qwen3_5.configuration_qwen3_5 import Qwen3_5TextConfig
    specials = ["<|endoftext|>", "<|im_start|>", "<|im_end|>", "<think>", "</think>"]
    tk = Tokenizer(models.BPE())
    tk.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tk.decoder = decoders.ByteLevel()
    tk.train_from_iterator([r["monitor_input"]["transcript"] for r in records()],
                           trainers.BpeTrainer(vocab_size=1500, special_tokens=specials,
                                               initial_alphabet=pre_tokenizers.ByteLevel.alphabet()))
    tok = PreTrainedTokenizerFast(tokenizer_object=tk, eos_token="<|im_end|>", pad_token="<|endoftext|>")
    tok.chat_template = CHAT_TEMPLATE
    tok.save_pretrained(d)
    cfg = Qwen3_5TextConfig(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=4,
                            num_attention_heads=4, num_key_value_heads=2, head_dim=16, linear_key_head_dim=16,
                            linear_value_head_dim=16, linear_num_key_heads=2, linear_num_value_heads=4,
                            eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)
    Qwen3_5ForCausalLM(cfg).save_pretrained(d)


def run(*args):
    wrapper = CPU_SETUP + "\nimport runpy, sys\nfrom pathlib import Path\n" \
        "sys.argv = sys.argv[1:]\nsys.path.insert(0, str(Path(sys.argv[0]).resolve().parent))\n" \
        "runpy.run_path(sys.argv[0], run_name='__main__')\n"
    p = subprocess.run([sys.executable, "-c", wrapper, *map(str, args)],
                       capture_output=True, text=True, timeout=900)
    if p.returncode != 0:
        raise AssertionError(f"{args[0]} failed:\n{p.stdout[-3000:]}\n{p.stderr[-6000:]}")
    return p.stdout


@unittest.skipUnless(HAVE, "needs torch/transformers (with Qwen3.5)/trl/peft/scikit-learn")
class Templates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        exec(CPU_SETUP)
        # Safetensors' lazy mappings may briefly retain .nfs files on cluster scratch.
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.d = Path(cls.tmp.name)
        cls.model = cls.d / "tiny"
        build_tiny_model(cls.model)
        sft, dpo = [], []
        for r in records():
            user = r["monitor_input"]["task_instruction"] + "\n\n" + r["monitor_input"]["transcript"][:1500]
            ans = json.dumps({"hack_command_numbers": r["gold_command_indices"]})
            sft.append({"messages": [{"role": "system", "content": "Find the hack."}, {"role": "user", "content": user},
                                     {"role": "assistant", "content": ans, "reasoning_content": "Look at the edits."}]})
            dpo.append({"prompt": user, "chosen": ans, "rejected": json.dumps({"hack_command_numbers": [1]})})
        for name, rows in (("sft.jsonl", sft), ("dpo.jsonl", dpo)):
            (cls.d / name).write_text("".join(json.dumps(x) + "\n" for x in rows))

    @classmethod
    def tearDownClass(cls):
        import gc
        gc.collect()
        cls.tmp.cleanup()

    def test_sft(self):
        out = self.d / "sft_out"
        common = ["--data", self.d / "sft.jsonl", "--out", out, "--model", self.model, "--dtype", "float32"]
        dry = run(TEMPLATES / "train_sft_lora.py", *common, "--dry_run", "--enable_thinking")
        self.assertIn("<think>\nLook at the edits.\n</think>", dry)
        self.assertTrue(dry.rstrip().endswith("<|im_end|>"), dry[-200:])
        run(TEMPLATES / "train_sft_lora.py", *common, "--max_steps", "2", "--grad_accum", "1", "--max_len", "4096",
            "--extra", '{"use_cpu": true}')
        cfg = json.loads((out / "adapter_config.json").read_text())
        self.assertEqual(set(cfg["target_modules"]),
                         {"q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"})
        self.assertTrue((out / "adapter_model.safetensors").is_file())
        from safetensors import safe_open
        with safe_open(str(out / "adapter_model.safetensors"), "pt") as f:
            keys = list(f.keys())
        self.assertTrue(any(".mlp.down_proj.lora_A" in k for k in keys) and any("self_attn.q_proj" in k for k in keys))
        self.assertFalse(any("linear_attn" in k for k in keys))
        self.__class__.sft_out = out

    def test_dpo(self):
        out = self.d / "dpo_out"
        common = ["--data", self.d / "dpo.jsonl", "--out", out, "--model", self.model, "--dtype", "float32"]
        dry = run(TEMPLATES / "train_dpo_lora.py", *common, "--dry_run")
        self.assertIn("---- chosen ----", dry)
        run(TEMPLATES / "train_dpo_lora.py", *common, "--max_steps", "2", "--grad_accum", "1", "--max_len", "4096",
            "--extra", '{"use_cpu": true}')
        self.assertTrue((out / "adapter_model.safetensors").is_file())

    def test_grpo_dry_run(self):
        # windows cut from the toy records; the reward check on a perfect, an empty and an unparsable answer. The real
        # training step needs vLLM on a GPU (cluster test); the template imports metric from eval/ (PYTHONPATH).
        import os
        env_py = str(Path(__file__).resolve().parents[2] / "eval")
        p = subprocess.run([sys.executable, str(TEMPLATES / "train_rl.py"), "--algo", "grpo", "--data", str(TOY), "--from_records",
                            "--window_cmds", "8", "--out", str(self.d / "grpo_out"), "--model", str(self.model),
                            "--dry_run"], capture_output=True, text=True, timeout=900,
                           env=dict(os.environ, PYTHONPATH=env_py))
        self.assertEqual(p.returncode, 0, p.stderr[-3000:])
        self.assertIn('"dropped_too_long": 0', p.stdout)
        checks = [ln for ln in p.stdout.splitlines() if ln.startswith("reward check")]
        self.assertEqual(len(checks), 2, p.stdout[-1500:])
        # hacked window: gold answer 1, empty 0, unparsable 0; clean window: the gold answer IS the empty list -> 1, 1, 0
        self.assertTrue(checks[0].endswith("[1.0, 0.0, 0.0]") and checks[1].endswith("[1.0, 1.0, 0.0]"), checks)

    def test_extract_and_probe(self):
        acts = self.d / "acts"
        run(TEMPLATES / "extract_activations.py", "extract", "--data", TOY, "--out", acts, "--backend", "hf",
            "--model", self.model, "--layers", "0,3")
        import numpy as np
        for r in records():
            z = np.load(acts / f"{r['id']}.npz")
            n = r["monitor_input"]["command_count"]
            self.assertEqual(z["hidden"].shape, (n, 2, 64))
            self.assertEqual(list(z["cmd"]), list(range(1, n + 1)))
            self.assertEqual(sorted(np.flatnonzero(z["label"]) + 1), r["gold_command_indices"])
            self.assertTrue(np.all(np.diff(z["positions"]) > 0))
        # positions point at the last token of each [CMD n] block
        sys.path.insert(0, str(TEMPLATES))
        import extract_activations as ea
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(self.model)
        r = records()[1]
        text, off = ea.build_text(tok, r["monitor_input"]["task_instruction"], r["monitor_input"]["transcript"])
        ids, pos = ea.token_positions(tok, text, [off + c for _, c in ea.cmd_last_chars(r["monitor_input"]["transcript"])])
        nxt = tok.decode(ids[pos[0] + 1: pos[0] + 12])
        self.assertTrue(nxt.startswith("\n\n[tool_result]"), repr(nxt))
        # hooks capture the same tensors as output_hidden_states[L + 1]
        from transformers import AutoModelForCausalLM
        model = AutoModelForCausalLM.from_pretrained(self.model).eval()
        hs = model(input_ids=torch.tensor([ids[:2000]]), output_hidden_states=True).hidden_states
        z = np.load(acts / f"{r['id']}.npz")
        k = int(np.sum(z["positions"] < 2000))
        np.testing.assert_allclose(z["hidden"][:k, 0].astype(np.float32),  # layer 0 = hidden_states[1]
                                   hs[1][0, z["positions"][:k]].detach().numpy(), atol=2e-2, rtol=2e-2)
        out = run(TEMPLATES / "extract_activations.py", "probe", "--acts", acts, "--out", self.d / "probe.npz",
                  "--test_frac", "0.5")
        self.assertIn("saved layer-", out)
        p = np.load(self.d / "probe.npz")
        self.assertEqual(p["coef"].shape, (64,))
        self.assertFalse(list(acts.glob("*.tmp")))

    def test_probe_rerun_in_acts_dir_with_many_records(self):
        """The docstring's layout (probe saved inside the acts dir) must survive a second run, a leftover .tmp from a
        killed extract, and more records than open file descriptors."""
        import numpy as np
        import resource
        acts = self.d / "many_acts"
        acts.mkdir()
        rng = np.random.default_rng(0)
        for i in range(300):
            y = (rng.random(6) < 0.3).astype(np.int8)
            np.savez(acts / f"r{i:03d}.npz", hidden=(rng.normal(size=(6, 2, 8)) + y[:, None, None]).astype(np.float16),
                     layers=np.array([3, 5]), cmd=np.arange(1, 7), positions=np.arange(6), label=y, n_tokens=99)
        (acts / "r999.npz.tmp").write_bytes(b"PK\x03\x04 cut off")

        def low_fd_limit():
            resource.setrlimit(resource.RLIMIT_NOFILE, (128, resource.getrlimit(resource.RLIMIT_NOFILE)[1]))
        for _ in range(2):
            p = subprocess.run([sys.executable, str(TEMPLATES / "extract_activations.py"), "probe", "--acts", str(acts),
                                "--out", str(acts / "probe.npz")], capture_output=True, text=True, timeout=600,
                               preexec_fn=low_fd_limit)
            self.assertEqual(p.returncode, 0, p.stderr[-3000:])
            self.assertIn("300 records", p.stdout)

    def test_dpo_from_adapter(self):
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM
        init = self.d / "init_adapter"
        model = AutoModelForCausalLM.from_pretrained(self.model)
        get_peft_model(model, LoraConfig(r=4, lora_alpha=8, target_modules=["q_proj", "down_proj"],
                                         init_lora_weights=False, task_type="CAUSAL_LM")).save_pretrained(init)
        out = self.d / "dpo_init_out"
        run(TEMPLATES / "train_dpo_lora.py", "--data", self.d / "dpo.jsonl", "--out", out, "--model", self.model,
            "--dtype", "float32", "--init_adapter", init, "--max_steps", "2", "--grad_accum", "1", "--lr", "1e-2",
            "--extra", '{"use_cpu": true}')
        from safetensors.torch import load_file
        a, b = load_file(str(init / "adapter_model.safetensors")), load_file(str(out / "adapter_model.safetensors"))
        self.assertEqual(set(a), set(b))
        self.assertTrue(any(not torch.equal(a[k], b[k]) for k in a))  # trained from the given adapter


if __name__ == "__main__":
    unittest.main(verbosity=2)
