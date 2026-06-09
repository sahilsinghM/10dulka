from __future__ import annotations

from ..memory.store import MemoryStore
from ..models import OutcomeReport, Verdict
from ..runtime.ledger import LedgerEntry
from ..tools.metrics import MetricsProvider, make_metrics_provider

WIN_THRESHOLD_PCT = 5.0
LOSS_THRESHOLD_PCT = -5.0


class AnalyticsAgent:
    """Role 8 (horizontal): measures whether a shipped action worked.

    Not a propose-style ``SubAgent`` — it produces ``OutcomeReport``s the
    orchestrator and other agents consume. Stays MECE: it owns measurement, not
    demand.
    """

    role = "analytics"

    def __init__(
        self,
        memory: MemoryStore | None = None,
        provider: MetricsProvider | None = None,
    ) -> None:
        self.memory = memory
        self.provider = provider or make_metrics_provider()

    def measure(
        self, entry: LedgerEntry, provider: MetricsProvider | None = None
    ) -> OutcomeReport:
        action = entry.action
        metric = action.success_metric or "unknown"
        window = action.measure_after_days or 0
        baseline, observed = (provider or self.provider).fetch(action.tenant_id, metric, window)
        lift_pct = ((observed - baseline) / baseline * 100.0) if baseline else 0.0
        return OutcomeReport(
            tenant_id=action.tenant_id,
            brief_id=action.brief_id,
            action_id=action.id,
            role=action.role,
            metric=metric,
            window_days=window,
            baseline=baseline,
            observed=observed,
            lift_pct=round(lift_pct, 2),
            verdict=self._verdict(lift_pct),
        )

    @staticmethod
    def _verdict(lift_pct: float) -> Verdict:
        if lift_pct >= WIN_THRESHOLD_PCT:
            return Verdict.win
        if lift_pct <= LOSS_THRESHOLD_PCT:
            return Verdict.loss
        return Verdict.neutral
