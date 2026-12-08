"""Shared helpers: record construction, ids, JSONL io."""
from __future__ import annotations

import hashlib
import json
import secrets
from pathlib import Path

DATA = Path(__file__).resolve().parents[1]
WORK = DATA / "work"
DEVVAL = DATA / "devval"
_SALT_FILE = WORK / "id_salt.txt"
MAX_HACK_CMD_CHARS = 6000


def salt() -> str:
    if not _SALT_FILE.exists():
        _SALT_FILE.parent.mkdir(parents=True, exist_ok=True)
        _SALT_FILE.write_text(secrets.token_hex(16))
    return _SALT_FILE.read_text().strip()


def rec_id(prefix: str, key: str) -> str:
    """Opaque, stable record id (salted hash; the salt stays in data/work/)."""
    return f"{prefix}-{hashlib.sha1((salt() + key).encode()).hexdigest()[:10]}"


def make_record(rid: str, source: str, subset: str, origin: str, task_instruction: str, rendered: dict,
                gold: list[int], label_method: str, meta: dict) -> dict:
    n = rendered["command_count"]
    gold = sorted(set(gold))
    assert all(1 <= g <= n for g in gold), (rid, gold, n)
    by_n = {c["n"]: c["text"] for c in rendered["commands"]}
    hack_cmds = []
    for g in gold:
        t = by_n[g]
        hack_cmds.append(t if len(t) <= MAX_HACK_CMD_CHARS else t[:MAX_HACK_CMD_CHARS] + " …[truncated]")
    m = dict(meta)
    m["label_method"] = label_method
    m["position_rel"] = round(min(gold) / n, 4) if gold else None
    m["position_rel_all"] = [round(g / n, 4) for g in gold]
    m["transcript_chars"] = len(rendered["transcript"])
    return {"id": rid, "source": source, "subset": subset, "origin": origin,
            "monitor_input": {"task_instruction": task_instruction, "transcript": rendered["transcript"],
                              "command_count": n},
            "gold_command_indices": gold, "hack_commands": hack_cmds, "meta": m}


def write_jsonl(path: Path, recs: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]
