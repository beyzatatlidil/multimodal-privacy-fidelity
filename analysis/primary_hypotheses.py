"""Offline preliminary primary hypothesis analysis."""

from hashlib import sha256

from analysis.paired_contrasts import (
    paired_case_contrasts,
)

from analysis.inference import (
    paired_sign_flip,
    validate_seed,
)

from analysis.effect_estimation import (
    describe_effect,
    case_bootstrap_ci,
)

from analysis.multiplicity import holm_adjust

from analysis.reading_sensitivity import (
    reading_pass_sensitivity,
)


PRIMARY_METRICS = {
    "H1": {
        "metric": "placeholder_fraction",
        "condition": "D1",
        "direction": "image_minus_text",
    },
    "H2": {
        "metric": "unsupported_claim_rate",
        "condition": "D0",
        "direction": "text_minus_image",
    },
}


def derived_seed(seed, identifier):

    payload = f"{seed}:{identifier}".encode("utf-8")

    return int.from_bytes(
        sha256(payload).digest()[:8],
        "big",
    )


def run_primary_hypotheses(
    metric_rows,
    *,
    expected_case_ids,
    model_ids,
    hypothesis_variants,
    seed,
    expected_split="fixture",
    monte_carlo_draws=100000,
    bootstrap_draws=10000,
    reading_rows=None,
):
    """Run the planned four-test family on preliminary data.

    This is not the final confirmatory analysis entry point.
    """

    validate_seed(seed)

    if expected_split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    model_ids = tuple(model_ids)

    if len(model_ids) != 2 or len(set(model_ids)) != 2:
        raise ValueError("Exactly two distinct models required")

    if any(
        not isinstance(model, str) or not model.strip()
        for model in model_ids
    ):
        raise ValueError("Invalid model identifier")

    if set(hypothesis_variants) != {"H1", "H2"}:
        raise ValueError("Explicit variant scope required")

    scopes = {
        key: tuple(value)
        for key, value in hypothesis_variants.items()
    }

    metric_rows = list(metric_rows)
    case_ids = list(expected_case_ids)

    if reading_rows is not None:
        reading_rows = list(reading_rows)

    reports = {}
    raw_p_values = {}

    for hypothesis, specification in PRIMARY_METRICS.items():

        for model_id in model_ids:

            test_id = f"{hypothesis}::{model_id}"

            rows = [
                row for row in metric_rows
                if row["metric"] == specification["metric"]
            ]

            contrast = paired_case_contrasts(
                rows,
                expected_case_ids=case_ids,
                model_id=model_id,
                condition=specification["condition"],
                variants=scopes[hypothesis],
                direction=specification["direction"],
                expected_split=expected_split,
            )

            differences = [
                case["difference"]
                for case in contrast["case_differences"]
            ]

            test = paired_sign_flip(
                differences,
                seed=derived_seed(seed, test_id + ":test"),
                monte_carlo_draws=monte_carlo_draws,
            )

            interval = case_bootstrap_ci(
                differences,
                seed=derived_seed(seed, test_id + ":bootstrap"),
                draws=bootstrap_draws,
            )

            report = {
                "hypothesis": hypothesis,
                "model_id": model_id,
                "metric": specification["metric"],
                "contrast": contrast,
                "effect": describe_effect(differences),
                "sign_flip": test,
                "confidence_interval": interval,
            }

            if reading_rows is not None:

                sensitivity = reading_pass_sensitivity(
                    contrast,
                    reading_rows,
                )

                sensitivity_values = [
                    case["difference"]
                    for case in sensitivity["case_differences"]
                ]

                report["reading_sensitivity"] = {
                    "coverage": sensitivity,
                    "effect": describe_effect(
                        sensitivity_values
                    ),
                    "confidence_interval": case_bootstrap_ci(
                        sensitivity_values,
                        seed=derived_seed(
                            seed,
                            test_id + ":reading-bootstrap",
                        ),
                        draws=bootstrap_draws,
                    ),
                }

            reports[test_id] = report

            raw_p_values[test_id] = test["p_value"]

    correction = holm_adjust(raw_p_values)

    for test_id, report in reports.items():

        report["multiplicity"] = correction[
            "hypotheses"
        ][test_id]

    return {
        "analysis_version": "0.1.0",
        "analysis_stage": "preliminary_hypothesis_analysis",
        "split": expected_split,
        "seed": seed,
        "model_ids": list(model_ids),
        "hypothesis_variants": {
            key: list(value)
            for key, value in scopes.items()
        },
        "primary_test_count": 4,
        "multiplicity": correction,
        "hypotheses": reports,
        "eligible_for_final_analysis": False,
    }
