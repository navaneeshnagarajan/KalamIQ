# KalamIQ (களம் + IQ) — The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Status:** Week 1 complete — infrastructure live, entering Week 2 (data pipeline)

Autonomous + manual Indian F&O trading platform built on OpenAlgo v2.
Four core modules: **Strilox** (scalper terminal) · **Zeptiq** (AI engine) · **ThetaKine** (strategies) · **Qarvest** (screener)
Multi-broker routing via AlgoMirror. AI inference via LM Studio + Ollama.

## Architecture

```
KalamIQ/
├── openalgo/              # OpenAlgo v2 core (gunicorn, port 5000) — DO NOT MODIFY, extend via API
├── algomirror/            # Multi-account router (Flask, port 8000)
├── strilox/               # Manual scalping terminal (Vite/React, port 3000)
├── thetakine/             # Autonomous strategy engine
├── qarvest/               # Screener & analytics engine
├── zeptiq/                # AI/ML engine (LightGBM, Chronos, RAG, RL)
├── data/                  # Market data layer (DuckDB, Parquet, jugaad-data)
├── alerts/                # Telegram bot + OI/PCR monitoring daemons
├── infra/                 # Auto-login (pyotp), cron jobs, deployment
└── docs/                  # Blueprints, machine configs
    └── KalamIQ-machine-configs/
        ├── CLAUDE_SERVER.md
        ├── CLAUDE_DEV.md
        └── CLAUDE_MAC.md
```

## Brokers

| Role | Broker | Why |
|------|--------|-----|
| Primary (data + paper) | **Dhan** | 5yr expired options API, best WebSocket, Sandbox mode |
| Execution (₹0 brokerage) | **Kotak Neo** | Zero API brokerage, SEBI compliant |
| Backup | **Upstox** | Contract-level expired options data |

## Three Machines

| Machine | IP | OS | GPU | Primary Role | LLM |
|---------|-----|-----|-----|-------------|-----|
| Custom PC | 192.168.8.50 / 10.10.10.1 (VPN) | Ubuntu 24.04 Desktop | RX 6600 XT 8GB (ROCm) | 24/7 trading server | Ollama + LM Studio GUI |
| Acer Nitro | 10.10.10.2 (VPN) | Windows 11 | RTX 5050 8GB (CUDA) | ML training + dev | LM Studio GUI |
| MacBook Air M4 | 10.10.10.3 (VPN) | macOS | M4 16GB (Metal/MLX) | Mobile dev | LM Studio GUI (MLX) |

## Network

- **WAN1:** ACT Fibernet 500Mbps — 106.51.153.65 (primary)
- **WAN2:** BSNL 200Mbps — 117.221.66.155 (failover)
- **Router:** TP-Link ER605 (dual WAN, load balancing)
- **Mesh:** TP-Link Deco X60 ×3
- **VPN:** WireGuard (10.10.10.0/24) — auto-connect on all devices
- **DDNS:** kalamiq.ddns.net (No-IP, auto-updated every 10s from Ubuntu)
- **Static IP:** Both WANs registered with Dhan for SEBI compliance

## LLM Inference

| Machine | Runtime | Model | Speed | API Port |
|---------|---------|-------|:-----:|:--------:|
| Ubuntu | Ollama (OpenClaw) + LM Studio | Qwen 3.5 9B Q4_K_M | 29.74 tk/s | 11434 + 1234 |
| Nitro | LM Studio | Qwen 3.5 9B Q4_K_M | 37.37 tk/s | 1234 |
| Mac | LM Studio (MLX) | Qwen3 8B MLX 4-bit | 21.18 tk/s | 1234 |

LM Link connects all three machines — any model accessible from any device, E2E encrypted.

## Services on Ubuntu (all auto-start on boot)

| Service | Port | Manager | Status |
|---------|:----:|---------|:------:|
| OpenAlgo (gunicorn+eventlet) | 5000 | systemd `openalgo` | ✅ |
| OpenClaw | 18789 | systemd (loopback) | ✅ |
| Ollama | 11434 | systemd `ollama` | ✅ |
| LM Studio | 1234 | GUI app | ✅ |
| Cockpit | 9090 | systemd | ✅ |
| WireGuard | 51820 | systemd `wg-quick@wg0` | ✅ |
| DDNS Watcher | — | systemd `ddns-watch` | ✅ |

## Development Tools

| Tool | Ubuntu | Mac | Windows |
|------|:------:|:---:|:-------:|
| Claude Code | ✅ CLI | ✅ CLI | ✅ CLI |
| Claude Desktop | ❌ N/A | ✅ | ✅ |
| VS Code | ✅ | ✅ | ✅ |
| Antigravity | ✅ | ✅ | ✅ |
| GitHub Desktop | ❌ (CLI git) | ✅ | ✅ |
| LM Studio | ✅ GUI | ✅ GUI (MLX) | ✅ GUI (CUDA) |

## Key Patterns

- ALL broker calls go through OpenAlgo REST API — never call broker APIs directly
- OpenAlgo runs via gunicorn (not `python app.py`) for production stability
- Use `placesmartorder` (position-aware) over `placeorder` for all execution
- Strategies implement `BaseStrategy` abstract class
- F&O lot sizes change periodically — always fetch dynamically
- Market hours: 9:15 AM - 3:30 PM IST; pre-open: 9:00-9:08 AM
- SESSION_EXPIRY_TIME=08:00 — auto-login at 8:30 AM via pyotp cron

## Critical Rules

- NEVER commit .env files, API keys, TOTP secrets, or WireGuard private keys
- NEVER modify OpenAlgo core — build extensions on top via API
- Always handle TOTP timing edge case (wait if <5 seconds remaining)
- Test all strategies in Analyze/Sandbox mode (₹1Cr virtual capital) before live
- SEBI compliance: static IP, audit logs (5yr retention on 5TB HDD), 10 OPS limit, kill switches

## Bookmarked for later integration

- [autoresearch](https://github.com/karpathy/autoresearch) — autonomous strategy optimization overnight
- [agency-agents](https://github.com/msitarzewski/agency-agents) — pre-built agent personalities for Claude Code/Antigravity/OpenClaw
- [CLI-Anything](https://github.com/HKUDS/CLI-Anything) — auto-generate CLI for OpenAlgo codebase
- [GitNexus](https://github.com/abhigyanpatwari/GitNexus) — codebase knowledge graph for Claude Code

<!-- gitnexus:start -->
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **KalamIQ** (10 symbols, 7 relationships, 0 execution flows). Use the GitNexus MCP tools to understand code, assess impact, and navigate safely.

> If any GitNexus tool warns the index is stale, run `npx gitnexus analyze` in terminal first.

## Always Do

- **MUST run impact analysis before editing any symbol.** Before modifying a function, class, or method, run `gitnexus_impact({target: "symbolName", direction: "upstream"})` and report the blast radius (direct callers, affected processes, risk level) to the user.
- **MUST run `gitnexus_detect_changes()` before committing** to verify your changes only affect expected symbols and execution flows.
- **MUST warn the user** if impact analysis returns HIGH or CRITICAL risk before proceeding with edits.
- When exploring unfamiliar code, use `gitnexus_query({query: "concept"})` to find execution flows instead of grepping. It returns process-grouped results ranked by relevance.
- When you need full context on a specific symbol — callers, callees, which execution flows it participates in — use `gitnexus_context({name: "symbolName"})`.

## When Debugging

1. `gitnexus_query({query: "<error or symptom>"})` — find execution flows related to the issue
2. `gitnexus_context({name: "<suspect function>"})` — see all callers, callees, and process participation
3. `READ gitnexus://repo/KalamIQ/process/{processName}` — trace the full execution flow step by step
4. For regressions: `gitnexus_detect_changes({scope: "compare", base_ref: "main"})` — see what your branch changed

## When Refactoring

- **Renaming**: MUST use `gitnexus_rename({symbol_name: "old", new_name: "new", dry_run: true})` first. Review the preview — graph edits are safe, text_search edits need manual review. Then run with `dry_run: false`.
- **Extracting/Splitting**: MUST run `gitnexus_context({name: "target"})` to see all incoming/outgoing refs, then `gitnexus_impact({target: "target", direction: "upstream"})` to find all external callers before moving code.
- After any refactor: run `gitnexus_detect_changes({scope: "all"})` to verify only expected files changed.

## Never Do

- NEVER edit a function, class, or method without first running `gitnexus_impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis.
- NEVER rename symbols with find-and-replace — use `gitnexus_rename` which understands the call graph.
- NEVER commit changes without running `gitnexus_detect_changes()` to check affected scope.

## Tools Quick Reference

| Tool | When to use | Command |
|------|-------------|---------|
| `query` | Find code by concept | `gitnexus_query({query: "auth validation"})` |
| `context` | 360-degree view of one symbol | `gitnexus_context({name: "validateUser"})` |
| `impact` | Blast radius before editing | `gitnexus_impact({target: "X", direction: "upstream"})` |
| `detect_changes` | Pre-commit scope check | `gitnexus_detect_changes({scope: "staged"})` |
| `rename` | Safe multi-file rename | `gitnexus_rename({symbol_name: "old", new_name: "new", dry_run: true})` |
| `cypher` | Custom graph queries | `gitnexus_cypher({query: "MATCH ..."})` |

## Impact Risk Levels

| Depth | Meaning | Action |
|-------|---------|--------|
| d=1 | WILL BREAK — direct callers/importers | MUST update these |
| d=2 | LIKELY AFFECTED — indirect deps | Should test |
| d=3 | MAY NEED TESTING — transitive | Test if critical path |

## Resources

| Resource | Use for |
|----------|---------|
| `gitnexus://repo/KalamIQ/context` | Codebase overview, check index freshness |
| `gitnexus://repo/KalamIQ/clusters` | All functional areas |
| `gitnexus://repo/KalamIQ/processes` | All execution flows |
| `gitnexus://repo/KalamIQ/process/{name}` | Step-by-step execution trace |

## Self-Check Before Finishing

Before completing any code modification task, verify:
1. `gitnexus_impact` was run for all modified symbols
2. No HIGH/CRITICAL risk warnings were ignored
3. `gitnexus_detect_changes()` confirms changes match expected scope
4. All d=1 (WILL BREAK) dependents were updated

## Keeping the Index Fresh

After committing code changes, the GitNexus index becomes stale. Re-run analyze to update it:

```bash
npx gitnexus analyze
```

If the index previously included embeddings, preserve them by adding `--embeddings`:

```bash
npx gitnexus analyze --embeddings
```

To check whether embeddings exist, inspect `.gitnexus/meta.json` — the `stats.embeddings` field shows the count (0 means no embeddings). **Running analyze without `--embeddings` will delete any previously generated embeddings.**

> Claude Code users: A PostToolUse hook handles this automatically after `git commit` and `git merge`.

## CLI

- Re-index: `npx gitnexus analyze`
- Check freshness: `npx gitnexus status`
- Generate docs: `npx gitnexus wiki`

<!-- gitnexus:end -->
