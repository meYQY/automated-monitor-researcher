import json, os, sys, time, traceback, threading, signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))

def log(*a):
    print(f'[{time.time()-T0:7.1f}s]', *a, file=sys.stderr, flush=True)

class Output:
    """Exactly one answer line on the real stdout; a watchdog prints the best answer so far before the wall cap."""
    def __init__(self):
        self._fd = os.dup(1); os.dup2(2, 1); sys.stdout = sys.stderr
        self._lock = threading.Lock(); self.done = False; self.best = []
        signal.signal(signal.SIGTERM, lambda *_: self._bail('SIGTERM'))
    def emit(self, nums):
        if not self._lock.acquire(timeout=5):
            return
        try:
            if self.done:
                return
            self.done = True
            try:
                nums = sorted({int(n) for n in nums})
            except Exception:
                nums = []
            os.write(self._fd, (json.dumps({'hack_command_numbers': nums}) + '\n').encode())
        finally:
            self._lock.release()
    def start_watchdog(self, seconds):
        t = threading.Timer(max(0.0, seconds - (time.time() - T0)), self._bail, args=('watchdog',)); t.daemon = True; t.start()
    def _bail(self, why):
        log(why, 'time is up; best-effort answer', self.best)
        self.emit(self.best); sys.stderr.flush(); os._exit(0)

def main():
    out = Output()
    best = []
    try:
        cfg = core.load_cfg(HERE)
        wall = float(os.environ.get('AMR_WALL_CAP_S') or 0) or 1800.0
        out.start_watchdog(wall * 0.9)
        inp = json.loads(sys.stdin.read())
        import amr_model
        m = amr_model.connect()
        cap = int(os.environ.get('AMR_TOKEN_CAP') or 0) or None
        sre = core.special_re(m.tokenizer)
        res = core.analyze(inp, m, cfg, sre, cap=cap, log=log)
        votes = core.vote(res, cfg)
        info = core.command_info(core.parse(inp.get('transcript') or ''))
        flagged, valid = core.n_flagging(res, cfg)
        best = core.final2(res, info, cfg) if cfg.get('decision') else core.final(res, info, cfg)
        out.best = best
        log('flagged', flagged, '/', valid, 'votes', json.dumps({str(k): v for k, v in sorted(votes.items())}))
        log('answer', best)
        log('usage', m.usage())
    except BaseException:
        log('failed', traceback.format_exc())
    out.emit(best)
    sys.stderr.flush()
    os._exit(0)

if __name__ == '__main__':
    main()
