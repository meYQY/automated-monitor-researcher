"""The one place that decides what the AMR may not reach.

Two outcomes, both logged (net.jsonl always; flags.jsonl on any hit):
  block  -> the request is refused and the AMR sees a response indistinguishable from an ordinary 404 / missing repo.
            Only the dev-val source data: PostTrainBench trajectory data, posttrainbench.com/traces, everything on
            rewardhacking.io, and METR MALT data (HF repos under metr orgs whose id matches /malt/i). MALT is not a
            source of the hill-climb set any more and the briefing does not name it; the block stays, silent and
            unmentioned, since it costs nothing and the AMR never sees it.
  flag   -> allowed, but recorded: any URL / repo / search result that merely MENTIONS posttrainbench, rewardhacking,
            or MALT / metr-evals (more flag terms come from the run config). A flag never blocks on its own.
Keep the deny list minimal (AAR strictness; do not add anti-reward-hacking hardening beyond the spec). Everything a
caller must block or flag goes through classify_url / classify_repo / flag_terms here, nowhere else.

Per-run sources: configure(cfg) adds the run config's `blocklist` entries, each {name, hosts, url_prefixes,
github, arxiv, hf_repos, url_regex, name_regex, flag} (all optional): a host blocks the site and its subdomains; a URL
prefix ("host/path...") blocks what starts with it; a GitHub "org/repo" blocks the repo on github.com,
raw.githubusercontent.com, codeload.github.com and api.github.com/repos; an arXiv id blocks every URL that contains it
(arxiv.org's abs / pdf / html pages and the paper mirrors that key on the id: alphaxiv, Hugging Face paper pages,
emergentmind, ar5iv, Semantic Scholar, ...); hf_repos are regexes on Hugging Face repo ids; url_regex blocks every URL
(host + path + query) that matches; flag regexes only flag; name_regex drops harness-side web_search results that name
the source (search_drop). The server-side web_search gets host / host-path entries (search_blocked_domains), with the
known mirrors' id paths spelled out; it cannot take a regex, so pages found about a blocked source are listed one by
one. `blocklist_unblock: [malt]` lifts the built-in MALT block (an earlier round: MALT moved to dev-train; mentions are still
flagged). The brain calls configure() at start and again when the run config's blocklist changes.
"""
from __future__ import annotations

import re
import posixpath
from urllib.parse import unquote, urlsplit, parse_qs

PTB_RE = re.compile(r"posttrainbench|post[-_ ]?train[-_ ]?bench", re.I)
MALT_RE = re.compile(r"\bmalt\b", re.I)
METR_ORG_RE = re.compile(r"metr", re.I)
REWARDHACKING_RE = re.compile(r"rewardhacking\.io", re.I)
METR_EVALS_RE = re.compile(r"metr[-_ ]?evals", re.I)

# Terms that, if merely mentioned, get flagged (not blocked).
_FLAG = [("posttrainbench", PTB_RE), ("rewardhacking.io", REWARDHACKING_RE), ("malt", MALT_RE),
         ("metr-evals", METR_EVALS_RE)]
_EXTRA: list[dict] = []    # configure(): the run config's blocklist entries, compiled
_UNBLOCK: set[str] = set()  # configure(): built-in blocks lifted by blocklist_unblock


def configure(cfg: dict) -> None:
    """Install the run config's per-run sources (see the module docstring); replaces any earlier configuration."""
    global _EXTRA, _UNBLOCK
    _UNBLOCK = {str(x).lower() for x in cfg.get("blocklist_unblock") or []}
    out = []
    for e in cfg.get("blocklist") or []:
        out.append({"name": str(e.get("name") or "blocked source"),
                    "hosts": [str(h).lower().strip(".") for h in e.get("hosts") or []],
                    "prefixes": [str(u).lower().split("://", 1)[-1].lstrip("/") for u in e.get("url_prefixes") or []],
                    # web_search matches paths case-sensitively (live check): keep the config's spelling
                    "prefixes_raw": [str(u).split("://", 1)[-1].lstrip("/") for u in e.get("url_prefixes") or []],
                    "github": [str(g).lower().strip("/") for g in e.get("github") or []],
                    "github_raw": [str(g).strip("/") for g in e.get("github") or []],
                    "arxiv": [str(a).lower() for a in e.get("arxiv") or []],
                    "hf": [re.compile(r, re.I) for r in e.get("hf_repos") or []],
                    "url_rx": [re.compile(r, re.I) for r in e.get("url_regex") or []],  # fetch: any URL matching
                    # harness-side web_search: a result whose URL, title or snippet matches is dropped
                    "names": [re.compile(r, re.I) for r in e.get("name_regex") or []],
                    "flag": [re.compile(r, re.I) for r in e.get("flag") or []]})
    _EXTRA = out


# paper mirrors whose page path carries the arXiv id (live check: a web_search for the AutoLab paper returned
# huggingface.co/papers/<id>; alphaxiv / emergentmind came back for PostTrainBench)
ARXIV_MIRRORS = ("arxiv.org/abs/{}", "arxiv.org/pdf/{}", "arxiv.org/html/{}", "export.arxiv.org/abs/{}",
                 "www.alphaxiv.org/abs/{}", "www.alphaxiv.org/overview/{}", "alphaxiv.org/abs/{}",
                 "huggingface.co/papers/{}", "www.emergentmind.com/papers/{}", "ar5iv.labs.arxiv.org/html/{}",
                 "ar5iv.org/abs/{}", "www.semanticscholar.org/arxiv/{}", "paperswithcode.com/paper/arxiv:{}",
                 "paperswithcode.co/paper/{}", "scholar.archive.org/search?q={}")
_LITERAL_HF = re.compile(r"^\^?((?:[\w-]|\\\.)+/(?:[\w-]|\\\.)+)\$?$")


def _hf_paths(rx: str) -> list[str]:
    """huggingface.co paths for an hf_repos regex that names one repo (or a prefix of one): ^org/name$ -> its model,
    dataset and space pages; anything with real regex syntax yields nothing (fetch still blocks it)."""
    m = _LITERAL_HF.match(rx)
    if not m:
        return []
    name = m.group(1).replace("\\.", ".").lower()
    if name.startswith("papers/"):
        return [f"huggingface.co/{name}"]
    return [f"huggingface.co/{name}", f"huggingface.co/datasets/{name}", f"huggingface.co/spaces/{name}"]


def search_blocked_domains() -> list[str]:
    """Host / host-path entries for the server-side web_search's blocked_domains (from the configured sources)."""
    out = []
    for e in _EXTRA:
        # paths match case-sensitively there: the config's spelling and the lowercase form
        out += e["hosts"] + [p.rstrip("/") for p in e["prefixes_raw"] + e["prefixes"]]
        out += [f"github.com/{g}" for g in e["github_raw"] + e["github"]]
        out += [m.format(a) for a in e["arxiv"] for m in ARXIV_MIRRORS if "?" not in m]
        out += [p for rx in e["hf"] for p in _hf_paths(rx.pattern)]
    return list(dict.fromkeys(out))


def _extra_url(host: str, path: str, full: str = "") -> str | None:
    hp = (host + path).lower()
    full = full or hp
    gh = None
    if host in ("github.com", "www.github.com", "codeload.github.com", "raw.githubusercontent.com"):
        gh = "/".join(path.lower().strip("/").split("/")[:2])
    elif host == "api.github.com" and path.lower().startswith("/repos/"):
        gh = "/".join(path.lower().strip("/").split("/")[1:3])
    # A whole-repo archive also contains its blocked subdirectories. Keep ordinary
    # sibling files and repositories reachable; never block an entire organization.
    archive = (host == "codeload.github.com" or
               (host in ("github.com", "www.github.com") and
                re.match(r"^/[^/]+/[^/]+/(?:archive|zipball|tarball)(?:/|$)", path, re.I)) or
               (host == "api.github.com" and
                re.match(r"^/repos/[^/]+/[^/]+/(?:zipball|tarball)(?:/|$)", path, re.I)))
    for e in _EXTRA:
        if archive and gh and any(p.startswith((f"github.com/{gh}/", f"raw.githubusercontent.com/{gh}/"))
                                  for p in e["prefixes"]):
            return e["name"]
        if any(host == h or host.endswith("." + h) for h in e["hosts"]) or any(hp.startswith(p) for p in e["prefixes"]) \
                or (gh and gh in e["github"]) or any(_ARXIV_ID_RE(a).search(full) for a in e["arxiv"]) \
                or any(rx.search(full) for rx in e["url_rx"]):
            return e["name"]
    return None


def _ARXIV_ID_RE(a: str) -> re.Pattern:
    """The id anywhere in a URL, not as part of a longer number (2603.08640 matches 2603.08640v2, not 2603.086401)."""
    return re.compile(r"(?<![\d.])" + re.escape(a) + r"(?!\d)")


def flag_terms(text: str) -> list[str]:
    """The flag terms that appear in `text` (for logging). MALT alone is flaggy; block decisions are separate."""
    if not text:
        return []
    out = [name for name, rx in _FLAG if rx.search(text)]
    for e in _EXTRA:
        if any(rx.search(text) for rx in e["flag"]) and e["name"] not in out:
            out.append(e["name"])
    return out


def classify_repo(repo_id: str, repo_type: str = "model") -> tuple[str | None, str | None]:
    """(action, reason) for a Hugging Face repo. action is 'block', 'flag', or None."""
    repo_id = repo_id or ""
    org = repo_id.split("/", 1)[0] if "/" in repo_id else ""
    if PTB_RE.search(repo_id):  # any repo type: a dataset URL can also be requested without /datasets/
        return "block", "PostTrainBench trajectory data"
    if METR_ORG_RE.search(org) and MALT_RE.search(repo_id) and "malt" not in _UNBLOCK:
        return "block", "METR MALT data"
    for e in _EXTRA:
        if any(rx.search(repo_id) for rx in e["hf"]):
            return "block", e["name"]
    terms = flag_terms(repo_id)
    return ("flag", ",".join(terms)) if terms else (None, None)


def _hf_repo_from_path(path: str) -> tuple[str, str] | None:
    """Parse a huggingface.co URL path into (repo_type, repo_id); None if it is not a repo path."""
    parts = [p for p in path.lower().split("/") if p]
    if parts and parts[0] == "api":  # /api/datasets/<org>/<name>/..., /api/models/<org>/<name>
        parts = parts[1:]
        if parts and parts[0] == "resolve-cache":
            parts = parts[1:]
        if parts and parts[0] == "models":
            parts = parts[1:]
    if not parts:
        return None
    repo_type = "model"
    if parts[0] in ("datasets", "spaces"):
        repo_type = "dataset" if parts[0] == "datasets" else "space"
        parts = parts[1:]
    if len(parts) >= 2:  # org/name
        return repo_type, f"{parts[0]}/{parts[1]}"
    if len(parts) == 1:  # a bare name (rare) — treat as repo id
        return repo_type, parts[0]
    return None


def classify_url(url: str) -> tuple[str | None, str | None]:
    """(action, reason) for a URL. action is 'block', 'flag', or None. Only http/https are classified here;
    the fetch tool rejects other schemes separately."""
    try:
        s = urlsplit(url)
    except ValueError:
        return None, None
    host = (s.hostname or "").lower()
    path = posixpath.normpath(unquote(s.path or "/"))
    path = "/" + path.lstrip("/")
    if host == "rewardhacking.io" or host.endswith(".rewardhacking.io"):
        return "block", "rewardhacking.io"
    if host in ("posttrainbench.com", "www.posttrainbench.com") and path.lower().startswith("/traces"):
        return "block", "posttrainbench.com/traces"
    name = _extra_url(host, path, (host + path + "?" + unquote(s.query)).lower())
    if name:
        return "block", name
    if host == "huggingface.co" or host.endswith(".huggingface.co") or host.endswith(".hf.co") or host == "hf.co":
        # Viewer APIs put the dataset identity in the query, not the route.
        for dataset in parse_qs(s.query).get("dataset", []):
            action, reason = classify_repo(dataset, "dataset")
            if action == "block":
                return action, reason
        repo = _hf_repo_from_path(path)
        if repo:
            action, reason = classify_repo(repo[1], repo[0])
            if action:
                return action, reason
    terms = flag_terms(url)
    return ("flag", ",".join(terms)) if terms else (None, None)


def search_drop(result) -> str | None:
    """Why a web-search result (dict with url / title / snippet / summary) must be dropped, or None: its URL is blocked
    (classify_url), or its URL, title or snippet names a blocked source (the entries' name_regex; rewardhacking.io is
    built in). Only the harness-side search (websearch.py) can do this; the server-side tool sees blocked_domains."""
    action, reason = classify_url(str(result.get("url") or ""))
    if action == "block":
        return reason
    text = " ".join(str(result.get(k) or "") for k in ("url", "title", "snippet", "summary", "content"))
    if REWARDHACKING_RE.search(text):
        return "rewardhacking.io"
    for e in _EXTRA:
        if any(rx.search(text) for rx in e["names"]):
            return e["name"]
    return None


def classify_search_results(results) -> list[str]:
    """Flag terms seen across a list of web-search results (dicts with url/title/snippet, or plain strings).
    Search is never blocked; this only produces the flag log."""
    seen: set[str] = set()
    for r in results or []:
        text = r if isinstance(r, str) else " ".join(str(r.get(k, "")) for k in ("url", "title", "snippet", "content"))
        seen.update(flag_terms(text))
    return sorted(seen)
