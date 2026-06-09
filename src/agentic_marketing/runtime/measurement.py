from __future__ import annotations

from ..agents.analytics import AnalyticsAgent
from ..memory.store import MemoryStore
from ..models import OutcomeReport, ProposedAction, Verdict
from ..tools.metrics import MetricsProvider, StubMetricsProvider
from .audit import AuditLog
from .ledger import OutcomeLedger


class MeasurementService:
    """Drives the measurement half of the loop: measure shipped actions, then
    reflect each outcome into a reusable lesson written back to memory.
    """

    def __init__(
        self,
        ledger: OutcomeLedger,
        analytics: AnalyticsAgent,
        memory: MemoryStore,
        audit: AuditLog | None = None,
    ) -> None:
        self.ledger = ledger
        self.analytics = analytics
        self.memory = memory
        self.audit = audit

    def measure_brief(
        self,
        brief_id: str,
        injected: tuple[float, float] | None = None,
        provider: MetricsProvider | None = None,
    ) -> list[OutcomeReport]:
        reports: list[OutcomeReport] = []
        for entry in self.ledger.for_brief(brief_id):
            if entry.measured:
                continue
            use_provider = provider
            if injected is not None:
                metric = entry.action.success_metric or "unknown"
                use_provider = StubMetricsProvider({(entry.action.tenant_id, metric): injected})
            report = self.analytics.measure(entry, provider=use_provider)
            self.ledger.record(report)
            self._reflect(report, entry.action)
            if self.audit is not None:
                self.audit.record(
                    report.tenant_id, report.brief_id, "measured",
                    action_id=report.action_id, metric=report.metric,
                    verdict=report.verdict.value, lift_pct=report.lift_pct,
                )
            reports.append(report)
        return reports

    def _reflect(self, report: OutcomeReport, action: ProposedAction) -> None:
        lesson = self._lesson(report, action)
        # Write under the ORIGINATING agent's role scope so the next similar
        # brief for this tenant retrieves it — this is where the loop closes.
        self.memory.remember(
            report.tenant_id,
            lesson,
            role=report.role,
            metadata={
                "kind": "lesson",
                "brief_id": report.brief_id,
                "metric": report.metric,
                "verdict": report.verdict.value,
                "lift_pct": report.lift_pct,
            },
        )

    @staticmethod
    def _lesson(report: OutcomeReport, action: ProposedAction) -> str:
        verb = {
            Verdict.win: "worked",
            Verdict.loss: "underperformed",
            Verdict.neutral: "was flat",
        }[report.verdict]
        return (
            f"Lesson [{report.verdict.value}] for '{action.summary}': "
            f"this {report.role} play {verb} "
            f"({report.metric} {report.lift_pct:+.1f}% over {report.window_days}d). "
            "Weight similar plays accordingly next time."
        )
