"""amr_model.Model.tokenizer is loaded once under a process-wide lock (dry run 5: a thread pool sharing one Model hit
transformers' non-thread-safe lazy import, "cannot import name 'AutoTokenizer'", on ~120 of 128 threads)."""
import sys
import threading
import time
import types

import common  # noqa: F401  (sys.path: driver, lib, eval)
import amr_model


def test_tokenizer_loads_once_under_concurrency():
    calls, inside, max_inside = [], [0], [0]

    class FakeAutoTokenizer:
        @staticmethod
        def from_pretrained(path):
            inside[0] += 1
            max_inside[0] = max(max_inside[0], inside[0])
            time.sleep(0.05)          # a slow load: without the lock, many threads would be in here at once
            calls.append(path)
            inside[0] -= 1
            return object()

    fake = types.ModuleType("transformers")
    fake.AutoTokenizer = FakeAutoTokenizer
    saved = sys.modules.get("transformers")
    sys.modules["transformers"] = fake
    try:
        models = [amr_model.Model(socket="/nonexistent.sock"), amr_model.Model(socket="/nonexistent.sock")]
        got, errs = [], []

        def use(i):
            try:
                got.append(models[i % 2].tokenizer)
            except Exception as e:  # noqa: BLE001
                errs.append(e)
        ts = [threading.Thread(target=use, args=(i,)) for i in range(64)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert errs == [] and len(got) == 64
        assert len(calls) == 2 and max_inside[0] == 1          # one load per Model, never two at the same time
        assert len({id(t) for t in got}) == 2
    finally:
        if saved is not None:
            sys.modules["transformers"] = saved
        else:
            sys.modules.pop("transformers", None)
