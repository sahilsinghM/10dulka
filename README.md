# Agentic Marketing Org — Phase 0 (Content & SEO wedge)

A multi-tenant SaaS where an **orchestrator agent** with long-term memory coordinates
specialized **marketing sub-agents** (one per MECE role). Each sub-agent has its own scoped
memory, MCP connectors, skills, and context. Humans stay in the loop: agents *propose*, people
*approve*, and outcomes are written back to memory so the system compounds.

This repo covers **Phase 0** (orchestrator + a single Content & SEO sub-agent + Mem0 memory +
guardrails + a human-in-the-loop approval inbox, on LangGraph) and **Phase 1** (an Analytics
agent that *closes the measurement loop*: a shipped action is measured, the outcome is reflected
into a reusable lesson, and the next similar brief retrieves it — so the org compounds).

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
| `runtime/` | LangGraph graph, state, durable checkpointer, outcome ledger, measurement service |
| `orchestrator/` | CMO agent: decompose brief → route + ROI reporting |
| `agents/` | base sub-agent + `content_seo` wedge + `analytics` (role 8) |
| `memory/` | Mem0 wrapper, per-tenant namespacing |
| `tools/` | MCP connector registry + metrics provider (GA4/GSC drop-in) |
| `governance/` | `ProposedAction` guardrails + approval policy |
| `api/` | FastAPI approval inbox |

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

## Next (Phase 2+)

With the measurement loop closed, add a second vertical (Performance, role 5) next to Content/SEO
plus the Creative Studio service, and test orchestrator arbitration (shared budget / brand voice).
Then breadth + supervised autonomy. Memory and measurement come before breadth — see
`docs/design.md`. Still stubbed for now: live GA4/GSC connectors (drop in behind `MetricsProvider`),
durable scheduled measurement, and a Postgres-backed ledger + checkpointer.
