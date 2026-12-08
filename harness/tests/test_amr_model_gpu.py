"""GPU integration test of the amr_model server/client (run inside the image, server already up).
    python3 test_amr_model_gpu.py ADMIN_SOCKET MODEL_SOCKET"""
import json, sys, time
import numpy as np
sys.path.insert(0, "/opt/amr/lib")
import amr_model
from amr_eval.runner import admin

adm, sock = sys.argv[1], sys.argv[2]
def sess(cap=None):
    return admin(adm, "POST", "/admin/sessions", {"cap": cap})["session"]

m = amr_model.connect(sock, sess())
print("info", m.info())
t = time.time()
r = m.chat([{"role": "user", "content": "What is 17*23? Answer with the number only."}], enable_thinking=False, max_tokens=20, temperature=0)[0]
print("chat/no-think:", repr(r.text), r.finish_reason, f"{time.time()-t:.1f}s")
r = m.chat([{"role": "user", "content": "What is 17*23?"}], enable_thinking=True, max_tokens=2000)[0]
print("chat/think: answer", repr(r.text[:200]), "| thinking chars", len(r.thinking), r.finish_reason)
u0 = m.usage(); print("usage", u0)
g = m.generate(["The capital of France is", [785, 6722, 315]], max_tokens=8, n=2, temperature=0.8, logprobs=2)
print("generate n=2:", [[c.text for c in grp] for grp in g], "token_ids?", g[0][0].token_ids is not None, "logprobs?", g[0][0].logprobs is not None)
u1 = m.usage(); print("usage delta", u1["total"] - u0["total"], "expected prompt", m.count_tokens("The capital of France is") + 3)
try:
    gl = m.generate("The capital of France is", max_tokens=8, temperature=0, lora="test")
    print("lora generate:", repr(gl[0][0].text))
except amr_model.ModelError as e:
    print("lora generate FAILED:", e)
info = m.info()
if "hf" in info["engines"]:
    f = m.forward(["Hello world, this is a test.", "Another input"], layers=[0, 15, 31], positions="last")
    print("forward last:", {L: a.shape for L, a in f[0]["hidden"].items()}, f[0]["n_tokens"])
    f = m.forward("Hello world, this is a test.", layers=[20], positions=[[0, 2, -1]], return_logits=True, logits_positions=[[-1]])
    print("forward pos:", f[0]["hidden"][20].shape, f[0]["hidden"][20].dtype, "logits", f[0]["logits"].shape,
          "argmax->", m.tokenizer.decode([int(f[0]["logits"][0].argmax())]))
    t = time.time(); long_ids = list(np.random.RandomState(0).randint(1000, 200000, size=200_000))
    f = m.forward([int(x) for x in long_ids], layers=[16], positions="last"); print(f"forward 200K tokens: {time.time()-t:.1f}s")
    h = m.hf_generate("The capital of France is", max_new_tokens=8)
    v = np.random.RandomState(1).randn(4096).astype(np.float32) * 8
    hs = m.hf_generate("The capital of France is", max_new_tokens=8, steering={20: v}, steering_coef=1.0)
    print("hf_generate:", repr(h.text), "| steered:", repr(hs.text))
# token cap
mc = amr_model.connect(sock, sess(cap=300))
try:
    mc.generate("word " * 400, max_tokens=10); print("CAP NOT ENFORCED (bad)")
except amr_model.TokenCapExceeded as e:
    print("cap refusal ok:", str(e)[:120])
r = mc.generate("Count: one two", max_tokens=1000, temperature=0)
print("clipped completion tokens:", len(r[0][0].token_ids or []), "usage", mc.usage())
# concurrency
import concurrent.futures as cf
t = time.time()
with cf.ThreadPoolExecutor(8) as ex:
    rs = list(ex.map(lambda i: m.generate(f"Story {i}:", max_tokens=200, temperature=0.8)[0][0].text, range(16)))
print(f"16 concurrent x200 tok: {time.time()-t:.1f}s")
print("ALL DONE")
