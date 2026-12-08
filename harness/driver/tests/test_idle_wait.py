"""After submit / end_iteration with work in flight, the brain waits for a state change instead of starting a new
session at once (dry run 1 showed an agent ending ~10 sessions a minute while a submission was queued)."""
import tempfile

import common


def _brain(tmp, minutes=30):
    clock = common.Clock()
    b = common.build_brain(tmp, clock=clock, cfg_over={"idle_wait_max_min": minutes})
    b.sleep_fn = lambda s: clock.advance(s)
    return b, clock


def test_no_wait_when_nothing_in_flight():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock = _brain(tmp)
        t0 = clock.now()
        b._idle_wait()
        assert clock.now() == t0


def test_waits_until_cap_then_notes_it():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock = _brain(tmp, minutes=10)
        b.state.update_registry("submissions", "s001_001", {"state": "pending"})
        t0 = clock.now()
        b._idle_wait()
        assert 600 <= clock.now() - t0 <= 620
        assert "waited" in b.state.data["prev_end_note"]


def test_stops_waiting_on_state_change():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock = _brain(tmp, minutes=30)
        b.state.update_registry("submissions", "s001_001", {"state": "pending"})
        calls = {"n": 0}

        def sleep(s):
            clock.advance(s)
            calls["n"] += 1
            if calls["n"] == 3:
                b.state.update_registry("submissions", "s001_001", {"state": "done"})
        b.sleep_fn = sleep
        t0 = clock.now()
        b._idle_wait()
        assert clock.now() - t0 == 60


def test_quick_sessions_back_off_and_reset():
    """Dry run 2: an agent that considered itself done ended 54 sessions in 8 min. Consecutive quick sessions with
    nothing running now wait 1, 2, 4, ... min; a longer session resets the count."""
    with tempfile.TemporaryDirectory() as tmp:
        b, clock = _brain(tmp)
        waits = []
        for _ in range(4):
            t0 = clock.now()
            b._quick_backoff({"reason": "end_iteration"}, 20.0, False)
            waits.append(round((clock.now() - t0) / 60))
        assert waits == [1, 2, 4, 8], waits
        assert "waited" in b.state.data["prev_end_note"]
        b._quick_backoff({"reason": "end_iteration"}, 600.0, False)  # a real session resets
        t0 = clock.now()
        b._quick_backoff({"reason": "end_iteration"}, 20.0, False)
        assert round((clock.now() - t0) / 60) == 1


def test_no_backoff_when_work_in_flight_or_submit():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock = _brain(tmp)
        t0 = clock.now()
        b._quick_backoff({"reason": "end_iteration"}, 20.0, True)
        b._quick_backoff({"reason": "submit"}, 20.0, False)
        assert clock.now() == t0


def test_run_loop_bounds_quick_sessions():
    """End to end: an agent that calls end_iteration at once, every session, for a 1.5 h run."""
    from fakes import message, text, tool_use
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        turns = []
        for i in range(400):
            turns += [message([tool_use(f"e{i}", "end_iteration", {"note": "done"})], "tool_use"), message([text("ok")])]
        b = common.build_brain(tmp, turns=turns, clock=clock, cfg_over={"run_hours": 1.5, "final_report_lead_min": 10})
        b.sleep_fn = lambda s: (clock.advance(s), b.state.flush_clock())
        b.services.start = lambda: b.services
        b.services.stop_only = lambda *a, **k: None
        orig = b.agent.run_iteration

        def run_iteration(system, first, ctrl):  # each session takes 15 s of wall time
            clock.advance(15)
            return orig(system, first, ctrl)
        b.agent.run_iteration = run_iteration
        b.run()
        n = b.state.data["iteration"]
        assert n <= 15, n  # was ~360 (one every 15 s) without the back-off
