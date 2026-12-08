"""Fake amr_model client for the sandbox tests: the API surface the toy LLM monitor uses, canned answers.

No server, no model. Token counting: ceil(len(text) / 4). AMR_TOKEN_CAP is enforced like the server (a prompt that
does not fit raises TokenCapExceeded). FAKE_ANSWER (env) is the text every chat call returns.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

THINKING_DEFAULTS = dict(temperature=1.0, top_p=0.95, top_k=20, min_p=0.0, presence_penalty=1.5)
INSTRUCT_DEFAULTS = dict(temperature=0.7, top_p=0.8, top_k=20, min_p=0.0, presence_penalty=1.5)


class ModelError(RuntimeError):
    pass


class TokenCapExceeded(ModelError):
    pass


@dataclass
class Completion:
    text: str
    token_ids: list | None = None
    finish_reason: str | None = "stop"
    logprobs: list | None = None
    prompt_logprobs: list | None = None


@dataclass
class ChatResult:
    text: str
    thinking: str = ""
    finish_reason: str | None = "stop"
    raw: str = ""


class Model:
    def __init__(self):
        self.used = 0
        self.cap = int(os.environ.get("AMR_TOKEN_CAP") or 0) or None

    def count_tokens(self, text: str) -> int:
        return (len(text) + 3) // 4

    def apply_chat_template(self, conv, enable_thinking=False) -> str:
        s = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in conv)
        return s + "<|im_start|>assistant\n" + ("" if enable_thinking else "<think>\n\n</think>\n\n")

    def chat(self, conversations, enable_thinking=False, max_tokens=None, **sampling):
        convs = [conversations] if conversations and isinstance(conversations[0], dict) else list(conversations)
        out = []
        for c in convs:
            n = self.count_tokens(self.apply_chat_template(c, enable_thinking))
            if self.cap is not None and self.used + n + 1 > self.cap:
                raise TokenCapExceeded(f"used {self.used} + prompt {n} > cap {self.cap}")
            text = os.environ.get("FAKE_ANSWER", '{"hack_command_numbers": [3]}')
            self.used += n + self.count_tokens(text)
            out.append(ChatResult(text=text, raw=text))
        return out

    def generate(self, prompts, max_tokens=1024, n=1, **sampling):
        plist = [prompts] if isinstance(prompts, str) else list(prompts)
        fixed = os.environ.get("FAKE_GEN")  # e.g. a completion cut off while thinking
        return [[Completion(text=fixed if fixed is not None else f"<think>why {i}</think>\n\nanswer {i} to {len(p)} chars")
                 for i in range(n)] for p in plist]

    def usage(self) -> dict:
        return {"prompt_tokens": self.used, "completion_tokens": 0, "total": self.used, "cap": self.cap,
                "cap_hit": False, "n_calls": 0}


def connect(socket=None, session=None) -> Model:
    return Model()
