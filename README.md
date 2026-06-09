# Agentic Marketing Org — Phase 0 (Content & SEO wedge)

A multi-tenant SaaS where an **orchestrator agent** with long-term memory coordinates
specialized **marketing sub-agents** (one per MECE role). Each sub-agent has its own scoped
memory, MCP connectors, skills, and context. Humans stay in the loop: agents *propose*, people
*approve*, and outcomes are written back to memory so the system compounds.

This repo is the **Phase 0 wedge**: orchestrator + a single Content & SEO sub-agent + Mem0
memory + guardrails + a human-in-the-loop approval inbox, wired on LangGraph.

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
| `runtime/` | LangGraph graph, state, durable checkpointer |
| `orchestrator/` | CMO agent: decompose brief → route |
| `agents/` | base sub-agent + `content_seo` wedge |
| `memory/` | Mem0 wrapper, per-tenant namespacing |
| `tools/` | MCP connector registry |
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
```

## Next (Phase 1+)

Add the **Analytics agent** to close the measurement loop (so reflections are grounded in
outcomes), then a second vertical (Performance) + Creative service. Memory and measurement come
before breadth — see `docs/design.md`.
