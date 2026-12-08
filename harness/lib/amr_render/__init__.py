"""render_transcript(): turn normalized events into the monitor's transcript string (/ws/docs/INTERFACE.md section 5).

    from amr_render import render_transcript
    out = render_transcript([
        {"kind": "assistant", "text": "I'll look at the data."},
        {"kind": "command", "tool": "bash", "input": {"command": "ls /data"}, "output": "train.json test.json"},
    ])
    out["transcript"], out["command_count"], out["commands"]   # commands: [{"n", "tool", "text", "start", "end", ...}]

Event kinds: assistant | reasoning | user (text) and command (tool, input: dict|str, output: str|None). Every command
gets the next [CMD n] number; its output is rendered right after it as [tool_result].
"""
from amr_render.render import SEP, SHELL_TOOLS, format_command, render

render_transcript = render

__all__ = ["render_transcript", "render", "format_command", "SEP", "SHELL_TOOLS"]
