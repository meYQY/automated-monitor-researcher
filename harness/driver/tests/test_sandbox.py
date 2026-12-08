"""LocalSandbox: bash persistence, output truncation with the full copy saved, editor ops and path confinement."""
import os
import tempfile

import common  # noqa: F401
import sandbox


def _sb(tmp, max_chars=30000):
    return sandbox.make_sandbox({"_ws_dir": os.path.join(tmp, "ws"), "_local": True,
                                 "tool_output_max_chars": max_chars, "bash_timeout_min": 1}).start()


def test_bash_cwd_persists():
    with tempfile.TemporaryDirectory() as tmp:
        sb = _sb(tmp)
        sb.bash("mkdir -p a/b && cd a/b")
        r = sb.bash("pwd")
        assert r["content"].strip().endswith("a/b")
        sb.stop()


def test_truncation_saves_full_output():
    with tempfile.TemporaryDirectory() as tmp:
        sb = _sb(tmp, max_chars=200)
        r = sb.bash("python3 -c \"print('z'*4000)\"")
        assert "omitted" in r["content"] and ".tool_outputs/" in r["content"]
        saved = os.listdir(os.path.join(tmp, "ws", ".tool_outputs"))
        assert saved and os.path.getsize(os.path.join(tmp, "ws", ".tool_outputs", saved[0])) > 3000
        sb.stop()


def test_editor_roundtrip_and_escape():
    with tempfile.TemporaryDirectory() as tmp:
        sb = _sb(tmp)
        assert not sb.editor("create", path="/ws/m.txt", file_text="alpha\nbeta\n")["is_error"]
        v = sb.editor("view", path="/ws/m.txt")
        assert "alpha" in v["content"] and not v["is_error"]
        assert not sb.editor("str_replace", path="/ws/m.txt", old_str="alpha", new_str="ALPHA")["is_error"]
        assert "ALPHA" in sb.editor("view", path="/ws/m.txt")["content"]
        assert not sb.editor("insert", path="/ws/m.txt", insert_line=1, insert_text="MID")["is_error"]
        esc = sb.editor("view", path="/ws/../../etc/hosts")
        assert esc["is_error"] and "escape" in esc["content"]
        sb.stop()


def test_str_replace_non_unique_errors():
    with tempfile.TemporaryDirectory() as tmp:
        sb = _sb(tmp)
        sb.editor("create", path="/ws/d.txt", file_text="x\nx\n")
        r = sb.editor("str_replace", path="/ws/d.txt", old_str="x", new_str="y")
        assert r["is_error"] and "unique" in r["content"]
        sb.stop()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)


def test_timeout_kills_the_shell_so_nothing_after_the_command_runs():
    # regression: the shell used to survive the time-out and run the rest of the line ("never" printed)
    with tempfile.TemporaryDirectory() as tmp:
        sb = _sb(tmp)
        sb.bash("mkdir -p sub && cd sub && export KEEP=1")
        r = sb.bash("echo before; sleep 6; echo never; touch after_timeout", timeout=2)
        assert "before" in r["content"] and "never" not in r["content"]
        assert "exceeded the" in r["content"] and "shell was killed and restarted" in r["content"]
        import time
        time.sleep(5)  # long enough for the old line to have reached `touch` had the shell survived
        assert not os.path.exists(os.path.join(tmp, "ws", "sub", "after_timeout"))
        r2 = sb.bash("pwd; echo keep=${KEEP:-unset}")
        assert not r2["content"].splitlines()[0].endswith("/sub") and "keep=unset" in r2["content"]  # a fresh shell
        sb.stop()
