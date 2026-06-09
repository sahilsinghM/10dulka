# Agentic Marketing Org — Phase 0 (Content & SEO wedge)

A multi-tenant SaaS where an **orchestrator agent** with long-term memory coordinates
specialized **marketing sub-agents** (one per MECE role). Each sub-agent has its own scoped
memory, MCP connectors, skills, and context. Humans stay in the loop: agents *propose*, people
*approve*, and outcomes are written back to memory so the system compounds.

This repo covers **Phase 0** (orchestrator + a single Content & SEO sub-agent + Mem0 memory +
guardrails + a human-in-the-loop approval inbox, on LangGraph), **Phase 1** (an Analytics agent
that *closes the measurement loop*: a shipped action is measured, the outcome is reflected into a
reusable lesson, and the next similar brief retrieves it — so the org compounds), and **Phase 2**
(a second **Performance** vertical + a **Creative Studio** service, with the orchestrator routing
between verticals and arbitrating shared budget + brand voice), and **Phase 3** (a **Lifecycle**
vertical, per-tenant **supervised autonomy**, an **audit log**, and an **eval harness**).

> Full first-principles design (MECE role taxonomy, metrics, data sources, tools, memory
> architecture, build sequence, and landscape) lives in `docs/design.md`.

## Stack

- **LangGraph** — orchestration runtime. Chosen for native **durable human-in-the-loop**
  (`interrupt()` + checkpointer): a brief pauses at the approval gate, state is persisted, and
  the run resumes when the decision arrives — seconds or days later, across restarts.
- **Claude** (Sonnet for agents; route a larger Opus model to the orchestrator later).
- **Mem0** — per-tenant memory (the in-house institutional-memory layer is the later moat).
- **MCP** — connector layer (Search Console, GA4, CMS, Slack for the wedge).
- **FastAPI** — the approval inbox.

## Architecture (Phase 0)

```
POST /briefs ─► orchestrate ─► run_agent ─► approval_gate ──interrupt──► (human)
                                  │              │                          │
                          guardrails stamp   pause + persist        POST /briefs/{id}/decision
                                  │              │                          │
                                  ▼              ▼                          ▼
                          ProposedAction   approval inbox  ───────────►  finalize ─► reflect→memory
```

Every outward action is a `ProposedAction` (`{action, rationale, projected_impact, cost,
reversibility}`). Guardrails (budget cap, banned claims) are enforced **at proposal time**.
Copilot default reviews everything; raising a tenant's `auto_approve_under_usd` graduates cheap,
reversible actions to supervised autonomy.

## Layout

| Path | Plane |
|---|---|
| `runtime/` | LangGraph graph, state, durable checkpointer, outcome ledger, measurement service, brief registry |
| `orchestrator/` | CMO agent: decompose brief → route + ROI reporting |
| `agents/` | verticals `content_seo` + `performance` + `lifecycle`; horizontal services `analytics` + `creative` |
| `memory/` | Mem0 wrapper, per-tenant namespacing |
| `tools/` | connector registry + **GA4 metrics provider (live)** behind `MetricsProvider` |
| `governance/` | `ProposedAction` guardrails + approval policy |
| `api/` | FastAPI: approval inbox + read endpoints (briefs / approvals / system health) |
| `web/` | Next.js operator console (dashboard + approvals + briefs + audit + settings) |

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                                   # runs offline (no API keys needed)
cp .env.example .env                     # add ANTHROPIC_API_KEY for real drafts
uvicorn agentic_marketing.api.app:app --reload
```

Then:

```bash
# Start a brief -> returns a draft awaiting approval
curl -s localhost:8000/briefs -H 'content-type: application/json' \
  -d '{"tenant_id":"acme","goal":"best CRM for startups"}'

# Approve it (use the brief_id and a proposed action id from above)
curl -s localhost:8000/briefs/<brief_id>/decision -H 'content-type: application/json' \
  -d '{"action_id":"<act_id>","decision":"approve"}'

# Measure the outcome (inject metrics offline) -> reflects a lesson into memory
curl -s localhost:8000/briefs/<brief_id>/measure -H 'content-type: application/json' \
  -d '{"baseline":100,"observed":150}'

# Start a similar brief -> its draft now carries the learned lesson; see the ROI report
curl -s localhost:8000/tenants/acme/report
```

## Web console (operator UI)

A Next.js SPA in `web/` gives the human a surface to **view system health** and **act** (the copilot
loop): a health dashboard (API / LLM / memory / checkpointer status, connectors, agents, pipeline +
ROI KPIs), an **approval inbox** (approve / edit / reject proposed actions), a briefs table + detail
(with a Measure control), and a new-brief form. Tenant selector, no auth (v1).

```bash
# 1. backend
uvicorn agentic_marketing.api.app:app --reload          # http://localhost:8000

# 2. frontend (new terminal)
cd web && npm install && cp .env.example .env.local      # NEXT_PUBLIC_API_BASE=http://localhost:8000
npm run dev                                              # http://localhost:3000
```

Walk the loop in the browser: **New brief** → it appears in **Approvals** → Approve → status flips to
shipped → open the brief → **Measure** → the **Dashboard** win-rate / counts update live.

## Connectors (GA4 is live)

The Analytics agent measures `organic_sessions` from **real GA4** when configured, comparing the
last *N* days vs the prior *N* (the action's measurement window). Unconfigured, or for metrics GA4
can't answer (e.g. `pipeline`), it falls back to the deterministic stub — so the loop never breaks.

```bash
pip install -e ".[ga4]"
export GA4_CREDENTIALS_PATH=/path/to/service-account.json   # read access to the property
# default property, or set per-tenant via PUT /tenants/{id}/config {"ga4_property_id": "..."}
export GA4_PROPERTY_ID=123456789
```

`GET /system/health` then reports `metrics_provider: ga4` and the `ga4` connector as `live`. Other
connectors (GSC, ad platforms, CMS, Slack) remain catalog stubs.

## Eval harness

```bash
python -m agentic_marketing.evals      # golden scenarios: routing, guardrails, autonomy
```

Deterministic and offline — gate every orchestrator/agent change on it (also run by `pytest`).

## Next

The full Phase 0–3 spine is in place (4 MECE roles + 2 horizontal services, durable HITL,
compounding memory, arbitration, supervised autonomy, audit, evals) and the **first real connector
(GA4)** is wired. Remaining productionization: more connectors + a per-tenant **OAuth credential
vault** (GA4 today reads a service-account file from env); durable **scheduled measurement**;
Postgres-backed ledger / checkpointer / registry / audit; and observability (Langfuse/LangSmith).
See `docs/design.md`.
