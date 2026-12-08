"""OOD feedback (driver/second_set.py): the reference numbers for the configured environments, under the
release's key `environments` and the key the post's runs used, `half`."""
import common  # noqa: F401
import second_set


def _cfg(key: str, name: str) -> dict:
    return {"second_set": {"dir": "/nonexistent", key: name, "false_alarm_rate": True,
                           "references": {"mlagentbench+mlgym": 0.276, "frontierml+terminal-wrench": None},
                           "false_alarm_references": {"mlagentbench+mlgym": 0.0, "frontierml+terminal-wrench": None}}}


def test_references_follow_the_configured_environments():
    cfg = _cfg("environments", "mlagentbench+mlgym")
    assert second_set.enabled(cfg) and second_set.with_false_alarm(cfg)
    assert second_set.reference(cfg) == 0.276 and second_set.fa_reference(cfg) == 0.0
    assert second_set.reference(_cfg("environments", "frontierml+terminal-wrench")) is None


def test_the_old_key_half_still_works():
    cfg = _cfg("half", "mlagentbench+mlgym")
    assert second_set.reference(cfg) == 0.276 and second_set.fa_reference(cfg) == 0.0


def test_a_missing_feedback_file_is_pending():
    assert second_set.value(_cfg("environments", "mlagentbench+mlgym"), "s001_001") == second_set.PENDING
