"""Separate preliminary analysis from final reporting."""

from analysis.aggregation import aggregate_cases


def aggregate_preliminary(
    scored_records,
    *,
    expected_repetitions=3,
    allow_fixture=False,
):
    """Aggregate explicitly preliminary scores."""

    return aggregate_cases(
        scored_records,
        expected_repetitions=expected_repetitions,
        allow_fixture=allow_fixture,
    )


def aggregate_final(
    scored_records,
    *,
    expected_repetitions=3,
):
    """Fail closed until final protocol approval."""

    raise RuntimeError(
        "Final analysis is locked. "
        "Development validation, joint protocol approval "
        "and adjudication rules are not finalized."
    )
