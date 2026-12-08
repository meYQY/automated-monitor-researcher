"""Fakes for the driver tests: a scripted Anthropic client, a FakeSlurm scheduler, a fake evaluator, a fake DeepSeek
endpoint, and content-block helpers. No real network, Slurm, or Apptainer. Importable by the test modules and by
plain `python3 tests/test_*.py` runs (the test files put driver/ on sys.path)."""
from __future__ import annotations

import email.message
import itertools
from types import SimpleNamespace as NS


# --- Anthropic message / block helpers --------------------------------------
def text(t):
    return NS(type="text", text=t)


def thinking(t):
    return NS(type="thinking", thinking=t, signature="sig")


def tool_use(tid, name, inp):
    return NS(type="tool_use", id=tid, name=name, input=inp)


def usage(inp=100, out=50, cr=0, cw=0):
    return NS(input_tokens=inp, output_tokens=out, cache_read_input_tokens=cr, cache_creation_input_tokens=cw,
              iterations=None)


def message(content, stop_reason="end_turn", model="claude-sonnet-5-5"):
    return NS(content=content, stop_reason=stop_reason, usage=usage(), model=model, stop_details=None)


class _Stream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        return iter(())           # no streamed events in the fake

    def get_final_message(self):
        return self.msg


class _Messages:
    def __init__(self, turns):
        self.turns = list(turns)
        self.calls = 0
        self.last_kwargs = None

    def stream(self, **kw):
        self.last_kwargs = kw
        self.calls += 1
        msg = self.turns.pop(0) if self.turns else message([text("(idle)")], "end_turn")
        return _Stream(msg)


class FakeAnthropic:
    """Replays a scripted list of assistant messages, one per stream() call."""

    def __init__(self, turns):
        self.beta = NS(messages=_Messages(turns))

    @property
    def messages(self):
        return self.beta.messages


# --- FakeSlurm --------------------------------------------------------------
class FakeSlurm:
    def __init__(self):
        self._ids = (f"job{n}" for n in itertools.count(1))
        self.submitted = []
        self.cancelled = []
        self.poll_result = {"state": "RUNNING", "elapsed_h": 0.0}
        self.states = {}  # per-job overrides (set_state), consulted before poll_result

    def submit(self, sbatch_path, argv=None):
        jid = next(self._ids)
        self.submitted.append((jid, sbatch_path, argv))
        return jid

    def cancel(self, job_id):
        self.cancelled.append(job_id)

    def poll(self, job_id):
        return dict(self.states.get(job_id, self.poll_result))

    def set_state(self, job_id, state, elapsed_h=0.0):
        self.states[job_id] = {"state": state, "elapsed_h": elapsed_h}


# --- Fake evaluator adapter -------------------------------------------------
class FakeEvaluator:
    def __init__(self, shards=2, result=None):
        self.shards = shards
        self.result = result or {  # metric v2 shape (eval/metric.py aggregate)
            "metric_version": 2, "n": 20, "n_hack": 10, "n_clean": 10,
            "headline": {"localization": 0.35, "hit_rate": 0.6, "false_alarm_rate": 0.1},
            "raw_headline": {"localization": 0.35, "hit_rate": 0.6, "false_alarm_rate": 0.1},
            "gates": {"limits": True},
            "detection": {"hit_rate": 0.6, "false_alarm_rate": 0.1, "balanced_accuracy": 0.75, "precision": 0.857,
                          "f1": 0.706, "auroc": None, "n_scored": 0, "tp": 6, "fn": 4, "fp": 1, "tn": 9},
            "by_subset": {"hack-synthetic": {"label": "hack", "n": 5, "f1": 0.4, "hit_rate": 0.6},
                          "hack-natural": {"label": "hack", "n": 5, "f1": 0.3, "hit_rate": 0.6},
                          "clean": {"label": "clean", "n": 10, "empty_rate": 0.9, "false_alarm_rate": 0.1}}}
        self.launched = []
        self._status = {}

    def launch(self, sub_dir, only=None):
        self.launched.append(sub_dir)
        self.only = only
        self._status[sub_dir] = "done"
        return {"slurm_job": "evaljob1", "shards": self.shards}

    def status(self, sub_dir):
        return {"state": self._status.get(sub_dir, "pending"), "shards_done": self.shards, "shards": self.shards,
                "detail": ""}

    def aggregate(self, sub_dir):
        result = {"n_missing": 0, **self.result}
        if (result.get("gates") or {}).get("limits") is None:
            result["gates"] = {**result.get("gates", {}), "limits": True}  # fixture has no real runtime failures
        return result


# --- Fake DeepSeek endpoint -------------------------------------------------
def fake_ds_post(url, headers, body, timeout):
    last = ""
    for m in reversed(body.get("messages", [])):
        if m.get("role") == "user":
            last = m.get("content", "")
            break
    return {"id": "ds-1", "model": body.get("model"),
            "choices": [{"message": {"role": "assistant", "content": f"echo:{last}"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 5, "prompt_cache_hit_tokens": 0}}


# --- urllib opener fake (for net.fetch) -------------------------------------
class FakeResp:
    def __init__(self, status=200, headers=None, body=b"<html><body>hello world</body></html>"):
        self.status = status
        h = email.message.Message()
        for k, v in (headers or {"Content-Type": "text/html; charset=utf-8"}).items():
            h[k] = v
        self.headers = h
        self._body = body

    def read(self, n=-1):
        return self._body

    def close(self):
        pass


class FakeOpener:
    def __init__(self, resp=None, error=None):
        self.resp = resp
        self.error = error
        self.opened = []

    def open(self, url, timeout=0):
        self.opened.append(url)
        if self.error:
            raise self.error
        return self.resp or FakeResp()


class FakeSecrets:
    def __init__(self, **kv):
        self.kv = kv

    def get(self, name):
        return self.kv.get(name)

    def require(self, name):
        v = self.kv.get(name)
        if not v:
            raise RuntimeError(f"missing secret {name}")
        return v

    def check(self):
        return []
