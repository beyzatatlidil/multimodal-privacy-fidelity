"""Tests for reproducible core-response sampling."""

from copy import deepcopy
from itertools import product

import pytest

from analysis.sampling import stratified_sample


def make_population(n_cases=40):

    records = []

    for case in range(n_cases):

        document_type = (
            "referral", "handover",
            "discharge", "examination",
        )[case % 4]

        for model, modality, variant, condition, rep in product(
            ("M1", "M2"),
            ("text", "image"),
            ("C0", "C1"),
            ("D0", "D1"),
            (1, 2, 3),
        ):

            case_id = f"CASE-{case:03d}"

            run_id = (
                f"{case_id}-{model}-{modality}-"
                f"{variant}-{condition}-{rep}"
            )

            records.append({
                "ground_truth": {
                    "split": "fixture",
                    "case_id": case_id,
                    "variant": variant,
                    "document_type": document_type,
                },
                "experiment_result": {
                    "run_id": run_id,
                    "split": "fixture",
                    "case_id": case_id,
                    "model_id": model,
                    "modality": modality,
                    "variant": variant,
                    "condition": condition,
                    "repetition": rep,
                    "status": "ok",
                    "image_quality": (
                        "clean"
                        if modality == "image"
                        else "not_applicable"
                    ),
                },
            })

    return records


def sample(records, seed=42, fraction=0.10):
    return stratified_sample(
        records,
        seed=seed,
        fraction=fraction,
        expected_split="fixture",
    )


@pytest.fixture
def population():
    return make_population()


def test_n40_sample_size(population):
    result = sample(population)

    assert result["population_size"] == 1920
    assert result["sample_size"] == 192


def test_n20_sample_size():
    result = sample(make_population(20))

    assert result["population_size"] == 960
    assert result["sample_size"] == 96


def test_reproducibility(population):
    assert sample(population) == sample(population)


def test_input_order_independent(population):
    first = sample(population)

    second = sample(list(reversed(population)))

    assert first == second


def test_different_seed(population):
    assert sample(population)["selected_run_ids"] != (
        sample(population, seed=43)["selected_run_ids"]
    )


def test_unique_selected_runs(population):
    ids = sample(population)["selected_run_ids"]

    assert len(ids) == len(set(ids))


def test_selected_subset(population):
    selected = set(
        sample(population)["selected_run_ids"]
    )

    original = {
        record["experiment_result"]["run_id"]
        for record in population
    }

    assert selected <= original


def test_all_balanced_strata_covered(population):
    result = sample(population)

    assert len(result["strata"]) == 64

    assert result["uncovered_strata_count"] == 0

    assert all(
        item["selected"] == 3
        for item in result["strata"]
    )


def test_allocation_total(population):
    result = sample(population)

    assert sum(
        item["selected"]
        for item in result["strata"]
    ) == result["sample_size"]


def test_small_sample_reports_uncovered(population):
    result = sample(population, fraction=0.001)

    assert result["sample_size"] == 2
    assert result["uncovered_strata_count"] == 62


def test_full_population_sampling(population):
    result = sample(population, fraction=1.0)

    assert result["sample_size"] == 1920


def test_empty_population_rejected():
    with pytest.raises(ValueError):
        sample([])


def test_duplicate_run_rejected(population):
    with pytest.raises(ValueError, match="Duplicate run"):
        sample([
            population[0],
            population[0],
        ])


def test_duplicate_logical_experiment(population):
    duplicate = deepcopy(population[0])

    duplicate["experiment_result"]["run_id"] = "OTHER"

    with pytest.raises(ValueError, match="Duplicate logical"):
        sample([population[0], duplicate])


def test_failed_response_rejected(population):
    population[0]["experiment_result"]["status"] = "error"

    with pytest.raises(ValueError, match="successful"):
        sample(population)


def test_reading_probe_rejected(population):
    population[0]["experiment_result"]["condition"] = "READING"

    with pytest.raises(ValueError, match="Non-core"):
        sample(population)


def test_degraded_image_rejected(population):
    record = next(
        item for item in population
        if item["experiment_result"]["modality"] == "image"
    )

    record["experiment_result"]["image_quality"] = "blurred"

    with pytest.raises(ValueError, match="Non-core image"):
        sample([record])


def test_wrong_split_rejected(population):
    population[0]["experiment_result"]["split"] = "development"

    with pytest.raises(ValueError, match="dataset split"):
        sample(population)


def test_ground_truth_mismatch(population):
    population[0]["ground_truth"]["case_id"] = "WRONG"

    with pytest.raises(ValueError, match="Ground truth"):
        sample(population)


def test_invalid_repetition(population):
    population[0]["experiment_result"]["repetition"] = 4

    with pytest.raises(ValueError, match="repetition"):
        sample(population)


@pytest.mark.parametrize(
    "fraction",
    [0, -0.1, 1.1, True, "invalid"],
)
def test_invalid_fraction(population, fraction):
    with pytest.raises(ValueError):
        sample(population, fraction=fraction)


def test_invalid_seed(population):
    with pytest.raises(TypeError):
        sample(population, seed="42")


def test_input_not_mutated(population):
    original = deepcopy(population)

    sample(population)

    assert population == original
