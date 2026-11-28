# Token usage

Snapshot generated 28.11.2026 20:51 by `tools/extract.py` + `tools/report.py`. Period: Wed 25.11. 10:28 – Sat 28.11.2026 20:51 (Europe/Berlin).

> **What the dollar figures mean.** The work ran on a claude.ai subscription, which is billed as a flat fee with 5-hour usage limits, not per token. The dollar amounts are what the same tokens would cost at Anthropic API list prices (Opus 5.5: $4 input / $20 output / $0.20 cache read / $5 and $8 cache write per million tokens). They are a measure of size, not an invoice.

|  |  |
| --- | --- |
| API-equivalent cost | **$632.24** |
| Tokens processed | 1 548 419 393 (1,548 M) |
|   of which cache reads | 97.5% |
| Output tokens (incl. thinking) | 7 833 280 (thinking 3 835 067) |
| Model requests | 5 989 |
| Largest context in one request | 965 426 tokens |
| User prompts | 102 (46 typed, 10 answer, 7 suggestion_accepted, 38 queued, 1 slash-command) |
| Sessions | 6 transcripts in 5 work threads |
| Subagents | 56 (54 general-purpose, 2 web-fetch) |
| Tool calls | 6 458 |
| 5-hour usage limit reached | 8× |
| Wall-clock span | 82.4 h |
| Active time (gaps ≤ 15 min) | 12.0 h with any model activity; agents summed 38.7 h |

<picture><source media="(prefers-color-scheme: dark)" srcset="img/cumulative_dark.png"><img alt="Cumulative API-equivalent cost over time" src="img/cumulative_light.png" width="100%"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="img/hourly_dark.png"><img alt="API-equivalent cost per hour, main sessions vs subagents" src="img/hourly_light.png" width="100%"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="img/agents_dark.png"><img alt="API-equivalent cost by agent" src="img/agents_light.png" width="100%"></picture>

## Where the cost comes from

Every model request re-reads the whole conversation from the prompt cache. Cache reads are cheap per token but make up almost all tokens, so long sessions with many tool calls are what costs the most.

| Token type (Opus 5.5) | Tokens | Share of tokens | Cost | Share of cost |
| --- | ---: | ---: | ---: | ---: |
| Cache reads | 1 509 274 064 | 97.5% | $301.85 | 47.7% |
| Cache writes (5 min) | 25 469 717 | 1.6% | $127.35 | 20.1% |
| Cache writes (1 h) | 5 829 898 | 0.4% | $46.64 | 7.4% |
| Output (incl. thinking) | 7 833 280 | 0.5% | $156.67 | 24.8% |
| Uncached input | 12 434 | 0.0% | $0.05 | 0.0% |

## By model

| Model | Requests | Input | Output | Cache read | Cache write | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| claude-opus-5-5 | 5 984 | 12 424 | 7 826 056 | 1 509 251 160 | 31 265 223 | $632.24 |
| claude-haiku-5-5 | 5 | 10 | 7 224 | 22 904 | 34 392 | $0.01 |

## By day

| Day | Prompts | Requests | Output | Cache read | Total tokens | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wed 25.11. | 7 | 242 | 447 610 | 63 429 011 | 65 421 022 | $33.99 |
| Thu 26.11. | 2 | 501 | 607 619 | 103 509 120 | 108 718 505 | $57.60 |
| Fri 27.11. | 10 | 572 | 598 869 | 142 349 870 | 146 603 099 | $61.16 |
| Sat 28.11. | 83 | 4 674 | 6 179 182 | 1 199 986 063 | 1 227 676 767 | $479.49 |

## By work thread

A work thread is a session together with the sessions continued or forked from it, and all of its subagents.

| Thread | Title | Prompts | Requests | Main session | With subagents |
| --- | ---: | ---: | ---: | ---: | ---: |
| `8d87d2d1` | Legolize-it NRW building models | 39 | 3 617 | $47.35 | $337.11 |
| `5f5b849e` | Wiesenkirche Soest projection slices | 36 | 1 039 | $60.46 | $134.77 |
| `2ab76508` | Legolize-it NRW building models | 20 | 1 091 | $29.53 | $126.37 |
| `b13bbc22` | Lego-Modell Burg Arnsberg | 5 | 155 | $20.96 | $20.96 |
| `8b52e5e8` | Wiesenkirche Soest | 2 | 87 | $13.03 | $13.03 |

## By agent

| Agent | Type | Requests | Output | Cache read | Active | Cost | State |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main sessions (orchestration) | – | 1 050 | 1 526 523 | 470 743 037 | – | $171.33 |  |
| Build Münster Prinzipalmarkt model | general-purpose | 203 | 263 206 | 61 471 762 | 114 min | $27.75 | done |
| Build Aachen Rathaus model | general-purpose | 201 | 242 034 | 57 207 373 | 82 min | $20.70 | done |
| Build Schloss Burg Solingen model | general-purpose | 146 | 168 758 | 43 795 745 | 39 min | $19.51 | done |
| Build Sparrenburg Bielefeld model | general-purpose | 154 | 156 885 | 42 673 476 | 39 min | $18.90 | done |
| Build Drachenfels + Zahnradbahn model | general-purpose | 197 | 241 118 | 52 589 623 | 69 min | $18.01 | done |
| Build Winterberg ski jump model | general-purpose | 182 | 257 729 | 50 851 432 | 79 min | $17.91 | done |
| Build Müngstener Brücke model | general-purpose | 165 | 221 511 | 44 671 554 | 75 min | $17.86 | done |
| 3D-Snowboardspiel Postwiese | general-purpose | 107 | 297 618 | 28 344 740 | 62 min | $16.78 | done |
| Build Bonn Markt + Beethoven-Haus model | general-purpose | 165 | 238 862 | 46 515 347 | 62 min | $16.36 | done |
| FreeCAD HASCO mould base + cavity inserts + web | general-purpose | 118 | 244 882 | 31 120 652 | 60 min | $16.05 | done |
| Build Hermannsdenkmal model | general-purpose | 168 | 190 121 | 46 372 614 | 67 min | $15.13 | done |
| Build Xanten model | general-purpose | 150 | 168 369 | 32 686 167 | 111 min | $14.94 | running/stopped |
| Build Nikolaikirche Siegen model | general-purpose | 97 | 162 337 | 19 010 081 | 35 min | $14.86 | done |
| Build Bruchhauser Steine model | general-purpose | 179 | 206 790 | 39 867 498 | 72 min | $14.21 | done |
| Build Schloss Brühl model | general-purpose | 170 | 179 559 | 39 059 108 | 68 min | $13.85 | done |
| Build Hohenzollernbrücke Köln model | general-purpose | 172 | 200 979 | 38 097 445 | 63 min | $13.66 | done |
| Build Burg Schnellenberg Attendorn model | general-purpose | 126 | 135 772 | 29 994 890 | 30 min | $13.57 | done |
| Build Externsteine model | general-purpose | 154 | 173 010 | 37 737 535 | 56 min | $12.89 | done |
| Finish Nikolaikirche Siegen in parallel | general-purpose | 164 | 162 957 | 34 260 683 | 49 min | $11.77 | done |
| Build Unteres Schloss Siegen on cluster | general-purpose | 113 | 143 300 | 22 361 317 | 32 min | $11.57 | done |
| LaTeX Bauunterlagen + Stückliste | general-purpose | 102 | 195 373 | 24 683 996 | 40 min | $11.09 | done |
| CAM-Simulation + G-Code-Runner | general-purpose | 59 | 167 283 | 10 080 131 | 48 min | $9.31 | running/stopped |
| Build Oberes Schloss Siegen on cluster | general-purpose | 140 | 134 973 | 23 009 049 | 34 min | $8.72 | done |
| Build ENC Uni Siegen model on cluster | general-purpose | 114 | 125 466 | 18 444 564 | 29 min | $8.67 | done |
| Build Werdohl stone railway bridge model | general-purpose | 104 | 126 541 | 17 932 482 | 86 min | $8.52 | done |
| OrcaSlicer Druckdateien K1 | general-purpose | 87 | 143 491 | 13 066 028 | 32 min | $6.71 | done |
| Z88 Druckteile orthotrop | general-purpose | 67 | 104 738 | 10 336 724 | 53 min | $6.67 | running/stopped |
| Medizinphysik: CT-Schädel in Steinen | general-purpose | 91 | 129 377 | 13 129 048 | 66 min | $6.59 | running/stopped |
| HTML-Präsentation Baustation | general-purpose | 42 | 131 922 | 6 427 411 | 27 min | $6.51 | done |
| Polish Oberes Schloss Siegen model | general-purpose | 72 | 110 202 | 10 993 348 | 27 min | $6.39 | done |
| Review problems, write troubleshooting, improve process | general-purpose | 73 | 129 144 | 11 617 120 | 23 min | $6.27 | done |
| Build Kamel rock Lüerdisser Klippen | general-purpose | 95 | 84 309 | 11 921 505 | 99 min | $5.71 | running/stopped |
| Fix buildability (floating parts) Oberes Schloss | general-purpose | 53 | 94 158 | 7 593 886 | 20 min | $4.26 | done |
| Chemie Polymer + Biologie Baum | general-purpose | 54 | 64 866 | 5 809 863 | 36 min | $4.10 | running/stopped |
| Build Wildwald Voßwinkel model | general-purpose | 60 | 56 755 | 6 418 300 | 66 min | $4.06 | running/stopped |
| Build NRW wind turbine energy model | general-purpose | 54 | 40 122 | 6 156 957 | 37 min | $3.81 | running/stopped |
| FEM Station + Brücke (OpenRadioss) | general-purpose | 45 | 68 750 | 3 818 647 | 27 min | $3.73 | running/stopped |
| Build Dortmunder U with cooling module | general-purpose | 64 | 31 916 | 5 974 713 | 66 min | $2.87 | running/stopped |
| Apply connectivity fix to Schloss Burg + ENC | general-purpose | 71 | 48 333 | 6 374 231 | 22 min | $2.83 | done |
| Astronomie+Physik: JWST, ET, ATLAS, SHiP | general-purpose | 47 | 36 719 | 5 029 794 | 34 min | $2.82 | running/stopped |
| Build Möhnetalsperre energy model | general-purpose | 49 | 29 146 | 3 995 391 | 48 min | $2.75 | running/stopped |
| Central check of fetch_mesh rotated-box bug | general-purpose | 42 | 50 534 | 3 537 242 | 20 min | $2.25 | done |
| Finish Nikolaikirche Siegen build | general-purpose | 43 | 17 665 | 3 418 234 | 9 min | $1.62 | done |
| Build mechatronic solar system orrery | general-purpose | 19 | 22 645 | 1 076 451 | 12 min | $1.33 | running/stopped |
| Build steel-cable bridge with catenary | general-purpose | 16 | 13 018 | 912 493 | 13 min | $1.06 | running/stopped |
| Build historic library and a book | general-purpose | 21 | 16 034 | 1 430 668 | 13 min | $0.94 | running/stopped |
| Build informatics programming and rendering challenges | general-purpose | 23 | 16 213 | 1 394 661 | 13 min | $0.93 | running/stopped |
| Build Hönnetal geology and cave model | general-purpose | 15 | 17 736 | 874 902 | 14 min | $0.88 | running/stopped |
| Build Plato bust philosophy and math | general-purpose | 21 | 10 492 | 1 305 304 | 13 min | $0.79 | running/stopped |
| Build PV roof building with LED physics | general-purpose | 20 | 10 259 | 1 154 651 | 12 min | $0.71 | running/stopped |
| Build Reichstag and an embassy (Berlin) | general-purpose | 19 | 8 613 | 1 144 775 | 13 min | $0.69 | running/stopped |
| Build Drachenfels + Zahnradbahn model | general-purpose | 9 | 3 711 | 339 556 | 1 min | $0.49 | done |
| Build Winterberg ski jump model | general-purpose | 6 | 1 575 | 204 837 | 0 min | $0.28 | done |
| Build Bruchhauser Steine model | general-purpose | 6 | 1 657 | 212 119 | 0 min | $0.26 | done |
| Fetch FabLab Siegen machines page | web-fetch | 3 | 6 315 | 18 961 | 0 min | $0.01 | done |
| Fetch Z88 download and manual info | web-fetch | 2 | 909 | 3 943 | 0 min | $0.00 | done |

## Tool calls

| Tool | Calls |
| --- | ---: |
| Bash | 4 564 |
| Read | 950 |
| WebFetch | 231 |
| WebSearch | 196 |
| Write | 186 |
| SendMessage | 91 |
| Agent | 69 |
| ToolSearch | 50 |
| Edit | 37 |
| SubagentHandback | 32 |
| TaskUpdate | 15 |
| TaskCreate | 12 |
| ListAgents | 10 |
| AskUserQuestion | 6 |
| Monitor | 4 |
| TaskStop | 3 |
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
