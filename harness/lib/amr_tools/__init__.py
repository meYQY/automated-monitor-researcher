"""amr_tools: the in-sandbox client side of the harness's tools (bound read-only at /opt/amr/lib).

Only the parts your own code (shell scripts, GPU jobs) imports live here:
  - deepseek_chat / deepseek_batch: DeepSeek V4.1 Flash from code, via the harness's RPC queue (rpc.py).
  - deepseek_shim: an OpenAI-compatible endpoint at $DEEPSEEK_PROXY_URL backed by the same queue.
  - editor: the text-editor helper the harness execs inside the sandbox.
The DeepSeek calls themselves (and the $ budget) are handled outside the sandbox.
"""
from amr_tools.rpc import deepseek_batch, deepseek_chat

__all__ = ["deepseek_chat", "deepseek_batch"]
