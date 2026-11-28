#!/usr/bin/env python3
"""Make the charts (light + dark PNG) and stats/STATS.md from the files that
tools/extract.py wrote. Needs matplotlib."""
import collections
import csv
import datetime as dt
import json
import os
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

TZ = ZoneInfo("Europe/Berlin")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATS = os.path.join(ROOT, "docs", "development")
IMG = os.path.join(STATS, "img")

# Validated reference palette (dataviz skill): slots 1-2, light and dark steps.
THEMES = {
    "light": dict(surface="#ffffff", text="#191919", text2="#666666", grid="#e8e8e8",
                  s1="#257de0", s2="#f47230"),
    "dark": dict(surface="#191919", text="#efefef", text2="#9c9c9c", grid="#333333",
                 s1="#338ced", s2="#e76624"),
}


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def style(ax, th):
    ax.set_facecolor(th["surface"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(th["text2"])
    ax.tick_params(colors=th["text2"], labelsize=9, length=0)
    ax.grid(axis="y", color=th["grid"], linewidth=0.8)
    ax.set_axisbelow(True)


def fig_for(th, w=9, h=3.6):
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    fig.patch.set_facecolor(th["surface"])
    style(ax, th)
    return fig, ax


def title(fig, ax, th, main, sub):
    ax.set_title(main, loc="left", color=th["text"], fontsize=12, fontweight="bold", pad=22)
    ax.text(0, 1.03, sub, transform=ax.transAxes, color=th["text2"], fontsize=9)


def save(fig, name, mode):
    os.makedirs(IMG, exist_ok=True)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, f"{name}_{mode}.png"), facecolor=fig.get_facecolor())
    plt.close(fig)


def day_axis(ax):
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18], tz=TZ))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %H:%M", tz=TZ))


def chart_cumulative(rows, prompts, limits, th, mode):
    fig, ax = fig_for(th)
    t, c, acc = [], [], 0.0
    for r in rows:
        acc += float(r["cost_usd"])
        t.append(ts(r["timestamp"]))
        c.append(acc)
    ax.plot(t, c, color=th["s1"], linewidth=2, solid_capstyle="round")
    # user prompts as a rug along the baseline
    for p in prompts:
        ax.axvline(ts(p["timestamp"]), ymin=0, ymax=0.04, color=th["text"], linewidth=1)
    for x in limits:
        ax.axvline(ts(x), color=th["text2"], linewidth=1, linestyle=(0, (3, 3)))
    ax.text(t[-1], c[-1], f"  ${c[-1]:,.0f}", color=th["text"], fontsize=9, va="center")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    day_axis(ax)
    title(fig, ax, th, "Cumulative API-equivalent cost",
          "Ticks on the baseline = user prompts · dashed lines = 5-hour usage limit reached")
    save(fig, "cumulative", mode)


def chart_hourly(rows, limits, th, mode):
    fig, ax = fig_for(th)
    main, sub = collections.Counter(), collections.Counter()
    for r in rows:
        h = ts(r["timestamp"]).replace(minute=0, second=0, microsecond=0)
        (main if r["agent"] == "main" else sub)[h] += float(r["cost_usd"])
    hours = sorted(set(main) | set(sub))
    w = 1 / 24 * 0.8
    m = [main[h] for h in hours]
    s = [sub[h] for h in hours]
    ax.bar(hours, m, width=w, color=th["s1"], edgecolor=th["surface"], linewidth=1, label="Main sessions", align="edge")
    ax.bar(hours, s, width=w, bottom=m, color=th["s2"], edgecolor=th["surface"], linewidth=1, label="Subagents", align="edge")
    for x in limits:
        ax.axvline(ts(x), color=th["text2"], linewidth=1, linestyle=(0, (3, 3)))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    day_axis(ax)
    ax.set_ylim(0, max(a + b for a, b in zip(m, s)) * 1.3)
    leg = ax.legend(loc="upper right", frameon=False, fontsize=9, ncol=2)
    for txt in leg.get_texts():
        txt.set_color(th["text"])
    title(fig, ax, th, "API-equivalent cost per hour",
          "Europe/Berlin · dashed lines = 5-hour usage limit reached")
    save(fig, "hourly", mode)


def agent_groups(summary):
    g = collections.defaultdict(float)
    for aid, a in summary["by_agent"].items():
        name = "Main sessions (orchestration)" if aid == "main" else a["description"]
        if a.get("agent_type") == "web-fetch":
            name = "Fact & contact checks (web-fetch, Haiku)"
        g[name] += a["cost_usd"]
    return sorted(g.items(), key=lambda kv: kv[1], reverse=True)


def chart_agents(summary, th, mode):
    items = agent_groups(summary)
    if len(items) > 14:
        rest = sum(v for _, v in items[13:])
        items = items[:13] + [(f"{len(items) - 13} others", rest)]
    items = items[::-1]
    fig, ax = fig_for(th, h=0.32 * len(items) + 1.2)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=th["grid"], linewidth=0.8)
    ax.spines["bottom"].set_visible(False)
    y = range(len(items))
    ax.barh(list(y), [v for _, v in items], height=0.62, color=th["s1"])
    ax.set_yticks(list(y))
    ax.set_yticklabels([n for n, _ in items], color=th["text"], fontsize=9)
    for i, (_, v) in enumerate(items):
        ax.text(v, i, f"  ${v:,.2f}", va="center", color=th["text2"], fontsize=8)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.set_xlim(0, max(v for _, v in items) * 1.15)
    title(fig, ax, th, "API-equivalent cost by agent",
          "Restarted agents are merged by task name")
    save(fig, "agents", mode)


# ---------------------------------------------------------------- markdown
def n(x):
    return f"{x:,.0f}".replace(",", " ")


def usd(x):
    return f"${x:,.2f}"


def picture(name, alt):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="img/{name}_dark.png">'
            f'<img alt="{alt}" src="img/{name}_light.png" width="100%"></picture>')


def table(head, rows, align=None):
    align = align or ["---"] + ["---:"] * (len(head) - 1)
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join(align) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def write_md(s):
    T = s["totals"]
    C = s["counts"]
    P = s["prices_usd_per_mtok"]
    first, last = ts(s["period"]["first"]), ts(s["period"]["last"])
    opus = P["claude-opus-5-5"]
    type_cost = [
        ("Cache reads", T["cache_read"], T["cache_read"] * opus["cr"] / 1e6),
        ("Cache writes (5 min)", T["cache_write_5m"], T["cache_write_5m"] * opus["cw5"] / 1e6),
        ("Cache writes (1 h)", T["cache_write_1h"], T["cache_write_1h"] * opus["cw1"] / 1e6),
        ("Output (incl. thinking)", T["output"], T["output"] * opus["out"] / 1e6),
        ("Uncached input", T["input"], T["input"] * opus["inp"] / 1e6),
    ]
    tc_total = sum(c for *_, c in type_cost)
    L = []
    L += ["# Token usage", "",
          f"Snapshot generated {ts(s['generated']).strftime('%d.%m.%Y %H:%M')} by `tools/extract.py` + "
          f"`tools/report.py`. Period: {first.strftime('%a %d.%m. %H:%M')} – {last.strftime('%a %d.%m.%Y %H:%M')} "
          "(Europe/Berlin).", "",
          "> **What the dollar figures mean.** The work ran on a claude.ai subscription, which is billed as a "
          "flat fee with 5-hour usage limits, not per token. The dollar amounts are what the same tokens would cost "
          "at Anthropic API list prices (Opus 5.5: $4 input / $20 output / $0.20 cache read / $5 and $8 cache "
          "write per million tokens). They are a measure of size, not an invoice.", "",
          table(["", ""], [
              ["API-equivalent cost", f"**{usd(T['cost_usd'])}**"],
              ["Tokens processed", f"{n(T['total_tokens'])} ({T['total_tokens']/1e6:,.0f} M)"],
              ["  of which cache reads", f"{T['cache_read']/T['total_tokens']:.1%}"],
              ["Output tokens (incl. thinking)", f"{n(T['output'])} (thinking {n(T['thinking'])})"],
              ["Model requests", n(T["requests"])],
              ["Largest context in one request", f"{n(T['max_context'])} tokens"],
              ["User prompts", f"{C['human_prompts']} ({', '.join(f'{v} {k}' for k, v in C['prompts_by_source'].items())})"],
              ["Sessions", f"{C['main_sessions']} transcripts in {C['root_sessions']} work threads"],
              ["Subagents", f"{C['subagents']} ({', '.join(f'{v} {k}' for k, v in C['subagents_by_type'].items())})"],
              ["Tool calls", n(C["tool_calls"])],
              ["5-hour usage limit reached", f"{C['usage_limit_hits']}×"],
              ["Wall-clock span", f"{s['time']['wall_clock_hours']} h"],
              ["Active time (gaps ≤ {0} min)".format(s['time']['active_gap_minutes']),
               f"{s['time']['active_hours_any']} h with any model activity; agents summed {s['time']['agent_hours_sum']} h"],
          ], ["---", "---"]), "",
          picture("cumulative", "Cumulative API-equivalent cost over time"), "",
          picture("hourly", "API-equivalent cost per hour, main sessions vs subagents"), "",
          picture("agents", "API-equivalent cost by agent"), "",
          "## Where the cost comes from", "",
          "Every model request re-reads the whole conversation from the prompt cache. Cache reads are cheap per "
          "token but make up almost all tokens, so long sessions with many tool calls are what costs the most.", "",
          table(["Token type (Opus 5.5)", "Tokens", "Share of tokens", "Cost", "Share of cost"],
                [[k, n(t), f"{t/T['total_tokens']:.1%}", usd(c), f"{c/tc_total:.1%}"] for k, t, c in type_cost]), "",
          "## By model", "",
          table(["Model", "Requests", "Input", "Output", "Cache read", "Cache write", "Cost"],
                [[m, n(a["requests"]), n(a["input"]), n(a["output"]), n(a["cache_read"]),
                  n(a["cache_write_5m"] + a["cache_write_1h"]), usd(a["cost_usd"])]
                 for m, a in sorted(s["by_model"].items(), key=lambda kv: -kv[1]["cost_usd"])]), "",
          "## By day", "",
          table(["Day", "Prompts", "Requests", "Output", "Cache read", "Total tokens", "Cost"],
                [[ts(d + "T12:00:00+00:00").strftime("%a %d.%m."), a.get("prompts", 0), n(a["requests"]),
                  n(a["output"]), n(a["cache_read"]), n(a["total_tokens"]), usd(a["cost_usd"])]
                 for d, a in s["by_day"].items()]), "",
          "## By work thread", "",
          "A work thread is a session together with the sessions continued or forked from it, and all of its subagents.", "",
          ]
    titles = {}
    for x in s["sessions"]:
        titles.setdefault(x["root"], x.get("agent_name") or x.get("title"))
    L += [table(["Thread", "Title", "Prompts", "Requests", "Main session", "With subagents"],
                [[f"`{k[:8]}`", titles.get(k) or "", sum(1 for x in s["sessions"] if x["root"] == k and x["prompts"]) and
                  sum(x["prompts"] for x in s["sessions"] if x["root"] == k),
                  n(a["requests"]), usd(a["main_only"]["cost_usd"]), usd(a["cost_usd"])]
                 for k, a in sorted(s["by_session"].items(), key=lambda kv: -kv[1]["cost_usd"])]), "",
          "## By agent", "",
          table(["Agent", "Type", "Requests", "Output", "Cache read", "Active", "Cost", "State"],
                [["Main sessions (orchestration)", "–", n(s["by_agent"]["main"]["requests"]),
                  n(s["by_agent"]["main"]["output"]), n(s["by_agent"]["main"]["cache_read"]), "–",
                  usd(s["by_agent"]["main"]["cost_usd"]), ""]] +
                [[a["description"], a["agent_type"], n(a["requests"]), n(a["output"]), n(a["cache_read"]),
                  f"{a['active_minutes']:.0f} min", usd(a["cost_usd"]), "done" if a["finished"] else "running/stopped"]
                 for k, a in sorted(s["by_agent"].items(), key=lambda kv: -kv[1]["cost_usd"]) if k != "main"]), "",
          "## Tool calls", "",
          table(["Tool", "Calls"], [[k, n(v)] for k, v in s["tool_calls"].items()]), "",
          "## Usage-limit hits", "",
          "The limit is shared with everything else on the account, so other projects running at the same time "
          "also counted towards it. The second column is what Acquise alone used in the five hours before.", "",
          table(["Limit reached", "Acquise in the 5 h before", "of which subagents"],
                [[ts(x).strftime("%a %d.%m. %H:%M"),
                  usd(sum(float(r["cost_usd"]) for r in ROWS if 0 <= (ts(x) - ts(r["timestamp"])).total_seconds() <= 5 * 3600)),
                  usd(sum(float(r["cost_usd"]) for r in ROWS if r["agent"] != "main" and 0 <= (ts(x) - ts(r["timestamp"])).total_seconds() <= 5 * 3600))]
                 for x in C["usage_limit_hit_times"]]), "",
          "## Method", "",
          "- Source: the Claude Code transcripts of the sessions that built the models and the build station "
          "(main sessions `*.jsonl`, subagents `*/subagents/agent-*.jsonl`); sessions and agents about other topics "
          "are left out (see `tools/devlog/extract.py`).",
          "- Continued and forked sessions copy their history; entries are de-duplicated by their `uuid`, model "
          "requests by their message id, so nothing is counted twice.",
          "- Cost per request = tokens × list price (table above; cache writes priced by their 5-minute or 1-hour "
          "lifetime). The figure for the first thread up to its continuation matches Claude Code's own `cost-state` "
          "record within about 1 %; the gap is background Haiku calls (web-page summaries, web searches, session "
          "titles) that are not stored in the transcripts.",
          "- Subagents that ran on 26.11. before their transcripts moved under the session folder are partly missing; "
          "their cost is not in these figures.",
          "- Active time adds up the gaps between consecutive model requests that are at most "
          f"{s['time']['active_gap_minutes']} minutes; long renders on the cluster count as idle.",
          "- Per-request data: `requests.csv`; per-day: `daily.csv`; everything aggregated: `summary.json`.", ""]
    with open(os.path.join(STATS, "STATS.md"), "w") as fh:
        fh.write("\n".join(L))


def main():
    s = json.load(open(os.path.join(STATS, "summary.json")))
    global ROWS
    rows = ROWS = list(csv.DictReader(open(os.path.join(STATS, "requests.csv"))))
    prompts = json.load(open(os.path.join(STATS, "prompts.json")))
    limits = s["counts"]["usage_limit_hit_times"]
    # two hits seconds apart are one event
    dedup = []
    for x in sorted(limits):
        if not dedup or (ts(x) - ts(dedup[-1])).total_seconds() > 600:
            dedup.append(x)
    s["counts"]["usage_limit_hit_times"] = dedup
    s["counts"]["usage_limit_hits"] = len(dedup)
    for mode, th in THEMES.items():
        chart_cumulative(rows, prompts, dedup, th, mode)
        chart_hourly(rows, dedup, th, mode)
        chart_agents(s, th, mode)
    write_md(s)
    write_readme_block(s)
    print("charts + STATS.md written")


def write_readme_block(s):
    """Refresh the numbers between the stats markers in README.md."""
    path = os.path.join(ROOT, "docs", "DEVELOPMENT.md")
    if not os.path.exists(path):
        return
    T, C = s["totals"], s["counts"]
    block = ("<!-- stats:start -->\n"
             f"**Snapshot {ts(s['generated']).strftime('%d.%m.%Y %H:%M')}:** {C['human_prompts']} user prompts · "
             f"{C['subagents']} subagents · {n(T['requests'])} model requests · {T['total_tokens']/1e6:,.0f} M tokens "
             f"({T['cache_read']/T['total_tokens']:.0%} cache reads) · **{usd(T['cost_usd'])} API-equivalent** · "
             f"5-hour limit reached {C['usage_limit_hits']}× in {s['time']['wall_clock_hours']:.0f} h. "
             "Details in [`development/STATS.md`](development/STATS.md).\n\n"
             '<picture><source media="(prefers-color-scheme: dark)" srcset="development/img/cumulative_dark.png">'
             '<img alt="Cumulative API-equivalent cost over time" src="development/img/cumulative_light.png" width="100%">'
             "</picture>\n<!-- stats:end -->")
    text = open(path, encoding="utf-8").read()
    import re
    text = re.sub(r"<!-- stats:start -->.*?<!-- stats:end -->", lambda _: block, text, flags=re.S)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


if __name__ == "__main__":
    main()
