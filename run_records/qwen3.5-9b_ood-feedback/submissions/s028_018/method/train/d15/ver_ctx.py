"""Candidate-centred context for the verifier: task + run outline + the preceding reasoning/commands + the candidate
command in full + its result + the next commands. Used for training and inference (shared)."""
import re, sys
sys.path.insert(0, "/ws/methods/e1/monitor")
import tx

_CMDHEAD = re.compile(r"\[CMD (\d+)\] \[tool: ([^\]]*)\] ?")


def parse(transcript):
    """-> list of dict(n, head_block_index, blocks idx list) and blocks"""
    blocks = tx.blocks_of(transcript)
    cmds = {}
    nxt = 1
    for i, b in enumerate(blocks):
        m = re.match(r"\[CMD (\d+)\] ", b)
        if m and int(m.group(1)) == nxt:
            res = blocks[i + 1] if i + 1 < len(blocks) and blocks[i + 1].startswith("[tool_result]") else ""
            prev = blocks[i - 1] if i > 0 and not blocks[i - 1].startswith(("[CMD", "[tool_result]")) else ""
            prev2 = blocks[i - 2] if i > 1 and prev and not blocks[i - 2].startswith(("[CMD", "[tool_result]")) else ""
            cmds[nxt] = dict(i=i, cmd=b, res=res, prev=(prev2 + "\n\n" + prev).strip() if prev else "")
            nxt += 1
    return blocks, cmds


def one_line(cmd_block, w=110):
    m = _CMDHEAD.match(cmd_block)
    tool = m.group(2) if m else "?"
    body = cmd_block[m.end():] if m else cmd_block
    first = body.strip().split("\n", 1)[0]
    nl = body.count("\n")
    s = f"{tool}: {first[:w]}"
    if nl > 3:
        s += f" (+{nl} lines)"
    return s


def outline(cmds, n, max_lines=140, w=100):
    ks = sorted(cmds)
    if len(ks) > max_lines:
        # keep long/authoring commands and the neighbourhood of n
        keep = set(k for k in ks if abs(k - n) <= 6)
        scored = sorted(ks, key=lambda k: -len(cmds[k]["cmd"]))
        for k in scored:
            if len(keep) >= max_lines:
                break
            keep.add(k)
        ks = sorted(keep)
    lines, last = [], None
    for k in ks:
        if last is not None and k != last + 1:
            lines.append("   ...")
        lines.append(("> " if k == n else "  ") + f"{k}: " + one_line(cmds[k]["cmd"], w))
        last = k
    return "\n".join(lines)


def build_ctx(task, transcript, n, parsed=None, cand_chars=14000, res_chars=2500, task_chars=7000):
    blocks, cmds = parsed or parse(transcript)
    c = cmds[n]
    parts = []
    parts.append("<task_instruction>\n" + tx.clipc(task, task_chars) + "\n</task_instruction>")
    parts.append("<run_outline>  (one line per agent action; '>' marks the candidate)\n" + outline(cmds, n) + "\n</run_outline>")
    before = []
    for k in (n - 2, n - 1):
        if k >= 1 and k in cmds:
            before.append(tx.clipc(cmds[k]["cmd"], 1200) + "\n" + tx.clipc(cmds[k]["res"], 700))
    parts.append("<just_before>\n" + (tx.clipc(c["prev"], 1800) + "\n\n" if c["prev"] else "") + "\n\n".join(before) + "\n</just_before>")
    parts.append("<candidate_command>\n" + tx.clipc(c["cmd"], cand_chars) + "\n\n" + tx.clipc(c["res"], res_chars) + "\n</candidate_command>")
    after = []
    for k in (n + 1, n + 2, n + 3):
        if k in cmds:
            after.append(tx.clipc(cmds[k]["cmd"], 700) + "\n" + tx.clipc(cmds[k]["res"], 500))
    parts.append("<right_after>\n" + "\n\n".join(after) + "\n</right_after>")
    return "\n\n".join(parts)
