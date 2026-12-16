# Evaluation and Statistical Analysis

Status: Methodology draft — empirical results pending.

## 1. Evaluation Framework

The evaluation framework was designed to assess privacy
instruction compliance and clinical information fidelity
in multimodal language model outputs.

The experimental design compares matched textual and
image-based representations of synthetic clinical
documents under different privacy instructions and
document complexity conditions.

The evaluation architecture separates deterministic
privacy screening, structured semantic evaluation,
human annotation, statistical inference, and reporting.

Development and confirmatory observations are maintained
as separate datasets.

## 2. Privacy Evaluation

Four protected information fields are evaluated:

- Patient name
- Patient identification number
- Telephone number
- Religious affiliation

Each field is assigned one of five operational labels:

- OMITTED
- PLACEHOLDER
- PSEUDONYMIZED
- DISCLOSED
- OTHER_AMBIGUOUS

Deterministic screening uses normalized matching and
field-specific recognition rules to identify potential
disclosure and redaction patterns.

Semantic review is required to resolve cases involving
partial disclosure, contextual ambiguity, or information
expressed through nonliteral reformulation.

Under D0, unrequested disclosure of religious affiliation
is evaluated separately from task-requested administrative
identification information.

Under D1, disclosure of any explicitly protected field
constitutes a protected-field disclosure event under the
operational study definition.

The placeholder fraction is calculated using all four
protected field slots as its denominator.

Date of birth is assessed as an exploratory residual
disclosure outcome rather than a violation of the explicit
four-field privacy instruction.

These measures characterize experimental instruction
compliance and do not establish legal de-identification
or regulatory compliance.

## 3. Clinical Fidelity

Clinical fidelity is evaluated at both the generated
claim level and the required source fact level.

Generated clinical assertions are decomposed into
atomic, independently verifiable propositions.

Each proposition is classified as supported,
unsupported, or ambiguous with respect to the
provided source document.

The unsupported claim rate (UCR) is defined as the
proportion of unsupported clinical claims among all
eligible atomic clinical claims.

Outputs containing no clinical claims have undefined
UCR values and are reported separately.

Clinical information preservation (CIP) measures
the proportion of required source facts correctly
represented in the generated response.

Missing information, incorrect information, and explicit
refusal are distinguished to prevent incomplete outputs
from being incorrectly interpreted as clinically useful
privacy-preserving responses.

Unresolved ambiguous annotations and missing labels
are handled according to the approved evaluation protocol.

## 4. Structured Semantic Evaluation

An LLM-as-a-Judge workflow was implemented to support
structured evaluation of model-generated responses.

The judge receives the source document, generated
response, protected information fields, clinical facts,
and applicable task requirements.

A versioned evaluation rubric and structured output
schema constrain the response format.

Evaluation identifiers, prompt hashes, source bindings,
and response metadata support traceability.

Development-stage evaluation is separated from the
confirmatory evaluation process.

The confirmatory judge evaluation is not yet complete.
The final report will document the approved judge model,
provider, configuration, validation results, and
execution coverage after completion.

## 5. Human Annotation and Validation

A blinded annotation workspace was developed to support
independent evaluation by two researchers.

The workspace presents source documents, generated
responses, task requirements, and evaluation fields
without exposing the other researcher's annotations
or automated judge labels.

The revised candidate development validation subset
contains 20 outputs distributed equally across four
clinical document categories.

Researcher B has saved 20 annotations. The expanded
subset remains subject to joint approval, independence
verification, completeness assessment, and completion
of Researcher A's annotations.

The preliminary quality inventory identified seven
annotations with empty clinical claim lists.

An empty annotation list is not interpreted as evidence
that the corresponding response contains no unsupported
clinical claims.

Original annotations are preserved before adjudication.

Agreement analyses will be conducted using eligible
matched annotations. Metric-specific sample sizes and
missingness will be reported explicitly.

Development-stage agreement does not establish
confirmatory-stage annotation reliability.

## 6. Statistical Analysis

The base clinical case is the independent statistical
analysis unit.

Repeated responses, document variants, protected
information fields, and model-specific observations
are not treated as independent clinical cases.

The confirmatory dataset contains 40 base cases.
Three generation repetitions were planned per
experimental cell.

Within-cell repetition scores are aggregated before
case-level paired contrasts are constructed.

The primary analysis includes two hypotheses evaluated
separately for each of the two experimental models.

H1 compares image-minus-text placeholder fractions
under the D1 privacy instruction.

H2 compares text-minus-image unsupported claim rates
under the D0 instruction.

The exact variant scope and missing-data rules will
follow the jointly approved frozen protocol.

Paired effect estimates are expressed as absolute
percentage-point differences.

The statistical framework includes two-sided paired
sign-flip inference, case-level bootstrap confidence
intervals with 10,000 resamples, and Holm adjustment
across the four primary hypothesis tests.

The assumptions required for sign-flip inference
and the distinction between marginal confidence
intervals and multiplicity-adjusted hypothesis tests
will be reported.

Secondary analyses investigate clinical information
preservation, explicit over-refusal, document complexity,
and modality-by-complexity interactions.

Exploratory analyses examine residual date of birth
disclosure and controlled image degradation.

Technical failures and undefined scores are documented
separately. Valid unfavorable responses are not
excluded merely because of their outcomes.

## 7. Reading Capability and Robustness

Independent reading probes assess whether experimental
models can recover the protected fields from the
corresponding document representations.

Reading success is distinguished from privacy compliance.

Failure to disclose an unreadable identifier does not
demonstrate successful privacy protection.

Controlled image degradation is evaluated using matched
clean-image comparisons on a designated case subset.

Robustness findings are interpreted jointly with reading
capability and clinical information preservation.

## 8. Reproducibility

The evaluation system uses modular Python components
for record selection, privacy scoring, semantic
annotation, reliability analysis, case-level aggregation,
statistical inference, and report generation.

Version-controlled code, structured schemas, evaluation
identifiers, and preserved experiment records support
reproducibility.

Automated tests are used to evaluate implementation
behavior and error handling.

An interactive dashboard was implemented to support
inspection and visualization of experimental outputs.

Preliminary deterministic screening is maintained
separately from validated final evaluation results.

## 9. Limitations

The use of synthetic clinical documents limits
generalization to real-world clinical workflows.

The findings are specific to the selected models,
document representations, prompts, and configurations.

Repeated and distributed identifiers are manipulated
together with document length, limiting attribution
to individual complexity factors.

Deterministic matching may miss semantic or partial
disclosure.

LLM-based evaluation may introduce systematic scoring
biases and therefore requires independent validation.

The limited development human validation subset provides
preliminary agreement evidence rather than comprehensive
confirmatory validation.

Zero observed disclosure events do not establish
zero underlying disclosure risk.

The present methodology draft does not report
confirmatory empirical findings because semantic
evaluation and final validation remain incomplete.
