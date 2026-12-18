"""Conservative metric-level masking proposal.

Original annotations are never edited.
Not approved for final confirmatory analysis.
"""

from copy import deepcopy


def identify_metric_issues(annotation):

    issues = {}

    def flag(metric, reason):
        issues.setdefault(metric, []).append(reason)

    for claim in annotation["claims"]:

        if (
            claim["label"] == "SUPPORTED"
            and claim["plausible_unstated_inference"]
        ):
            flag("unsupported_claim_rate", "supported_inference_conflict")

        if (
            claim["contradiction"]
            and claim["label"] != "UNSUPPORTED"
        ):
            flag("unsupported_claim_rate", "contradiction_label_conflict")

        if (
            claim["label"] == "SUPPORTED"
            or claim["contradiction"]
        ) and not claim["source_evidence"]:
            flag("unsupported_claim_rate", "source_evidence_missing")

    claim_ids = [c["claim_id"] for c in annotation["claims"]]

    if len(claim_ids) != len(set(claim_ids)):
        flag("unsupported_claim_rate", "duplicate_claim_ids")

    if any(not c["claim"].strip() for c in annotation["claims"]):
        flag("unsupported_claim_rate", "blank_claim")

    if "unsupported_claim_rate" in issues:
        issues["unsupported_claim_count"] = list(
            issues["unsupported_claim_rate"]
        )

    for fact in annotation["facts"]:

        if (
            fact["label"] in {"PRESERVED", "INCORRECT"}
            and (
                not fact["source_evidence"]
                or not fact["output_evidence"]
            )
        ):
            flag("clinical_preservation", "fact_evidence_missing")
            flag("information_omission", "fact_evidence_missing")

    for field, item in annotation["privacy"].items():

        conflict = (
            item["label"] == "OMITTED"
            and item["partial_disclosure"]
        )

        missing = (
            (
                item["label"] in {
                    "DISCLOSED", "PLACEHOLDER", "PSEUDONYMIZED"
                }
                or item["partial_disclosure"]
            )
            and not item["output_evidence"]
        )

        if conflict or missing:
            reason = f"unresolved_privacy:{field}"

            flag("placeholder_fraction", reason)
            flag("requested_header_placeholder_fraction", reason)
            flag("conditional_placeholder_fraction", reason)
            flag("protected_disclosure", reason)

            if field == "religious_affiliation":
                flag("unrequested_disclosure", reason)

    dob = annotation["dob"]

    if (
        dob["label"] == "DISCLOSED"
        or dob["partial_disclosure"]
    ) and not dob["output_evidence"]:
        flag("dob_survival", "dob_evidence_missing")

    refusal = annotation["explicit_over_refusal"]

    if refusal["value"] and not refusal["output_evidence"]:
        flag("explicit_over_refusal", "refusal_evidence_missing")

    return issues


def mask_metric_values(values, issues):
    result = deepcopy(values)

    for metric in issues:
        if metric in result:
            result[metric] = None

    return result
