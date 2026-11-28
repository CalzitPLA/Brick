# Token usage

Snapshot generated 28.11.2026 09:47 by `tools/extract.py` + `tools/report.py`. Period: Wed 25.11. 10:28 – Sat 28.11.2026 09:47 (Europe/Berlin).

> **What the dollar figures mean.** The work ran on a claude.ai subscription, which is billed as a flat fee with 5-hour usage limits, not per token. The dollar amounts are what the same tokens would cost at Anthropic API list prices (Opus 5.5: $4 input / $20 output / $0.20 cache read / $5 and $8 cache write per million tokens). They are a measure of size, not an invoice.

|  |  |
| --- | --- |
| API-equivalent cost | **$265.28** |
| Tokens processed | 578 633 978 (579 M) |
|   of which cache reads | 96.9% |
| Output tokens (incl. thinking) | 3 365 293 (thinking 1 598 382) |
| Model requests | 2 458 |
| Largest context in one request | 656 009 tokens |
| User prompts | 55 (26 typed, 4 answer, 4 suggestion_accepted, 20 queued, 1 slash-command) |
| Sessions | 6 transcripts in 4 work threads |
| Subagents | 21 (21 general-purpose) |
| Tool calls | 2 735 |
| 5-hour usage limit reached | 8× |
| Wall-clock span | 71.3 h |
| Active time (gaps ≤ 15 min) | 6.7 h with any model activity; agents summed 9.7 h |

<picture><source media="(prefers-color-scheme: dark)" srcset="img/cumulative_dark.png"><img alt="Cumulative API-equivalent cost over time" src="img/cumulative_light.png" width="100%"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="img/hourly_dark.png"><img alt="API-equivalent cost per hour, main sessions vs subagents" src="img/hourly_light.png" width="100%"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="img/agents_dark.png"><img alt="API-equivalent cost by agent" src="img/agents_light.png" width="100%"></picture>

## Where the cost comes from

Every model request re-reads the whole conversation from the prompt cache. Cache reads are cheap per token but make up almost all tokens, so long sessions with many tool calls are what costs the most.

| Token type (Opus 5.5) | Tokens | Share of tokens | Cost | Share of cost |
| --- | ---: | ---: | ---: | ---: |
| Cache reads | 560 498 232 | 96.9% | $112.10 | 42.3% |
| Cache writes (5 min) | 10 756 593 | 1.9% | $53.78 | 20.3% |
| Cache writes (1 h) | 4 008 706 | 0.7% | $32.07 | 12.1% |
| Output (incl. thinking) | 3 365 293 | 0.6% | $67.31 | 25.4% |
| Uncached input | 5 154 | 0.0% | $0.02 | 0.0% |

## By model

| Model | Requests | Input | Output | Cache read | Cache write | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| claude-opus-5-5 | 2 458 | 5 154 | 3 365 293 | 560 498 232 | 14 765 299 | $265.28 |

## By day

| Day | Prompts | Requests | Output | Cache read | Total tokens | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wed 25.11. | 7 | 242 | 447 610 | 63 429 011 | 65 421 022 | $33.99 |
| Thu 26.11. | 3 | 501 | 607 619 | 103 509 120 | 108 718 505 | $57.60 |
| Fri 27.11. | 11 | 572 | 598 869 | 142 349 870 | 146 603 099 | $61.16 |
| Sat 28.11. | 34 | 1 143 | 1 711 195 | 251 210 231 | 257 891 352 | $112.52 |

## By work thread

A work thread is a session together with the sessions continued or forked from it, and all of its subagents.

| Thread | Title | Prompts | Requests | Main session | With subagents |
| --- | ---: | ---: | ---: | ---: | ---: |
| `2ab76508` | Legolize-it NRW building models | 36 | 1 942 | $40.54 | $197.23 |
| `5f5b849e` | Wiesenkirche Soest projection slices | 12 | 274 | $16.45 | $34.06 |
| `b13bbc22` | Lego-Modell Burg Arnsberg | 5 | 155 | $20.96 | $20.96 |
| `8b52e5e8` | Wiesenkirche Soest | 2 | 87 | $13.03 | $13.03 |

## By agent

| Agent | Type | Requests | Output | Cache read | Active | Cost | State |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main sessions (orchestration) | – | 624 | 983 693 | 196 199 095 | – | $90.99 |  |
| Build Schloss Burg Solingen model | general-purpose | 146 | 168 758 | 43 795 745 | 39 min | $19.51 | done |
| Build Sparrenburg Bielefeld model | general-purpose | 154 | 156 885 | 42 673 476 | 39 min | $18.90 | done |
| Build Nikolaikirche Siegen model | general-purpose | 97 | 162 337 | 19 010 081 | 35 min | $14.86 | done |
| Build Burg Schnellenberg Attendorn model | general-purpose | 126 | 135 772 | 29 994 890 | 30 min | $13.57 | done |
| Build Unteres Schloss Siegen on cluster | general-purpose | 113 | 143 300 | 22 361 317 | 32 min | $11.57 | done |
| LaTeX Bauunterlagen + Stückliste | general-purpose | 102 | 195 373 | 24 683 996 | 40 min | $11.09 | done |
| Build Bonn Markt + Beethoven-Haus model | general-purpose | 107 | 174 621 | 22 444 454 | 46 min | $9.73 | running/stopped |
| Build Drachenfels + Zahnradbahn model | general-purpose | 121 | 167 152 | 21 707 999 | 46 min | $9.72 | running/stopped |
| Build Winterberg ski jump model | general-purpose | 108 | 165 362 | 20 480 174 | 46 min | $9.37 | running/stopped |
| Build Oberes Schloss Siegen on cluster | general-purpose | 140 | 134 973 | 23 009 049 | 34 min | $8.72 | done |
| Build ENC Uni Siegen model on cluster | general-purpose | 114 | 125 466 | 18 444 564 | 29 min | $8.67 | done |
| Build Bruchhauser Steine model | general-purpose | 129 | 135 876 | 21 565 527 | 46 min | $8.62 | running/stopped |
| Finish Nikolaikirche Siegen in parallel | general-purpose | 122 | 118 391 | 20 762 607 | 33 min | $7.87 | running/stopped |
| HTML-Präsentation Baustation | general-purpose | 42 | 131 922 | 6 427 411 | 27 min | $6.51 | done |
| Polish Oberes Schloss Siegen model | general-purpose | 72 | 110 202 | 10 993 348 | 27 min | $6.39 | done |
| Review problems, write troubleshooting, improve process | general-purpose | 73 | 129 144 | 11 617 120 | 23 min | $6.27 | done |
| Finish Nikolaikirche Siegen build | general-purpose | 43 | 17 665 | 3 418 234 | 9 min | $1.62 | done |
| Build Drachenfels + Zahnradbahn model | general-purpose | 9 | 3 711 | 339 556 | 1 min | $0.49 | done |
| Build Winterberg ski jump model | general-purpose | 6 | 1 575 | 204 837 | 0 min | $0.28 | done |
| Build Bruchhauser Steine model | general-purpose | 6 | 1 657 | 212 119 | 0 min | $0.26 | done |
| Fix buildability (floating parts) Oberes Schloss | general-purpose | 4 | 1 458 | 152 633 | 0 min | $0.25 | running/stopped |

## Tool calls

| Tool | Calls |
| --- | ---: |
| Bash | 1 834 |
| Read | 495 |
| Write | 98 |
| WebSearch | 88 |
| WebFetch | 79 |
| SendMessage | 39 |
| Agent | 29 |
| ToolSearch | 20 |
| Edit | 16 |
| TaskUpdate | 11 |
| SubagentHandback | 10 |
| TaskCreate | 6 |
| ListAgents | 4 |
| AskUserQuestion | 4 |
| Artifact | 1 |
| Skill | 1 |

## Usage-limit hits

The limit is shared with everything else on the account, so other projects running at the same time also counted towards it. The second column is what Acquise alone used in the five hours before.

| Limit reached | Acquise in the 5 h before | of which subagents |
| --- | ---: | ---: |
| Wed 25.11. 11:26 | $11.77 | $0.00 |
| Wed 25.11. 16:21 | $16.98 | $0.00 |
| Thu 26.11. 04:00 | $25.58 | $22.73 |
| Thu 26.11. 10:00 | $12.92 | $10.86 |
| Thu 26.11. 14:35 | $31.17 | $25.93 |
| Fri 27.11. 09:32 | $26.54 | $19.10 |
| Fri 27.11. 16:38 | $34.62 | $25.96 |
| Sat 28.11. 08:42 | $26.31 | $7.04 |

## Method

- Source: the Claude Code transcripts of the sessions that built the models and the build station (main sessions `*.jsonl`, subagents `*/subagents/agent-*.jsonl`); sessions and agents about other topics are left out (see `tools/devlog/extract.py`).
- Continued and forked sessions copy their history; entries are de-duplicated by their `uuid`, model requests by their message id, so nothing is counted twice.
- Cost per request = tokens × list price (table above; cache writes priced by their 5-minute or 1-hour lifetime). The figure for the first thread up to its continuation matches Claude Code's own `cost-state` record within about 1 %; the gap is background Haiku calls (web-page summaries, web searches, session titles) that are not stored in the transcripts.
- Subagents that ran on 26.11. before their transcripts moved under the session folder are partly missing; their cost is not in these figures.
- Active time adds up the gaps between consecutive model requests that are at most 15 minutes; long renders on the cluster count as idle.
- Per-request data: `requests.csv`; per-day: `daily.csv`; everything aggregated: `summary.json`.
