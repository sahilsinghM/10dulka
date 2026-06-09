"""Phase 1 tests: Analytics agent + the closed measurement/learning loop.

Pure-logic tests run offline; the full-loop test skips if langgraph is absent."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from agentic_marketing.agents.analytics import AnalyticsAgent
from agentic_marketing.agents.content_seo import ContentSeoAgent
from agentic_marketing.memory.store import MemoryStore
from agentic_marketing.models import Brief, ProposedAction, Verdict
from agentic_marketing.orchestrator.cmo_agent import Orchestrator
from agentic_marketing.runtime.ledger import OutcomeLedger
from agentic_marketing.runtime.measurement import MeasurementService
from agentic_marketing.tools.metrics import StubMetricsProvider


def _shipped_action(tenant="t1", brief_id="b1", metric="organic_sessions") -> ProposedAction:
    return ProposedAction(
        tenant_id=tenant,
        brief_id=brief_id,
        role="content_seo",
        action="publish_content",
        summary="Publish SEO article for: best crm",
        rationale="r",
        projected_impact="i",
        success_metric=metric,
        measure_after_days=90,
    )


def test_analytics_verdicts():
    agent = AnalyticsAgent()
    ledger = OutcomeLedger()
    entry = ledger.enqueue(_shipped_action(), datetime.now(timezone.utc))

    win = agent.measure(entry, StubMetricsProvider({("t1", "organic_sessions"): (100.0, 130.0)}))
    assert win.verdict == Verdict.win and win.lift_pct == 30.0

    flat = agent.measure(entry, StubMetricsProvider({("t1", "organic_sessions"): (100.0, 103.0)}))
    assert flat.verdict == Verdict.neutral

    loss = agent.measure(entry, StubMetricsProvider({("t1", "organic_sessions"): (100.0, 80.0)}))
    assert loss.verdict == Verdict.loss


def test_ledger_isolation_and_query():
    ledger = OutcomeLedger()
    ledger.enqueue(_shipped_action(tenant="t1", brief_id="bA"), datetime.now(timezone.utc))
    ledger.enqueue(_shipped_action(tenant="t2", brief_id="bB"), datetime.now(timezone.utc))

    assert len(ledger.pending("t1")) == 1
    assert all(e.action.tenant_id == "t1" for e in ledger.pending("t1"))
    assert len(ledger.for_brief("bA")) == 1


def test_reflection_writes_lesson_under_originating_role():
    memory = MemoryStore()
    ledger = OutcomeLedger()
    svc = MeasurementService(ledger, AnalyticsAgent(memory), memory)
    ledger.enqueue(_shipped_action(brief_id="bX"), datetime.now(timezone.utc))

    reports = svc.measure_brief("bX", injected=(100.0, 140.0))
    assert reports and reports[0].verdict == Verdict.win

    # Lesson lands under content_seo (the originating role) for tenant t1...
    lessons = memory.recall("t1", "best crm", role="content_seo")
    assert any("Lesson" in str(item) for item in lessons)
    # ...and is not leaked to a different role scope.
    assert memory.recall("t1", "best crm", role="analytics") == []


def test_orchestrator_roi_report():
    memory = MemoryStore()
    ledger = OutcomeLedger()
    svc = MeasurementService(ledger, AnalyticsAgent(memory), memory)
    ledger.enqueue(_shipped_action(brief_id="b1"), datetime.now(timezone.utc))
    svc.measure_brief("b1", injected=(100.0, 120.0))

    report = Orchestrator().report("t1", ledger)
    assert report["measured"] == 1
    assert report["verdicts"]["win"] == 1
    assert report["avg_lift_pct"] == 20.0


def test_full_compounding_loop():
    """Design verification #2: ship -> measure -> reflect -> next brief learns."""
    pytest.importorskip("langgraph")
    from langgraph.types import Command

    from agentic_marketing.runtime.graph import build_graph

    memory = MemoryStore()
    ledger = OutcomeLedger()
    graph = build_graph(memory=memory, ledger=ledger)

    # Brief 1: propose -> human approves -> shipped -> enqueued for measurement.
    b1 = Brief(tenant_id="t1", goal="best crm for startups")
    cfg = {"configurable": {"thread_id": b1.id}}
    graph.invoke({"tenant_id": "t1", "brief": b1.model_dump(mode="json")}, cfg)
    graph.invoke(Command(resume={"action_id": "x", "decision": "approve"}), cfg)
    entries = ledger.for_brief(b1.id)
    assert entries and not entries[0].measured

    # Measure a winning outcome -> reflection lesson written to content_seo memory.
    svc = MeasurementService(ledger, AnalyticsAgent(memory), memory)
    outcomes = svc.measure_brief(b1.id, injected=(100.0, 150.0))
    assert outcomes[0].verdict == Verdict.win

    # Brief 2 (similar goal): the agent's draft now surfaces the learned lesson.
    b2 = Brief(tenant_id="t1", goal="best crm for startups in 2026")
    result = ContentSeoAgent(memory).run(b2)
    assert "Lesson" in result.draft
