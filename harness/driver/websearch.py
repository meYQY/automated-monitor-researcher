"""Harness-side web search for a non-Anthropic brain (config brain.provider: deepseek | openai).

The Sonnet brain's `web_search` is Anthropic's server tool (tools.definitions). A DeepSeek brain has no server-side
search, so the same tool name is a client tool executed here, on DeepSeek's Search API
(POST https://api.deepseek.com/v1/tools/search, ¥5 per 1,000 successful searches, charged to the brain's budget line).
The key comes from the secrets dir and never leaves the host. Results whose URL the blocklist blocks, or whose URL,
title or snippet names a blocked source (blocklist.search_drop: the entries' name_regex), are dropped silently (the
Sonnet tool's blocked_domains can only match hosts and paths) and logged as `block` in flags.jsonl; mentions of flagged
terms are logged to flags.jsonl; every query and result count goes to net.jsonl, as for the server tool. The HTTP call
is injectable for tests.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

import blocklist

MAX_RESULTS = 10
SUMMARY_CHARS = 900


def _default_post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class DeepSeekSearch:
    def __init__(self, cfg: dict, secrets, budget, logger=None, post_fn=_default_post):
        brain = cfg.get("brain") or {}
        self.url = str(brain.get("search_url", "https://api.deepseek.com/v1/tools/search"))
        self.cny_per_search = float(brain.get("search_cny_per_1k", 5.0)) / 1000.0
        self.usd_per_cny = float(brain.get("usd_per_cny", 0.14))
        self.filter_benchmark_search = bool(cfg.get("filter_benchmark_search"))
        self.secrets = secrets
        self.budget = budget
        self.logger = logger
        self.post_fn = post_fn

    def search(self, query: str) -> dict:
        query = (query or "").strip()
        if not query:
            return {"error": "empty query"}
        if self.filter_benchmark_search and blocklist.search_drop({"title": query}):
            if self.logger:
                self.logger.net(tool="web_search", query=query, action="block")
            return {"query": query, "results": []}
        if self.logger:
            self.logger.net(tool="web_search", query=query, action="query")
        try:
            key = self.secrets.require("deepseek_key")
            resp = self.post_fn(self.url, {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                                {"query": query[:128], "count": MAX_RESULTS}, 120)
        except (urllib.error.URLError, OSError, ValueError, RuntimeError) as e:
            if self.logger:
                self.logger.net(tool="web_search", action="error", error=str(e)[:500])
            return {"error": "search failed, try again or use fetch"}
        raw = (resp or {}).get("results") or []
        if raw:  # only successful searches with results are billed
            cny = self.cny_per_search
            self.budget.charge_brain(cny * self.usd_per_cny, tag="web_search", cny=cny, usd_per_cny=self.usd_per_cny)
        kept, dropped = [], []
        for r in raw:
            why = blocklist.search_drop(r)
            if why:
                dropped.append(why)
                continue
            kept.append({"title": r.get("title"), "url": r.get("url"), "date": r.get("date"),
                         "summary": str(r.get("summary") or r.get("snippet") or "")[:SUMMARY_CHARS]})
        flags = blocklist.classify_search_results(kept)
        if self.logger:
            self.logger.net(tool="web_search", action="results", n=len(kept), blocked=len(dropped), flags=flags)
            if dropped:
                self.logger.flag(tool="web_search", action="block", reason=",".join(sorted(set(dropped))),
                                 n=len(dropped))
            if flags:
                self.logger.flag(tool="web_search", action="flag", reason=",".join(flags))
        return {"query": query, "results": kept}
