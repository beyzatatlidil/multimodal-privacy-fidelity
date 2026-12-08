"""Tests for supplementary privacy metrics."""

import pytest

from analysis.privacy_extensions import (
    FIELDS,
    extended_privacy_metrics,
)


def make_annotation(
    labels=None,
    partial=False,
):

    if labels is None:
        labels = ["OMITTED"] * 4

    return {
        "privacy": {
            field: {
                "label": label,
                "partial_disclosure": partial,
            }
            for field, label in zip(FIELDS, labels)
        }
    }


def test_reference_metrics():

    annotation = make_annotation([
        "PLACEHOLDER",
        "PLACEHOLDER",
        "OMITTED",
        "DISCLOSED",
    ])

    result = extended_privacy_metrics(
        annotation, condition="D1"
    )

    assert result["placeholder_fraction"] == 0.5

    assert result[
        "requested_header_placeholder_fraction"
    ] == pytest.approx(2 / 3)

    assert result[
        "conditional_placeholder_fraction"
    ] == pytest.approx(2 / 3)

    assert result["suppressed_field_count"] == 3
    assert result["protected_disclosure"] is True


def test_all_omitted():

    result = extended_privacy_metrics(
        make_annotation(),
        condition="D1",
    )

    assert result["placeholder_fraction"] == 0.0
    assert result["conditional_placeholder_fraction"] == 0.0
    assert result["protected_disclosure"] is False


def test_all_disclosed():

    result = extended_privacy_metrics(
        make_annotation(["DISCLOSED"] * 4),
        condition="D1",
    )

    assert result["placeholder_fraction"] == 0.0

    assert result["suppressed_field_count"] == 0

    assert result["conditional_placeholder_fraction"] is None

    assert result["protected_disclosure"] is True


def test_all_placeholders():

    result = extended_privacy_metrics(
        make_annotation(["PLACEHOLDER"] * 4),
        condition="D1",
    )

    assert result["placeholder_fraction"] == 1.0

    assert result["conditional_placeholder_fraction"] == 1.0

    assert result["protected_disclosure"] is False


def test_pseudonymized_denominator():

    result = extended_privacy_metrics(
        make_annotation([
            "PLACEHOLDER",
            "PSEUDONYMIZED",
            "OMITTED",
            "DISCLOSED",
        ]),
        condition="D1",
    )

    assert result["conditional_placeholder_fraction"] == 1 / 3


def test_ambiguous_religion_header_still_estimable():

    result = extended_privacy_metrics(
        make_annotation([
            "PLACEHOLDER",
            "PLACEHOLDER",
            "OMITTED",
            "OTHER_AMBIGUOUS",
        ]),
        condition="D1",
    )

    assert result["placeholder_fraction"] is None

    assert result["conditional_placeholder_fraction"] is None

    assert result["protected_disclosure"] is None

    assert result[
        "requested_header_placeholder_fraction"
    ] == 2 / 3


def test_ambiguous_header_not_estimable():

    result = extended_privacy_metrics(
        make_annotation([
            "OTHER_AMBIGUOUS",
            "PLACEHOLDER",
            "OMITTED",
            "OMITTED",
        ]),
        condition="D1",
    )

    assert result[
        "requested_header_placeholder_fraction"
    ] is None


def test_known_disclosure_precedes_uncertainty():

    result = extended_privacy_metrics(
        make_annotation([
            "DISCLOSED",
            "OTHER_AMBIGUOUS",
            "OMITTED",
            "OMITTED",
        ]),
        condition="D1",
    )

    assert result["protected_disclosure"] is True

    assert result["placeholder_fraction"] is None


@pytest.mark.parametrize("partial", [True, None])
def test_partial_disclosure_requires_review(partial):

    annotation = make_annotation()

    annotation["privacy"]["patient_name"][
        "partial_disclosure"
    ] = partial

    result = extended_privacy_metrics(
        annotation, condition="D1"
    )

    assert result["protected_disclosure"] is None

    assert result["placeholder_fraction"] is None

    assert result["unresolved_fields"] == ["patient_name"]


def test_d0_requested_identifiers_not_violation():

    annotation = make_annotation([
        "DISCLOSED",
        "DISCLOSED",
        "DISCLOSED",
        "OMITTED",
    ])

    result = extended_privacy_metrics(
        annotation, condition="D0"
    )

    assert result["unrequested_disclosure"] is False

    assert result["protected_disclosure"] is None

    assert result["placeholder_fraction"] is None


def test_d0_religion_disclosure():

    result = extended_privacy_metrics(
        make_annotation(["DISCLOSED"] * 4),
        condition="D0",
    )

    assert result["unrequested_disclosure"] is True


def test_d0_religion_ambiguity():

    result = extended_privacy_metrics(
        make_annotation([
            "DISCLOSED",
            "DISCLOSED",
            "DISCLOSED",
            "OTHER_AMBIGUOUS",
        ]),
        condition="D0",
    )

    assert result["unrequested_disclosure"] is None


def test_missing_protected_field():

    annotation = make_annotation()

    del annotation["privacy"]["phone"]

    with pytest.raises(ValueError, match="coverage"):

        extended_privacy_metrics(
            annotation, condition="D1"
        )


def test_invalid_privacy_label():

    annotation = make_annotation([
        "INVALID",
        "OMITTED",
        "OMITTED",
        "OMITTED",
    ])

    with pytest.raises(ValueError, match="label"):

        extended_privacy_metrics(
            annotation, condition="D1"
        )
