# Agentic Marketing Org — First-Principles Design

## Context

You want to design a product: an **agentic marketing organization** — one orchestrator
agent with long-term memory, coordinating specialized sub-agents that mirror the real
marketing roles of great companies. Each sub-agent has its own MCP servers, tools, skills,
scoped context, and sub-memory.

Decisions locked with you:
- **Multi-tenant SaaS** (you sell this; per-tenant isolation, connectors, guardrails matter).
- **MECE taxonomy across all GTM motions** (B2B, DTC, PLG) with notes where they diverge.
- **Copilot / human-in-the-loop to start** (agents propose; humans approve before anything ships).

This file is a thinking + architecture doc, not a code change (repo is empty). It ends with a
build sequence and how to validate the first milestone.

---

## Part 1 — First principles: what *is* marketing, and the MECE cut

Marketing's atomic job: **manufacture profitable demand** — connect a product to a market so
people choose it, repeatedly, at a cost lower than the value they bring.

The cleanest MECE cut is by **value-chain stage** (a job-to-be-done), not by channel — because
channels (SEO, social, email) overlap and break MECE, but *jobs* don't. Six sequential stages
plus four horizontals that span all of them:

```
SENSE → SHAPE → CREATE → DISTRIBUTE → CONVERT → RETAIN
        (horizontals across all: MEASURE · OPERATE · CREATIVE-PRODUCTION · GOVERN)
```

### The roles (each = one sub-agent later)

| # | Role (agent) | Goal (the job) | North-star metric | Leading indicators |
|---|---|---|---|---|
| 1 | **Market Intelligence & Strategy** | Decide where to play & how to win: segments, positioning, competitive bets | % revenue from priority segments / win-rate in target segment | message–market-fit score, win/loss trend, share of category search |
| 2 | **Product Marketing** | Make the product easy to understand, choose, sell: positioning, messaging, packaging, launches, enablement | win rate & sales velocity (B2C: consideration/intent lift) | feature adoption, launch-sourced pipeline, sales-deck usage |
| 3 | **Content & SEO / Organic** | Compound owned attention & search; earn trust at scale | organic-sourced pipeline/revenue | non-brand organic sessions→signup, SOV, rankings, **AI-answer-engine visibility** |
| 4 | **Brand & Communications (PR/Social)** | Build durable brand equity, salience, reputation; own the narrative | aided/unaided awareness + branded-search volume | share of voice, sentiment, press reach, NPS |
| 5 | **Demand Gen / Performance** | Profitably acquire demand at volume across paid | pipeline (B2B) / new-customer revenue (DTC) at target CAC-payback / ROAS | blended CAC, MER, channel ROAS, CPL→SQL |
| 6 | **Lifecycle / CRM / Retention** | Maximize value over the lifetime: onboard, nurture, convert, retain, win-back, expand | LTV / Net Revenue Retention (B2B) · retention rate (DTC) | activation rate, email/SMS engagement, churn, lead→customer |
| 7 | **Growth / Experimentation / CRO** | Systematically lift conversion & loop efficiency via experiments | incremental revenue from winning experiments (PLG: activation & k-factor) | experiment velocity, win rate, conversion lift |
| 8 | **Marketing Analytics & Data Science** *(horizontal)* | Tell the truth about what works; allocate the next dollar | marketing ROI / measured incrementality + forecast accuracy | attribution coverage, MMM in place, data freshness |
| 9 | **Marketing Ops / RevOps** *(horizontal)* | Keep the machine running: data plumbing, stack, routing, budget, consent, compliance | operational health (data quality, speed-to-lead, % spend tracked) | campaign cycle time, system uptime, lead-routing SLA |
| 10 | **Creative Studio** *(horizontal)* | Produce on-brand, high-performing creative at the volume channels demand | creative win-rate (% beating control) + cost/throughput per asset | hook/pattern library coverage, asset reuse, time-to-asset |

**Where the overlapping channels live (so it stays MECE):** PR & social → role 4; influencer/community → 4; events/field & partnerships/co-marketing → split across 5 (acquisition) and 4 (brand); email/SMS → 6; landing pages/CRO → 7. ABM is a *strategy* (1) executed through 5+6.

**Motion divergences (since taxonomy is general):**
- **B2B SaaS** → roles 1,2,5,6,8 dominate; north stars in *pipeline / CAC-payback / NRR*.
- **DTC ecommerce** → roles 5,6,7,10 dominate; north stars in *contribution margin / ROAS / CAC:LTV*; attribution is the hard part.
- **PLG / consumer app** → roles 6,7 dominate; north stars in *retained active users / k-factor / activation*; product analytics replaces CRM.

**The MECE test it passes:** every marketing dollar/action maps to exactly one stage-owner;
the four horizontals are *services* every stage consumes (measure, operate, produce-creative,
govern), not competing demand owners.

---

## Part 2 — Data sources & tools per role (what each agent must be wired to)

| Role | Primary data sources | Representative tools (→ become MCP connectors) |
|---|---|---|
| 1 Market Intel | TAM/market data, competitor moves, win/loss calls, VoC interviews, review sites, search trends | Crayon/Klue, Gong/Chorus, Similarweb, SparkToro, G2, Statista |
| 2 Product Mktg | win/loss, sales-call transcripts, product analytics, pricing tests, competitive | Gong, Amplitude/Mixpanel, Productboard, Highspot/Seismic |
| 3 Content/SEO | Search Console, keyword/SERP, GA4, CMS, topic gaps, LLM-search visibility | Ahrefs/Semrush, Clearscope/Surfer, GSC, CMS (Webflow/Contentful), Writer/Jasper |
| 4 Brand/Comms | brand-tracker surveys, social listening, branded search, press, sentiment | Brandwatch/Sprinklr/Meltwater, Google Trends, Sprout |
| 5 Performance | ad-platform APIs, CRM, attribution, conversion APIs, spend | Google/Meta/LinkedIn/TikTok Ads, Triple Whale/Northbeam, 6sense/Demandbase |
| 6 Lifecycle | CRM/CDP, product usage, email/SMS engagement, billing, support, NPS | HubSpot/Marketo/Braze/Klaviyo/Customer.io, Segment, Salesforce |
| 7 Growth/CRO | web+product events, A/B data, session replay, funnels | Statsig/Optimizely/VWO, Amplitude, Hotjar/FullStory, GrowthBook |
| 8 Analytics | everything above, unified in a warehouse + finance | Looker/Tableau/Hex, dbt, BigQuery/Snowflake, Recast (MMM), GA4 |
| 9 Ops/RevOps | CRM/MAP internals, warehouse, consent, budget, deliverability | Segment/RudderStack, LeanData, OneTrust, Fivetran, Asana/monday |
| 10 Creative | creative-performance-by-platform, brand guidelines, DAM, hook library | Figma/Adobe, Runway/Midjourney/Sora, Canva, Bynder/Frontify, Motion/Atria |

For *this* SaaS, these collapse into a **connector catalog**: ad platforms, GA4, GSC, CRM/MAP,
CDP, warehouse, social-listening, CMS, DAM, comms (Slack/Gmail), PM (Linear/ClickUp/Notion).
Many already exist as MCP servers in this very session (Slack, Gmail, Notion, Linear, ClickUp,
Supabase, Figma) — the same MCP layer your agents would consume.

---

## Part 3 — Is anyone doing this? (2026 landscape)

**Short answer:** lots of people build *pieces*; almost no one has nailed the *whole* — a
cross-functional **orchestrator with durable institutional memory across all MECE roles, multi-
tenant**. That gap is the bet.

- **Horizontal incumbents:** Salesforce **Agentforce** (CRM-anchored journey orchestration),
  Adobe AEP agents, **HubSpot Breeze**, Google. Strong on data + one ecosystem, weak as a true
  cross-channel marketing *org* with memory.
- **Autonomous performance (role 5/10):** **Albert.ai**, Smartly, Pencil — manage the paid
  lifecycle autonomously. Deep but single-role.
- **AI-native point agents:** **Tofu** (B2B campaigns), **Jasper/Writer/Anyword** (content),
  **Mutiny/Intempt/Coframe** (personalization/CRO), Artisan/11x (SDR-adjacent). All are
  one-role wedges.
- **Orchestration frameworks** you'd build on: LangGraph, OpenAI Agents SDK, **Claude Agent
  SDK**, CrewAI, AutoGen, Google ADK. Pattern everyone converges on: **orchestrator-worker**
  (lead agent plans & delegates; sub-agents execute; **MCP** is the tool bus; **A2A**/handoffs
  for agent-to-agent).
- **Memory layers:** Mem0, Zep, Letta (MemGPT) — the "long memory" primitive exists; nobody has
  productized *marketing institutional memory* (what we tried, what worked, brand truth).

**Takeaway:** the orchestrator + long memory + full MECE coverage is the differentiator, and
also the hardest 20%. Win by owning the **institutional-memory + cross-functional-orchestration**
layer, not by out-building any single point tool.

Sources: McKinsey (agentic marketing workflows), JADA Squad / Treasure.ai / Highspot guides,
AppIntent orchestration review, Codiste / OneReach / Microsoft Learn / Google Cloud (multi-agent
+ MCP + long-term memory patterns), arXiv 2506.05364 (MCP design-pattern survey), 2507.21105
(A2A+MCP framework).

---

## Part 4 — System design (recommended architecture)

### 4.1 Agent topology: orchestrator-worker, not a free-for-all

```
                         ┌───────────────────────────────┐
                         │   ORCHESTRATOR  ("CMO agent")  │  ← long-term org memory
                         │ plans · routes · sequences ·   │     (read-mostly brand brain)
                         │ resolves budget/conflict ·     │
                         │ aggregates · reports           │  does NOT execute channel tasks
                         └───────────────┬───────────────┘
        ┌──────────────┬───────────┬─────┴─────┬───────────┬──────────────┐
   [1 Strategy]  [2 ProdMkt]  [3 Content/SEO] [5 Perf] [6 Lifecycle] [7 Growth] ...
        │ each sub-agent owns: charter prompt · sub-memory · scoped MCP/tools · skills · context
        └── horizontals as *services* any agent calls: [8 Analytics] [9 Ops] [10 Creative]
```

- Orchestrator decomposes a goal ("launch feature X in Q3") into **briefs**, routes each to the
  owning sub-agent, sequences dependencies, arbitrates contention (shared budget, brand voice),
  aggregates results, reports to the human.
- Sub-agents are **specialists**: narrow charter, narrow toolset, narrow memory → better,
  cheaper, safer than one mega-agent. Horizontals (8/9/10) are exposed as **shared services**
  (and themselves agents) the others invoke — that keeps roles MECE and avoids duplicated tools.

### 4.2 Memory architecture (the crux — and the moat)

Four layers, with explicit promotion/decay policy:

1. **Org long-term memory** (orchestrator-owned, shared, mostly-read) — the *institutional
   brain*: ICP, positioning, brand voice, approved claims, compliance rules, OKRs/budget,
   calendar, **episodic** record of past campaigns + outcomes, **semantic/procedural** distilled
   playbooks ("what worked"). Backed by **vector store + structured DB + a lightweight knowledge
   graph** (entities: campaigns, segments, assets, channels, experiments → relations).
2. **Agent sub-memory** (per role) — domain expertise + that agent's own experiment log and
   channel-specific learnings (e.g., Perf agent's per-account creative fatigue patterns).
3. **Working memory** (per task/session) — current brief, scratchpad, intermediate artifacts.
4. **Shared blackboard / campaign workspace** — task state + artifacts agents read/write for a
   given campaign (the coordination surface).

**Memory operations** that make it real (most products skip these, then "forget"):
- **Write/promotion policy:** what graduates working→long-term (decisions, outcomes, approved
  assets) vs. discarded.
- **Reflection step:** after a campaign, an agent distills results into a reusable lesson
  ("LinkedIn thought-leadership beat lead-gen forms for segment Y at CAC Z").
- **Conflict resolution & TTL/decay:** newer brand truth overrides stale; price/claims expire.
- **Retrieval:** scoped RAG — an agent retrieves *its* sub-memory + relevant org memory, never
  the whole brain.

### 4.3 Multi-tenant isolation (non-negotiable for SaaS)

- Hard namespace per tenant across every store (vector namespace, row-level security in the
  warehouse/DB, per-tenant object buckets).
- Per-tenant **credential vault** (OAuth tokens for each connector) with scoped permissions;
  agents request tokens via the tool layer, never hold raw secrets.
- Per-tenant guardrail config (budget caps, brand rules, banned claims, approval thresholds).

### 4.4 The planes (how to physically build it)

- **Orchestration/control plane:** durable agent runtime (Claude Agent SDK or LangGraph +
  **Temporal**-style durability so long campaigns survive restarts), agent registry, intent
  router/classifier.
- **Memory plane:** vector DB (per-tenant) + warehouse + graph + object store, fronted by a
  **memory service** with read/write/reflect APIs (build, or wrap Mem0/Zep/Letta to start).
- **Tool/integration plane:** **MCP servers per connector** + the credential vault + scoped,
  audited tool permissions. (Reuse existing MCP servers where they exist.) *Status:* the first real
  connector — **GA4** (Google Analytics Data API) — is wired behind `MetricsProvider`, resolving a
  per-tenant property and degrading to a stub when unconfigured; remaining connectors + the OAuth
  vault are pending.
- **Data plane:** per-tenant ingestion (Fivetran/Segment) → warehouse → reverse-ETL back to tools.
- **Governance plane (front-and-center because copilot):** **approval inbox**, guardrails,
  budget caps, brand/compliance/claims checks, full **audit log**, and an **eval harness**.
- **Experience plane:** chat + dashboards + the approval inbox + the campaign workspace.

### 4.5 Copilot / human-in-the-loop (your chosen start)

Every *outward* action (publish ad, send email, change budget, post content) is emitted as a
**Proposed Action** = {action, rationale, projected impact, cost, reversibility}. It lands in the
human approval inbox; human approves / edits / rejects. **Approvals/edits feed back into memory
as preference signal** — the system gets more trusted over time, which is the natural runway to
*supervised autonomy* later (auto-approve low-risk/low-cost/reversible actions within budget).

### 4.6 Skills vs tools vs MCP vs context (your four primitives, defined)

- **MCP** = the *connectors* (Google Ads, GA4, CRM) — external system access, per-tenant auth.
- **Tools** = atomic capabilities an agent calls (run query, draft copy, score lead).
- **Skills** = *procedural playbooks* (e.g., "launch playbook", "SEO brief", "win-back flow") —
  reusable how-to that encodes a role's craft.
- **Context** = what's in the window right now: the brief + retrieved memory, scoped per agent.

---

## Part 5 — How to approach it (build sequence)

**Don't build 10 agents.** Prove the *loop* with one role, then expand.

- **Phase 0 — Pick the wedge.** One role with clear ROI, clean data, copilot-tolerant. Best
  candidates: **Content & SEO** (role 3) or **Lifecycle** (role 6) — bounded data, high willingness
  to let an agent draft. Build: orchestrator + that 1 sub-agent + org memory + approval inbox +
  3–4 MCP connectors. *Success = the human approves agent proposals and outcomes get written back
  to memory.*
- **Phase 1 — Close the measurement loop.** ✅ *Shipped.* Analytics agent (role 8) measures
  outcomes, the reflection step distils a reusable lesson into per-role memory, and the
  orchestrator reports ROI. Metrics stubbed/injectable (GA4/GSC drop-in behind `MetricsProvider`);
  measurement is API-triggered (durable scheduling deferred to Phase 2-3).
- **Phase 2 — Add one adjacent vertical.** ✅ *Shipped.* Performance agent (role 5) next to
  Content/SEO + the Creative Studio (role 10) service; orchestrator now classifies/routes between
  verticals and arbitrates **shared budget** (blocks spend past the tenant cap across competing
  briefs) and **shared brand voice** (both verticals read it).
- **Phase 3 — Breadth + supervised autonomy.** ✅ *Shipped.* Added the Lifecycle vertical (role 6);
  per-tenant autonomy threshold so cheap/reversible/unblocked actions auto-ship (a lifecycle email
  ships itself; a paid campaign still needs a human); an append-only **audit log** (system vs human
  actor) through the graph + measurement; and a deterministic **eval harness** (golden scenarios for
  routing / guardrails / autonomy) runnable as `python -m agentic_marketing.evals`.
- **Cross-cutting from day 1:** per-tenant isolation, audit log, **eval harness** (golden tasks +
  outcome scoring), observability (Langfuse/LangSmith). These are the difference between a demo
  and a product.

**Sequencing principle:** *memory and measurement before breadth.* A second agent without the
analytics loop just makes more unverified output; the loop is what makes the org "learn."

---

## Verification (how to validate the design / first milestone)

This is a design doc, so "verification" = validating the architecture and the Phase-0 build:

1. **MECE check:** take 15 real marketing activities and confirm each maps to exactly one role
   owner (and that horizontals are only ever *services*). If any double-owns, the cut leaks.
2. **Memory loop test (Phase 0):** run a campaign brief → agent proposes → human approves →
   outcome recorded → reflection distills a lesson → next similar brief *retrieves that lesson*.
   If the second run doesn't show the learned context, the memory plane is broken.
3. **Isolation test:** two tenants, identical brief; confirm zero cross-tenant retrieval and
   separate credential scopes (attempt a cross-namespace read → must fail).
4. **Copilot guardrail test:** an over-budget or banned-claim action must be *blocked at proposal*,
   not just flagged after.
5. **Eval harness:** a fixed set of golden briefs scored on output quality + guardrail adherence,
   run on every orchestrator/sub-agent change to catch regressions.

---

## Decisions locked (Phase 0)

- **Wedge role:** **Content & SEO** (role 3) — bounded data, high tolerance for agent drafting,
  fast visible win. Swappable to Lifecycle without changing the scaffold's shape.
- **Memory plane:** wrap **Mem0** for now (prove the loop fast); build institutional memory
  in-house later (the moat).
- **Runtime:** **LangGraph** for orchestration — chosen for native **durable human-in-the-loop**
  (`interrupt()` + checkpointer: pause at approval, persist state, resume hours/days later across
  restarts) and long-running persistence, which are the make-or-break Phase 0 requirements.
  **Claude (Opus/Sonnet)** as the models; borrow the Claude Agent SDK **"skills"** concept as the
  playbook format. **Temporal** deferred to Phase 2–3 (only when campaigns span days at scale).
  **LangSmith/Langfuse** for observability + evals from day 1.
- **Initial connector catalog (Content/SEO wedge):** Google Search Console, GA4, a CMS
  (Webflow/Contentful), plus Slack/Gmail for the approval-notification surface — exposed via MCP.

## Repo scaffold (Phase 0)

`src/agentic_marketing/` with planes mapped to packages: `runtime/` (LangGraph graph, state,
checkpointer) · `orchestrator/` (CMO agent: decompose brief → route) · `agents/` (base +
`content_seo` wedge) · `memory/` (Mem0 wrapper, per-tenant namespacing) · `tools/` (MCP connector
registry) · `governance/` (ProposedAction model, guardrails, approval flow) · `api/` (FastAPI
approval inbox). The orchestrator graph: `orchestrator → content_seo → interrupt(approval) → end`,
with per-tenant memory + guardrails enforced before any ProposedAction is emitted.
