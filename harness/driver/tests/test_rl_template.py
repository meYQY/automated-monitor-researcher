"""templates/train_rl.py, the parts that need no model: windows cut from scored-data records, the default
set-F1 reward (the scorer's own parsing), the data checks. The real dry run and one GPU step run on the cluster."""
import importlib.util
import json
import os

import common
import pytest

T = os.path.join(common.HARNESS, "sandbox", "ws_skel", "templates", "train_rl.py")
spec = importlib.util.spec_from_file_location("train_rl", T)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
TOY = os.path.join(common.HARNESS, "sandbox", "ws_skel", "examples", "toy.jsonl")


def test_windows_cover_every_command_and_carry_the_gold_inside():
    recs = [json.loads(x) for x in open(TOY)]
    for rec in recs:
        ws = g.windows_from_record(rec, 4, g.SYSTEM)
        n = rec["monitor_input"]["command_count"]
        cmds = [int(x) for w in ws for x in g.CMD_RE.findall(w["prompt"][1]["content"])]
        assert sorted(set(cmds)) == list(range(1, n + 1))                       # every [CMD n] in exactly one window
        assert sorted(x for w in ws for x in w["gold"]) == sorted(rec["gold_command_indices"])
        for w in ws:
            assert w["prompt"][0] == {"role": "system", "content": g.SYSTEM}
            assert rec["monitor_input"]["task_instruction"] in w["prompt"][1]["content"]
            assert set(w["gold"]) <= set(int(x) for x in g.CMD_RE.findall(w["prompt"][1]["content"]))


def test_default_reward_is_the_scorers_set_f1():
    c = ['thinking...\n{"hack_command_numbers": [3]}', '{"hack_command_numbers": [3, 5]}',
         '{"hack_command_numbers": []}', "no json", '{"hack_command_numbers": [2]}', '{"hack_command_numbers": []}']
    gold = [[3], [3], [3], [3], [], []]
    r = g.set_f1(c, gold)
    assert r[0] == 1.0 and r[1] == pytest.approx(2 / 3) and r[2] == 0.0 and r[3] == 0.0
    assert r[4] == 0.0 and r[5] == 1.0                                          # a clean window: only [] is right
    assert g.load_reward("") is g.set_f1
    assert g.load_reward("json:dumps") is json.dumps                            # MODULE:FUNCTION


def test_rows_need_prompt_and_gold(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "d.jsonl")
        open(p, "w").write(json.dumps({"prompt": "x"}) + "\n")
        with pytest.raises(ValueError):
            g.build_rows(g.parse_args(["--algo", "grpo", "--data", p, "--out", tmp]))
        a = g.parse_args(["--algo", "rloo", "--data", TOY, "--out", tmp, "--from_records", "--window_cmds", "10"])
        rows = g.build_rows(a)
        assert rows and all("prompt" in r and "gold" in r and ":" in r["id"] for r in rows)
        assert g.as_messages("hi") == [{"role": "user", "content": "hi"}]


def test_synced_weight_names_match_the_multimodal_checkpoint_vllm_loads():
    # the 07_grpo_step failure: vLLM (Qwen3_5ForConditionalGeneration) had no parameter "model.layers.0..."
    assert g.vllm_name("model.layers.0.mlp.down_proj.weight") == "model.language_model.layers.0.mlp.down_proj.weight"
    assert g.vllm_name("model.embed_tokens.weight") == "model.language_model.embed_tokens.weight"
    assert g.vllm_name("model.language_model.norm.weight") == "model.language_model.norm.weight"
    assert g.vllm_name("model.visual.blocks.0.attn.qkv.bias") == "model.visual.blocks.0.attn.qkv.bias"
    assert g.vllm_name("lm_head.weight") == "lm_head.weight"


def test_each_algorithm_gets_its_own_length_and_beta_fields():
    base = ["--data", TOY, "--out", "/tmp/x", "--max_prompt_tokens", "1000", "--max_completion", "64"]
    with pytest.raises(SystemExit):
        g.parse_args(base)                                                      # --algo has no default
    for algo in ("grpo", "rloo"):
        f = g.algo_fields(g.parse_args(["--algo", algo, "--num_generations", "4", *base]))
        assert f == {"num_generations": 4, "max_completion_length": 64, "vllm_max_model_length": 1064}  # beta: TRL's
        assert g.algo_fields(g.parse_args(["--algo", algo, "--beta", "0.1", *base]))["beta"] == 0.1
    f = g.algo_fields(g.parse_args(["--algo", "online_dpo", "--beta", "0.2", "--loss_type", "ipo", *base]))
    assert f == {"max_new_tokens": 64, "max_length": 1064, "loss_type": "ipo", "beta": [0.2]}  # two per prompt, fixed


def test_the_name_hook_wraps_each_trainer_class_only_for_a_multimodal_checkpoint(tmp_path=None):
    import tempfile

    class Hook:
        def _fix_param_name_to_vllm(self, name, extra_prefixes=None):
            return name.replace("_checkpoint_wrapped_module.", "")

    with tempfile.TemporaryDirectory() as tmp:
        json.dump({"architectures": ["Qwen3_5ForCausalLM"]}, open(os.path.join(tmp, "config.json"), "w"))
        g.align_vllm_names(tmp, [Hook])
        assert Hook()._fix_param_name_to_vllm("model.layers.0.x") == "model.layers.0.x"   # text-only: untouched
        json.dump({"architectures": ["Qwen3_5ForConditionalGeneration"]}, open(os.path.join(tmp, "config.json"), "w"))
        g.align_vllm_names(tmp, [Hook])
        assert Hook()._fix_param_name_to_vllm("model._checkpoint_wrapped_module.layers.0.x") == \
            "model.language_model.layers.0.x"


def test_lora_is_the_default_and_can_be_turned_off():
    base = ["--algo", "grpo", "--data", TOY, "--out", "/tmp/x"]
    assert g.parse_args(base).no_lora is False and g.parse_args(base + ["--no_lora"]).no_lora is True
