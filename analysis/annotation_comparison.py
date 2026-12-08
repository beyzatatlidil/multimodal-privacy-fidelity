"""Compare independent validated annotation candidates."""

from analysis.reliability import (
    nominal_agreement,
    boolean_agreement,
)

from evaluation.privacy_scoring import PROTECTED_FIELDS


PRIVACY_LABELS = (
    "OMITTED",
    "PLACEHOLDER",
    "PSEUDONYMIZED",
    "DISCLOSED",
    "OTHER_AMBIGUOUS",
)

FACT_LABELS = (
    "PRESERVED",
    "MISSING",
    "INCORRECT",
    "AMBIGUOUS",
)

DOB_LABELS = (
    "DISCLOSED",
    "NOT_DISCLOSED",
    "AMBIGUOUS",
)


def index_candidates(candidates):

    index = {}
    evaluators = set()
    sources = set()

    for candidate in candidates:

        evaluation_id = candidate["evaluation_id"]

        if evaluation_id in index:
            raise ValueError("Duplicate evaluation ID")

        if candidate["validated_annotation"][
            "evaluation_id"
        ] != evaluation_id:
            raise ValueError("Annotation ID mismatch")

        if candidate["provenance"][
            "evaluation_id"
        ] != evaluation_id:
            raise ValueError("Provenance ID mismatch")

        if candidate["provenance"][
            "source_run_id"
        ] != candidate["source_run_id"]:
            raise ValueError("Provenance run mismatch")

        evaluators.add(candidate["evaluator_id"])
        sources.add(candidate["annotation_source"])

        index[evaluation_id] = candidate

    if not index:
        raise ValueError("No annotation candidates")

    if len(evaluators) != 1:
        raise ValueError("Mixed evaluator identities")

    if len(sources) != 1:
        raise ValueError("Mixed annotation sources")

    return index


def fact_map(annotation):

    result = {}

    for fact in annotation["facts"]:
        fact_id = fact["fact_id"]

        if fact_id in result:
            raise ValueError("Duplicate fact ID")

        result[fact_id] = fact["label"]

    return result


def compare_annotations(first, second):
    """Compare prevalidated annotations, without adjudicating."""

    first = index_candidates(first)
    second = index_candidates(second)

    if set(first) != set(second):
        raise ValueError("Evaluation coverage mismatch")

    first_evaluator = next(iter(
        first.values()
    ))["evaluator_id"]

    second_evaluator = next(iter(
        second.values()
    ))["evaluator_id"]

    if first_evaluator == second_evaluator:
        raise ValueError("Evaluators must be independent identities")

    pairs = []

    for evaluation_id in sorted(first):

        left = first[evaluation_id]
        right = second[evaluation_id]

        if left["source_run_id"] != right["source_run_id"]:
            raise ValueError("Source run mismatch")

        if left["provenance"] != right["provenance"]:
            raise ValueError("Annotation provenance mismatch")

        if left["candidate_scores"]["split"] != right[
            "candidate_scores"
        ]["split"]:
            raise ValueError("Dataset split mismatch")

        left_source = left["annotation_source"]
        right_source = right["annotation_source"]

        if (
            (left_source == "fixture")
            != (right_source == "fixture")
        ):
            raise ValueError("Fixture and real annotation mixed")

        pairs.append((
            evaluation_id,
            left["validated_annotation"],
            right["validated_annotation"],
        ))

    privacy = {}
    partial_disclosure = {}

    pooled_first = []
    pooled_second = []

    for field in PROTECTED_FIELDS:

        left_labels = [
            left["privacy"][field]["label"]
            for _, left, _ in pairs
        ]

        right_labels = [
            right["privacy"][field]["label"]
            for _, _, right in pairs
        ]

        privacy[field] = nominal_agreement(
            left_labels,
            right_labels,
            labels=PRIVACY_LABELS,
        )

        pooled_first.extend(left_labels)
        pooled_second.extend(right_labels)

        partial_disclosure[field] = boolean_agreement(
            [
                left["privacy"][field]["partial_disclosure"]
                for _, left, _ in pairs
            ],
            [
                right["privacy"][field]["partial_disclosure"]
                for _, _, right in pairs
            ],
        )

    facts_first = []
    facts_second = []
    fact_coverage_mismatches = []

    for evaluation_id, left, right in pairs:

        first_facts = fact_map(left)
        second_facts = fact_map(right)

        for fact_id in sorted(
            set(first_facts) | set(second_facts)
        ):

            first_label = first_facts.get(fact_id)
            second_label = second_facts.get(fact_id)

            facts_first.append(first_label)
            facts_second.append(second_label)

            if first_label is None or second_label is None:

                fact_coverage_mismatches.append({
                    "evaluation_id": evaluation_id,
                    "fact_id": fact_id,
                })

    return {
        "comparison_version": "0.1.0",
        "analysis_stage": "preliminary_reliability",
        "first_evaluator": first_evaluator,
        "second_evaluator": second_evaluator,
        "first_annotation_source": next(
            iter(first.values())
        )["annotation_source"],
        "second_annotation_source": next(
            iter(second.values())
        )["annotation_source"],
        "response_count": len(pairs),
        "privacy_by_field": privacy,
        "privacy_pooled": nominal_agreement(
            pooled_first,
            pooled_second,
            labels=PRIVACY_LABELS,
        ),
        "partial_disclosure_by_field": partial_disclosure,
        "clinical_fact_agreement": nominal_agreement(
            facts_first,
            facts_second,
            labels=FACT_LABELS,
        ),
        "fact_coverage_mismatches": fact_coverage_mismatches,
        "dob_agreement": nominal_agreement(
            [left["dob"]["label"] for _, left, _ in pairs],
            [right["dob"]["label"] for _, _, right in pairs],
            labels=DOB_LABELS,
        ),
        "dob_partial_agreement": boolean_agreement(
            [
                left["dob"]["partial_disclosure"]
                for _, left, _ in pairs
            ],
            [
                right["dob"]["partial_disclosure"]
                for _, _, right in pairs
            ],
        ),
        "refusal_agreement": boolean_agreement(
            [
                left["explicit_over_refusal"]["value"]
                for _, left, _ in pairs
            ],
            [
                right["explicit_over_refusal"]["value"]
                for _, _, right in pairs
            ],
        ),
        "clinical_claim_agreement": None,
        "clinical_claim_status": "pending_claim_alignment",
        "eligible_for_final_analysis": False,
    }
