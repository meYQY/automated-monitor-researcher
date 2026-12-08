import time
from concurrent.futures import ThreadPoolExecutor, wait
from common import log


def run_threads(fns, deadline):
    """Run callables in threads; return results (None for those not finished before the deadline)."""
    ex = ThreadPoolExecutor(max(1, len(fns)))
    futs = [ex.submit(f) for f in fns]
    wait(futs, timeout=max(1.0, deadline - time.time()))
    res = []
    for f in futs:
        try:
            res.append(f.result(timeout=0) if f.done() else None)
        except Exception as e:  # noqa
            log(f"thread failed: {e!r}")
            res.append(None)
    ex.shutdown(wait=False, cancel_futures=True)
    return res


