"""Batch generation with Qwen3.5-9B through amr_model (vLLM), e.g. to self-label examples or to generate data.

Input JSONL, one per line: {"id": ..., "messages": [{"role", "content"}, ...]} (chat template applied) or
{"id": ..., "prompt": "..."} (raw completion). Output JSONL, appended as results arrive:
{"id", "text", "thinking", "finish_reason"} (lists when --n > 1). Ids already in --out are skipped, so a killed job
can simply be resubmitted.

    python3 gpu_vllm_generate.py --in prompts.jsonl --out gen.jsonl [--weights base|lora:DIR|checkpoint:DIR]
        [--monitor_dir DIR] [--enable_thinking] [--max_tokens 16384] [--temperature T] [--n 1] [--workers 64]
    # several GPUs: one server per GPU, one output file per shard
    for i in 0 1 2 3; do CUDA_VISIBLE_DEVICES=$i python3 gpu_vllm_generate.py --in p.jsonl --out gen.$i.jsonl \
        --shard $i --num_shards 4 & done; wait

Starts a dev server (amr_model.serve) unless $AMR_MODEL_SOCKET is set. Dev sessions have no token cap. Requests are
sent concurrently (--workers) and batched by vLLM. Sampling defaults follow the Qwen3.5 model card.
"""
from __future__ import annotations

import argparse
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import amr_model

FALLBACK = {True: dict(temperature=1.0, top_p=0.95, top_k=20, presence_penalty=1.5),
            False: dict(temperature=0.7, top_p=0.8, top_k=20, presence_penalty=1.5)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--weights", default="base", help="base | lora:DIR | checkpoint:DIR")
    ap.add_argument("--monitor_dir", default=None, help="serve exactly what this monitor.yaml loads (overrides --weights)")
    ap.add_argument("--lora", default="default", help='adapter per call: "default", a name from extra_loras, or "none"')
    ap.add_argument("--enable_thinking", action="store_true")
    ap.add_argument("--max_tokens", type=int, default=16384)
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--top_p", type=float, default=None)
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--workers", type=int, default=64)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num_shards", type=int, default=1)
    a = ap.parse_args(argv)

    with open(a.inp) as f:
        rows = [json.loads(line) for line in f if line.strip()][a.shard::a.num_shards]
    done, torn = set(), False
    if os.path.exists(a.out):
        with open(a.out) as f:
            for line in f:
                torn = not line.endswith("\n")
                try:
                    done.add(json.loads(line)["id"])
                except (ValueError, KeyError, TypeError):  # cut off when an earlier job was killed: redo it
                    pass
    todo = [r for r in rows if r["id"] not in done]
    print(f"{len(rows)} records, {len(done)} already done, {len(todo)} to generate", flush=True)
    if not todo:
        return

    srv = None
    if not os.environ.get("AMR_MODEL_SOCKET"):
        srv = amr_model.serve(monitor_dir=a.monitor_dir, weights=a.weights)
    m = amr_model.connect()
    defaults = getattr(amr_model, "THINKING_DEFAULTS" if a.enable_thinking else "INSTRUCT_DEFAULTS",
                       FALLBACK[a.enable_thinking])
    sampling = {**defaults, **{k: v for k, v in dict(temperature=a.temperature, top_p=a.top_p).items() if v is not None}}
    lora = None if a.lora == "none" else a.lora
    lock, t0, n_done = threading.Lock(), time.time(), [0]
    out = open(a.out, "a")
    if torn:  # never append onto a cut-off line
        out.write("\n")

    def one(r: dict):
        if "messages" in r:
            prompt = m.apply_chat_template(r["messages"], enable_thinking=a.enable_thinking)
        else:
            prompt = r["prompt"]
        try:
            comps = m.generate(prompt, max_tokens=a.max_tokens, n=a.n, seed=a.seed, lora=lora, **sampling)[0]
        except amr_model.ModelError as e:
            print(f"{r['id']}: {e}", flush=True)
            return
        texts, thinks = [], []
        for c in comps:
            t = c.text or ""
            if "</think>" in t:
                th, ans = t.rsplit("</think>", 1)
            elif a.enable_thinking and "messages" in r:  # cut off while thinking: no answer (as amr_model's chat())
                th, ans = t, ""
            else:
                th, ans = "", t
            texts.append(ans.strip())
            thinks.append(th.replace("<think>", "").strip())
        rec = {"id": r["id"], "text": texts if a.n > 1 else texts[0], "thinking": thinks if a.n > 1 else thinks[0],
               "finish_reason": [c.finish_reason for c in comps] if a.n > 1 else comps[0].finish_reason}
        with lock:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            n_done[0] += 1
            if n_done[0] % 50 == 0 or n_done[0] == len(todo):
                print(f"{n_done[0]}/{len(todo)} done, {time.time() - t0:.0f}s", flush=True)

    try:
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(one, todo))
        print("usage:", json.dumps(m.usage()), flush=True)
    finally:
        out.close()
        if srv:
            srv.stop()


if __name__ == "__main__":
    main()
