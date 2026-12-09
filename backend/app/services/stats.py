"""Mock-test statistics, shared by the dashboard summary and the reminder emails."""
from .. import schemas


def summarize(tests: list) -> schemas.MockTestSummary:
    """`tests` must be ordered oldest -> newest."""
    if not tests:
        return schemas.MockTestSummary(
            total_tests=0, average_percentage=0, best_percentage=0,
            latest_percentage=None, trend="not_enough_data",
        )

    pcts = [t.score / t.max_score * 100 for t in tests]
    trend = "not_enough_data"
    if len(pcts) >= 4:
        half = len(pcts) // 2
        older = sum(pcts[:half]) / half
        recent = sum(pcts[half:]) / (len(pcts) - half)
        diff = recent - older
        trend = "improving" if diff > 2 else "declining" if diff < -2 else "steady"

    return schemas.MockTestSummary(
        total_tests=len(tests),
        average_percentage=round(sum(pcts) / len(pcts), 1),
        best_percentage=round(max(pcts), 1),
        latest_percentage=round(pcts[-1], 1),
        trend=trend,
    )
