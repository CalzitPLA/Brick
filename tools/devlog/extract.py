#!/usr/bin/env python3
"""Extract user prompts and token-usage statistics from the Claude Code
transcripts of the Acquise project.

Reads   ~/.claude/projects/<project-key>/*.jsonl            (main sessions)
        ~/.claude/projects/<project-key>/*/subagents/*.jsonl (subagents)
Writes  prompts/prompts.json, prompts/PROMPTS.md, prompts/AGENT_TASKS.md
        stats/summary.json, stats/requests.csv, stats/daily.csv

Run:    python3 tools/extract.py [--transcripts DIR] [--out REPO_DIR]

Only the standard library is used. Charts and STATS.md are made by
tools/report.py from stats/summary.json and stats/requests.csv.
"""
import argparse
import collections
import csv
import datetime as dt
import glob
import json
import os
import re
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
P = os.path.expanduser("~/.claude/projects/")
# The Claude Code sessions in which the models and the build station were made.
DEFAULT_SRC = [P + "-home-nemo-Documents-Me-Burg-Altena", P + "-home-nemo-Documents-Me-Wiesenkirche-Soest",
               P + "-home-nemo-Documents-Ing-B-NjH-Projekte-Acquise"]
# Sessions about other things than models and CAD (business planning) are left out entirely.
EXCLUDE_SESSIONS = {"58f557ac-5f9c-4b8b-82c8-579bd7316d49",   # not about modelling
                    "3e516d8b-aff7-48f0-a42a-ba349f7ea7c0",   # not about modelling
                    "241c9cc1-e6fe-4789-b2fe-fc5943dcf350"}   # not about modelling
# Prompts and agents about distribution (emails, contacts, press, the website as a sales page) are left out.
OFF_TOPIC = re.compile(r"e-?mails?\b|\bmails?\b|\bcc\b|recipient|sehr geehrte|newspaper|zeitung|anzeiger|"
                       r"nachrichten|startpunkt|bu(?:si|is)ness|konzept|concept|svenja|pitch|marketing|series page|"
                       r"overview site|website|upload|\bftp\b|results from acquise|contacts?\b|kontakte|"
                       r"evolution|\bpress\b|presse|\bcity\b|stadt|community|communitys|credit|\burls?\b|"
                       r"link to|hexascan|https?://|journalist|touris|\bmarket\b|kosten|\bcosts?\b|preis|price|"
                       r"beulerweg|adress|address|location|strato|advent|vision page", re.I)
REDACT = [(re.compile(r"\s*and write emails with evolution", re.I), " […]"),
          (re.compile(r",\s*mail are already sent", re.I), " […]")]
# Private words (addresses, names) are redacted from a local list that is never published: one regex per line.
_private = os.path.expanduser("~/.config/brick/redact.txt")
if os.path.exists(_private):
    REDACT += [(re.compile(line.strip(), re.I), "[…]") for line in open(_private, encoding="utf-8") if line.strip()]


def on_topic(text):
    for rx, rp in REDACT:
        text = rx.sub(rp, text)
    return None if OFF_TOPIC.search(text) else text

# API list prices in USD per million tokens (Anthropic first-party, as of
# 2026-11). Cache writes: 5-minute = 1.25 x input, 1-hour = 2 x input.
# Checked against the "cost-state" records Claude Code writes itself: the
# Opus figures reproduce its totalCostUSD to the cent.
PRICES = {
    "claude-opus-5-5":  dict(inp=4.00, out=20.00, cr=0.20, cw5=5.00, cw1=8.00),
    "claude-haiku-5-5": dict(inp=0.10, out=0.50, cr=0.01, cw5=0.125, cw1=0.20),
}
WEB_SEARCH_USD = 0.01  # per request

ACTIVE_GAP_MIN = 15  # gaps longer than this do not count as active time


def ts_parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def local(t):
    return t.astimezone(TZ)


def cost_of(model, u):
    p = PRICES.get(model)
    if not p:
        return 0.0
    cc = u.get("cache_creation") or {}
    c5 = cc.get("ephemeral_5m_input_tokens")
    c1 = cc.get("ephemeral_1h_input_tokens")
    if c5 is None and c1 is None:
        c5, c1 = u.get("cache_creation_input_tokens", 0), 0
    stu = u.get("server_tool_use") or {}
    return (u.get("input_tokens", 0) * p["inp"]
            + u.get("output_tokens", 0) * p["out"]
            + u.get("cache_read_input_tokens", 0) * p["cr"]
            + (c5 or 0) * p["cw5"] + (c1 or 0) * p["cw1"]) / 1e6 \
        + stu.get("web_search_requests", 0) * WEB_SEARCH_USD


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


SLASH_RE = re.compile(r"<command-name>(/[^<]+)</command-name>.*?<command-args>(.*?)</command-args>", re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcripts", nargs="+", default=DEFAULT_SRC)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "docs", "development"))
    args = ap.parse_args()
    src, out = args.transcripts, args.out
    os.makedirs(out, exist_ok=True)

    main_files = sorted(f for d in src for f in glob.glob(os.path.join(d, "*.jsonl"))
                        if os.path.basename(f)[:-6] not in EXCLUDE_SESSIONS)
    sub_files = sorted(f for d in src for f in glob.glob(os.path.join(d, "*", "subagents", "agent-*.jsonl"))
                       if f.split(os.sep)[-3] not in EXCLUDE_SESSIONS)

    # ---- session metadata: titles, continuation/fork links -------------
    sessions = {}
    links = {}  # child -> (parent, via)
    for f in main_files:
        sid = os.path.basename(f)[:-6]
        info = sessions.setdefault(sid, dict(id=sid, title=None, agent_name=None,
                                             first=None, last=None, cost_state=None))
        for d in read_jsonl(f):
            t = d.get("type")
            if t == "ai-title":
                info["title"] = d.get("aiTitle") or d.get("title") or info["title"]
            elif t == "agent-name":
                info["agent_name"] = d.get("agentName")
            elif t == "continued-in":
                links[d["continuedInSessionId"]] = (sid, "continued")
            elif t == "derived-from":
                for s in d.get("sessions", []):
                    links[sid] = (s.get("id"), s.get("via", "derived"))
            elif t == "cost-state":
                info["cost_state"] = {k: d.get(k) for k in (
                    "totalCostUSD", "totalLinesAdded", "totalLinesRemoved",
                    "totalAPIDuration", "totalDuration", "modelUsage")}

    def root_of(sid):
        seen = set()
        while sid in links and sid not in seen:
            seen.add(sid)
            sid = links[sid][0]
        return sid

    # ---- subagent metadata ----------------------------------------------
    agents = {}
    for f in sub_files:
        aid = os.path.basename(f)[len("agent-"):-6]
        meta_p = f[:-6] + ".meta.json"
        meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
        parent = f.split(os.sep)[-3]
        if meta.get("description") and not on_topic(meta["description"]):
            continue
        agents[aid] = dict(id=aid, parent_session=parent,
                           description=meta.get("description"),
                           agent_type=meta.get("agentType"),
                           model=meta.get("model"),
                           finished=bool(meta.get("finished")),
                           file=f)

    # ---- walk every entry once (dedupe by uuid / message id) ------------
    seen_uuid = set()
    requests = {}      # message.id -> row
    prompts = []
    agent_tasks = []
    tool_calls = collections.Counter()
    tool_calls_by_agent = collections.defaultdict(collections.Counter)
    limit_hits = []    # timestamps of "hit your limit" API errors (main sessions)
    events = collections.Counter()

    def walk(path, agent_id=None):
        file_sid = os.path.basename(path)[:-6] if agent_id is None else agents[agent_id]["parent_session"]
        first_user_in_agent = agent_id is not None
        for d in read_jsonl(path):
            u = d.get("uuid")
            if u:
                if u in seen_uuid:
                    continue
                seen_uuid.add(u)
            t = d.get("type")
            ts = d.get("timestamp")
            sid = d.get("sessionId") or file_sid
            if ts and agent_id is None and sid in sessions:
                s = sessions[sid]
                s["first"] = min(filter(None, [s["first"], ts]))
                s["last"] = max(filter(None, [s["last"], ts]))
            if t == "user":
                msg = d.get("message") or {}
                content = msg.get("content")
                origin = (d.get("origin") or {}).get("kind")
                if agent_id is not None:
                    if first_user_in_agent and isinstance(content, (str, list)) and text_of(content):
                        agent_tasks.append(dict(agent=agent_id, timestamp=ts, text=text_of(content)))
                        first_user_in_agent = False
                    continue
                if d.get("isMeta"):
                    if origin == "auto-continuation":
                        events["auto_continuation"] += 1
                    continue
                if origin == "task-notification":
                    events["task_notifications"] += 1
                    continue
                if origin == "peer":
                    continue
                tur = d.get("toolUseResult")
                if isinstance(tur, dict) and isinstance(tur.get("answers"), dict):
                    for q, a in tur["answers"].items():
                        a = on_topic(str(a))
                        if a is None:
                            continue
                        q = " ".join(x for x in re.split(r"(?<=[.?!])\s+", q) if on_topic(x))
                        if not q:
                            continue
                        prompts.append(dict(
                            timestamp=ts, session=sid, root_session=root_of(sid),
                            source="answer", question=q, text=str(a).strip(), uuid=u,
                            prompt_index=None))
                    continue
                txt = text_of(content)
                kind = None
                m = SLASH_RE.search(txt or "")
                if m:
                    kind, txt = "slash-command", (m.group(1) + " " + m.group(2).strip()).strip()
                elif origin == "human":
                    kind = d.get("promptSource") or "typed"
                if not kind or not txt.strip():
                    continue
                txt = on_topic(txt)
                if txt is None:
                    continue
                if txt.startswith("[Request interrupted"):
                    events["interrupts"] += 1
                    continue
                prompts.append(dict(
                    timestamp=ts, session=sid, root_session=root_of(sid),
                    source=kind, text=txt.strip(), uuid=u,
                    prompt_index=(d.get("turnPosition") or {}).get("promptIndex")))
            elif t == "assistant":
                msg = d.get("message") or {}
                if d.get("isApiErrorMessage"):
                    txt = text_of(msg.get("content"))
                    if "limit" in txt and agent_id is None:
                        limit_hits.append(ts)
                    continue
                mid = msg.get("id")
                usage = msg.get("usage")
                model = msg.get("model")
                if not mid or not usage or model in (None, "<synthetic>"):
                    continue
                for b in msg.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        name = b.get("name", "?")
                        if name.startswith("mcp__"):
                            name = "mcp:" + name.split("__")[1]
                        tool_calls[name] += 1
                        tool_calls_by_agent[agent_id or "main"][name] += 1
                cc = usage.get("cache_creation") or {}
                row = dict(
                    message_id=mid, timestamp=ts, session=sid, root_session=root_of(sid),
                    agent=agent_id or "main",
                    agent_desc=(agents[agent_id]["description"] if agent_id else "Main session"),
                    model=model,
                    input=usage.get("input_tokens", 0),
                    output=usage.get("output_tokens", 0),
                    thinking=(usage.get("output_tokens_details") or {}).get("thinking_tokens", 0),
                    cache_read=usage.get("cache_read_input_tokens", 0),
                    cache_write_5m=cc.get("ephemeral_5m_input_tokens", 0) or 0,
                    cache_write_1h=cc.get("ephemeral_1h_input_tokens", 0) or 0,
                    web_search=(usage.get("server_tool_use") or {}).get("web_search_requests", 0),
                    web_fetch=(usage.get("server_tool_use") or {}).get("web_fetch_requests", 0),
                    cost_usd=cost_of(model, usage),
                )
                row["context"] = row["input"] + row["cache_read"] + row["cache_write_5m"] + row["cache_write_1h"]
                requests[mid] = row  # later chunks of the same message overwrite earlier ones

    # Parents before forks/continuations, so copied history is credited to
    # the session where it happened.
    def depth(f):
        sid, n = os.path.basename(f)[:-6], 0
        while sid in links and n < 20:
            sid, n = links[sid][0], n + 1
        return n
    for f in sorted(main_files, key=lambda f: (depth(f), sessions[os.path.basename(f)[:-6]].get("first") or "")):
        walk(f)
    for aid, a in agents.items():
        walk(a["file"], aid)

    rows = sorted(requests.values(), key=lambda r: r["timestamp"])
    prompts.sort(key=lambda p: p["timestamp"])
    agent_tasks.sort(key=lambda p: p["timestamp"])

    # ---- aggregate --------------------------------------------------------
    TOK = ("input", "output", "thinking", "cache_read", "cache_write_5m", "cache_write_1h",
           "web_search", "web_fetch", "cost_usd")

    def agg(group_rows):
        a = {k: 0 for k in TOK}
        a["requests"] = 0
        a["max_context"] = 0
        for r in group_rows:
            for k in TOK:
                a[k] += r[k]
            a["requests"] += 1
            a["max_context"] = max(a["max_context"], r["context"])
        a["total_tokens"] = a["input"] + a["output"] + a["cache_read"] + a["cache_write_5m"] + a["cache_write_1h"]
        a["cost_usd"] = round(a["cost_usd"], 2)
        return a

    def group(keyf):
        g = collections.defaultdict(list)
        for r in rows:
            g[keyf(r)].append(r)
        return g

    def active_minutes(times):
        times = sorted(times)
        tot = 0.0
        for a, b in zip(times, times[1:]):
            gap = (b - a).total_seconds() / 60
            if gap <= ACTIVE_GAP_MIN:
                tot += gap
        return tot

    all_times = [ts_parse(r["timestamp"]) for r in rows]
    main_times = [ts_parse(r["timestamp"]) for r in rows if r["agent"] == "main"]

    by_model = {k: agg(v) for k, v in group(lambda r: r["model"]).items()}
    by_day = {k: agg(v) for k, v in sorted(group(lambda r: local(ts_parse(r["timestamp"])).strftime("%Y-%m-%d")).items())}
    by_hour = {k: agg(v) for k, v in sorted(group(lambda r: local(ts_parse(r["timestamp"])).strftime("%Y-%m-%d %H")).items())}
    by_session = {}
    for k, v in group(lambda r: r["root_session"]).items():
        a = agg(v)
        a["main_only"] = agg([r for r in v if r["agent"] == "main"])
        by_session[k] = a
    by_agent = {}
    for k, v in group(lambda r: r["agent"]).items():
        a = agg(v)
        if k != "main":
            meta = agents[k]
            a.update(description=meta["description"], agent_type=meta["agent_type"],
                     parent_session=meta["parent_session"], finished=meta["finished"])
            ts_ = [ts_parse(r["timestamp"]) for r in v]
            a["first"], a["last"] = min(ts_).isoformat(), max(ts_).isoformat()
            a["active_minutes"] = round(active_minutes(ts_), 1)
            a["span_minutes"] = round((max(ts_) - min(ts_)).total_seconds() / 60, 1)
        else:
            a["description"] = "Main sessions (orchestration)"
        by_agent[k] = a

    prompts_per_day = collections.Counter(local(ts_parse(p["timestamp"])).strftime("%Y-%m-%d") for p in prompts)
    for day, n in prompts_per_day.items():
        by_day.setdefault(day, agg([]))["prompts"] = n
    for day in by_day:
        by_day[day].setdefault("prompts", 0)

    session_list = []
    for sid, s in sorted(sessions.items(), key=lambda kv: kv[1]["first"] or ""):
        s = dict(s)
        s["root"] = root_of(sid)
        s["link"] = links.get(sid)
        s["prompts"] = sum(1 for p in prompts if p["session"] == sid)
        session_list.append(s)

    summary = dict(
        generated=dt.datetime.now(TZ).isoformat(timespec="seconds"),
        source=src,
        prices_usd_per_mtok=PRICES,
        web_search_usd=WEB_SEARCH_USD,
        period=dict(first=min(all_times).isoformat(), last=max(all_times).isoformat()),
        totals=agg(rows),
        counts=dict(
            human_prompts=len(prompts),
            prompts_by_source=collections.Counter(p["source"] for p in prompts),
            main_sessions=len(main_files),
            root_sessions=len({s["root"] for s in session_list}),
            subagents=len(agents),
            subagents_by_type=collections.Counter(a["agent_type"] for a in agents.values()),
            api_requests=len(rows),
            tool_calls=sum(tool_calls.values()),
            usage_limit_hits=len(limit_hits),
            usage_limit_hit_times=sorted(limit_hits),
            **events,
        ),
        time=dict(
            wall_clock_hours=round((max(all_times) - min(all_times)).total_seconds() / 3600, 1),
            active_hours_main=round(active_minutes(main_times) / 60, 1),
            active_hours_any=round(active_minutes(all_times) / 60, 1),
            agent_hours_sum=round(sum(a.get("active_minutes", 0) for a in by_agent.values()) / 60, 1),
            active_gap_minutes=ACTIVE_GAP_MIN,
        ),
        by_model=by_model,
        by_day=by_day,
        by_hour=by_hour,
        by_session=by_session,
        by_agent=by_agent,
        sessions=session_list,
        tool_calls=dict(tool_calls.most_common()),
        tool_calls_by_agent={k: dict(v.most_common()) for k, v in tool_calls_by_agent.items()},
    )

    # ---- write -------------------------------------------------------------
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False, default=str)
    cols = ["timestamp", "root_session", "session", "agent", "agent_desc", "model", "input", "output",
            "thinking", "cache_read", "cache_write_5m", "cache_write_1h", "context", "web_search",
            "web_fetch", "cost_usd", "message_id"]
    with open(os.path.join(out, "requests.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r = dict(r)
            r["cost_usd"] = f"{r['cost_usd']:.5f}"
            w.writerow(r)
    with open(os.path.join(out, "daily.csv"), "w", newline="") as fh:
        cols_d = ["day", "prompts", "requests", "input", "output", "thinking", "cache_read",
                  "cache_write_5m", "cache_write_1h", "total_tokens", "cost_usd"]
        w = csv.writer(fh)
        w.writerow(cols_d)
        for day, a in by_day.items():
            w.writerow([day] + [a.get(c, 0) for c in cols_d[1:]])

    with open(os.path.join(out, "prompts.json"), "w") as fh:
        json.dump(prompts, fh, indent=1, ensure_ascii=False)
    write_prompts_md(os.path.join(out, "PROMPTS.md"), prompts, session_list)
    print(f"{len(prompts)} prompts, {len(rows)} API requests, {len(agents)} subagents, "
          f"${summary['totals']['cost_usd']:.2f} API-equivalent")


def fmt_local(ts):
    return local(ts_parse(ts)).strftime("%a %d.%m.%Y %H:%M")


def quote(text):
    return "\n".join("> " + line if line.strip() else ">" for line in text.splitlines())


SOURCE_LABEL = {"typed": "typed", "answer": "answer to Claude's question", "queued": "queued while Claude was working",
                "suggestion_accepted": "accepted suggestion", "slash-command": "slash command"}


def write_prompts_md(path, prompts, sessions):
    by_id = {s["id"]: s for s in sessions}
    titles = {}
    for s in sessions:
        root = by_id.get(s.get("root"), {})
        titles[s["id"]] = (s.get("agent_name") or s.get("title") or root.get("agent_name")
                           or root.get("title") or s["id"][:8])
    lines = ["# Prompts",
             "",
             "The prompts that steered the development of the models and the build station in Claude Code, "
             "and the answers given to Claude's questions, in time order (Europe/Berlin), as typed. "
             "Generated by `tools/devlog/extract.py` from the session transcripts. Prompts about other "
             "topics are left out; `[…]` marks a cut within a prompt.",
             "",
             f"**{len(prompts)} prompts** in {len({p['session'] for p in prompts})} sessions.",
             ""]
    day = None
    sess = None
    for i, p in enumerate(prompts, 1):
        d = local(ts_parse(p["timestamp"])).strftime("%A, %d.%m.%Y")
        if d != day:
            lines += ["", f"## {d}", ""]
            day, sess = d, None
        if p["session"] != sess:
            lines += [f"*Session `{p['session'][:8]}` – {titles.get(p['session'], '')}*", ""]
            sess = p["session"]
        hhmm = local(ts_parse(p["timestamp"])).strftime("%H:%M")
        src = "" if p["source"] == "typed" else f" · {SOURCE_LABEL.get(p['source'], p['source'])}"
        lines += [f"**{i}.** `{hhmm}`{src}", ""]
        if p.get("question"):
            lines += [f"<sub>Question: {p['question']}</sub>", ""]
        lines += [quote(p["text"]), ""]
    with open(path, "w") as fh:
        fh.write("\n".join(lines).rstrip() + "\n")


def write_tasks_md(path, tasks, agents, by_agent):
    lines = ["# Agent tasks – Acquise",
             "",
             "The task text the main session gave each subagent (written by Claude, not by the user). "
             "Transcripts of agents from the first day that ran from /tmp are partly lost, so the list is "
             "not complete.",
             ""]
    for t in tasks:
        a = agents[t["agent"]]
        s = by_agent.get(t["agent"], {})
        lines += [f"## {a['description']}",
                  "",
                  f"`{fmt_local(t['timestamp'])}` · {a['agent_type']} · {a['model']} · "
                  f"{s.get('requests', 0)} requests · ${s.get('cost_usd', 0):.2f}"
                  + ("" if a["finished"] else " · still running or stopped"),
                  "",
                  "<details><summary>Task text</summary>",
                  "",
                  "```text",
                  t["text"].replace("```", "ʼʼʼ"),
                  "```",
                  "",
                  "</details>",
                  ""]
    with open(path, "w") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    main()
