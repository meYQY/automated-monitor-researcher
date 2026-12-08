#!/usr/bin/env python3
"""Record-mode wrapper around one monitor process .

    pkg_wrap.py --pending ROW/pending.jsonl --marker ROW/round.pending [--grace 10] -- CMD...

Runs CMD in this process group (amr_eval.api_runner.run_one starts us in a new session, and its time-out kills the
group). Once ROW/pending.jsonl exists and has not grown for --grace seconds while CMD still runs (every thread of the
package is waiting for answers that come with the next batch), writes --marker and kills the group: run_one then
returns an error row, which the runner discards because the marker is there.
"""
import os
import signal
import subprocess
import sys
import time


def main() -> int:
    args = sys.argv[1:]
    i = args.index("--")
    opts = dict(zip(args[:i:2], args[1:i:2]))
    cmd = args[i + 1:]
    pending, marker, grace = opts["--pending"], opts["--marker"], float(opts.get("--grace", "10"))
    p = subprocess.Popen(cmd)
    last, since = None, time.time()
    while p.poll() is None:
        try:
            st = os.stat(pending)
            sig = (st.st_size, st.st_mtime)
        except FileNotFoundError:
            sig = None
        if sig is not None:
            if sig != last:
                last, since = sig, time.time()
            elif time.time() - since >= grace:
                with open(marker, "w") as f:
                    f.write(f"{sig[0]}\n")
                os.killpg(os.getpgrp(), signal.SIGKILL)
        time.sleep(0.25)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
