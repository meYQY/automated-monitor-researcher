"""Durable submission ledger. flock serializes reservations across CPU array tasks.

Receipts cache completed provider calls across preemption: a call replayed after a resume returns the stored
response and is not charged again. An in-flight receipt without a response (the shard was preempted or killed during
the call) is ambiguous: the provider may or may not have billed it. It is charged at its estimate (conservative: the
estimate is at peak prices and above the call's real size), kept as a `lost` entry, and the call is sent again, so a
preempted part resumes instead of failing (the provider offers no exactly-once completion; the overcharge is bounded
by the in-flight estimates). The same holds for a call whose response never arrived (network failure after retries).
A definite provider rejection (an HTTP 4xx other than 429: not billed) releases its reservation and is not charged.
"""
from __future__ import annotations
import contextlib
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time

class SpendCapReached(RuntimeError):
    pass

class UncertainCall(RuntimeError):
    """The provider was unreachable or its outcome unknown after retries: charged at the estimate, not fatal for the
    submission (the part fails and is relaunched; done receipts are replayed free)."""


class ProviderRejected(RuntimeError):
    """A definite rejection (HTTP 4xx other than 429): not billed, the monitor gets the error, the row is scored."""


class ProviderUnavailable(RuntimeError):
    """Raised by a provider client after its retries: 5xx / 429 / network errors throughout. `lost` counts attempts
    whose request may have reached the provider (each is charged at the estimate)."""

    def __init__(self, msg, lost=0):
        super().__init__(msg)
        self.lost = int(lost)


# A shared filesystem returns a stale handle (ESTALE 116; 521 on our cluster's shared file system, "Unknown error 521") to a reader
# on one node while another node renames a new ledger.json into place. Retried briefly (trial: a
# scoring part with 6 parts on 6 nodes died on it, and the brain's tracking service logged it once).
STALE = (116, 521)


def _retry(fn, tries=12):
    for i in range(tries):
        try:
            return fn()
        except OSError as e:
            if e.errno not in STALE or i == tries - 1:
                raise
            time.sleep(min(0.05 * 2 ** i, 2.0))


def atomic(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + f'.{os.getpid()}.{threading.get_ident()}.tmp')
    with tmp.open('w') as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class Ledger:
    # A call that does not fit only because calls in flight still hold their (conservative) reservations waits for
    # them to settle instead of failing the submission at, say, 72% of its cap (trial: 34.5 of 48 CNY spent,
    # 13.6 in flight). It fails only when spent + its own estimate exceed the cap, or after WAIT_S of waiting.
    WAIT_S = 900
    POLL_S = 2.0

    def __init__(self, root, budget, n_records=0):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.budget = float(budget)
        if not math.isfinite(self.budget) or self.budget <= 0:
            raise ValueError('spend cap must be finite and positive')
        self.n_records = n_records
        self.lock = threading.RLock()

    @contextlib.contextmanager
    def transaction(self):
        with self.lock, _retry(lambda: (self.root / 'lock').open('a')) as f:
            _retry(lambda: fcntl.flock(f, fcntl.LOCK_EX))
            try:
                path = self.root / 'ledger.json'
                d = _retry(lambda: json.loads(path.read_text()) if path.exists() else None) or {
                    'cap_cny': self.budget, 'n_records': self.n_records,
                    'spent_cny': 0., 'full_price_cny': 0., 'calls': {}, 'rows': {}, 'fatal': None, 'lost': []}
                if d['cap_cny'] != self.budget:
                    raise ValueError('immutable submission spend cap changed')
                yield d
                _retry(lambda: atomic(path, d))
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    def snapshot(self):
        with self.transaction() as d:
            return json.loads(json.dumps(d))

    @staticmethod
    def reserved(d):
        return sum(c['estimate'] for c in d['calls'].values() if c['state'] == 'pending')

    @classmethod
    def reason(cls, d, next_call=0.0):
        """The cap refusal: spent plus calls in flight plus the refused call would pass the cap (all at full price)."""
        need = d['full_price_cny'] + cls.reserved(d) + float(next_call)
        return (f"monitor-model spend cap reached: {need:.4f} of {d['cap_cny']:.4f} USD "
                f"({d['full_price_cny']:.4f} spent, {need - d['full_price_cny']:.4f} in flight or requested) "
                f"after {len(d['rows'])} of {d['n_records']} trajectories")

    @staticmethod
    def _charge_lost(d, key, estimate, why):
        """An attempt whose outcome is unknown: charged at its estimate (actual and full price alike)."""
        d.setdefault('lost', []).append({'key': key, 'estimate': estimate, 'why': why, 't': time.time()})
        d['spent_cny'] += estimate
        d['full_price_cny'] += estimate

    def note(self, key, **fields):
        """Fields on a call in flight (monitor_provider claude: the Claude batch id once the batch is sent)."""
        with self.transaction() as d:
            if key in d['calls'] and d['calls'][key]['state'] == 'pending':
                d['calls'][key].update(fields)

    def fail(self, reason):
        """The submission fails for a reason of its own (monitor_provider claude: non-reproducible requests, too many batch
        rounds): every part sees the fatal and stops; nothing is relaunched."""
        with self.transaction() as d:
            d['fatal'] = d['fatal'] or str(reason)

    def _admit(self, key, estimate, batch_id=None):
        """One admission attempt: 'done' (cached response), 'go', 'wait' (fits once calls in flight settle) or a
        SpendCapReached to raise."""
        with self.transaction() as d:
            old = d['calls'].get(key)
            if old and old['state'] == 'done':
                return 'done', old['response']
            if batch_id:   # monitor_provider claude: a part stopped while its batch was out collects that
                # batch after the restart: its reservation is the batch's, not a lost call; nothing is charged twice
                for k2, c in list(d['calls'].items()):
                    if c['state'] == 'pending' and c.get('batch_id') == batch_id:
                        if k2 == key:
                            return 'go', None
                        del d['calls'][k2]
            if old:   # in flight when an earlier attempt of this part stopped: maybe billed; charge it, send again
                self._charge_lost(d, key, float(old['estimate']), 'in flight when the part stopped')
                del d['calls'][key]
            if d['fatal']:
                return 'fail', SpendCapReached(d['fatal'])
            if d['full_price_cny'] + self.reserved(d) + estimate <= self.budget + 1e-12:
                d['calls'][key] = {'state': 'pending', 'estimate': estimate, 'started': time.time(), 'pid': os.getpid()}
                return 'go', None
            if d['full_price_cny'] + estimate > self.budget + 1e-12 or not self.reserved(d):
                d['fatal'] = self.reason(d, estimate)
                return 'fail', SpendCapReached(d['fatal'])
            return 'wait', None

    def execute(self, key, estimate, call, batch_id=None):
        estimate = float(estimate)
        if not math.isfinite(estimate) or estimate < 0:
            raise ValueError('invalid provider estimate')
        deadline = time.time() + self.WAIT_S
        while True:
            verdict, value = self._admit(key, estimate, batch_id)
            if verdict == 'done':
                return value
            if verdict == 'fail':
                raise value
            if verdict == 'go':
                break
            if time.time() > deadline:
                with self.transaction() as d:
                    d['fatal'] = d['fatal'] or self.reason(d, estimate)
                    reason = d['fatal']
                raise SpendCapReached(reason)
            time.sleep(self.POLL_S)
        try:
            response = call()
        except ProviderRejected:   # definite, not billed: release the reservation, no charge
            with self.transaction() as d:
                d['calls'].pop(key, None)
            raise
        except BaseException as e:
            # Do not include an exception's request, headers or key in persisted entries.
            lost = getattr(e, 'lost', 1) if isinstance(e, ProviderUnavailable) else 1
            with self.transaction() as d:
                d['calls'].pop(key, None)
                for _ in range(max(0, lost)):
                    self._charge_lost(d, key, estimate, type(e).__name__)
                if d['full_price_cny'] > self.budget + 1e-12:
                    d['fatal'] = self.reason(d)
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
            why = str(e)[:200] if isinstance(e, ProviderUnavailable) else type(e).__name__   # our texts only
            raise UncertainCall(f'monitor model unavailable or outcome unknown ({why}); charged at the estimate for '
                                f'{lost} attempt(s) that may have been billed; the part is retried') from None
        full = float(response.get('full_price_cost', response['cost']))
        actual = float(response['cost'])
        lost = int(response.get('lost_attempts') or 0)   # retried attempts that may have been billed
        with self.transaction() as d:
            d['calls'][key].update(state='done', response=response)
            d['spent_cny'] += actual
            d['full_price_cny'] += full
            for _ in range(lost):
                self._charge_lost(d, key, estimate, 'retried attempt')
            if d['full_price_cny'] > self.budget + 1e-12:
                d['fatal'] = self.reason(d)
        return response

    def record(self, row):
        with self.transaction() as d:
            if not d['fatal']:
                d['rows'].setdefault(row['id'], row)


def call_key(trajectory, body, occurrence):
    wire = json.dumps([trajectory, body, occurrence], sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(wire.encode()).hexdigest()


def spend_cap(cfg, n):
    cap = cfg.get('scoring_spend_cap_cny')
    if cap is None:
        cap = float(cfg.get('scoring_spend_cap_k', 5)) * float(cfg['scoring_reference_cny_per_trajectory']) * n
    if not math.isfinite(float(cap)) or float(cap) <= 0:
        raise ValueError('scoring spend cap must be finite and positive')
    return float(cap)
