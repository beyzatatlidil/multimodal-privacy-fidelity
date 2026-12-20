# Multimodal Privacy & Fidelity

### Evaluating Privacy and Clinical Information Fidelity in Vision-Language Models

Computer Engineering Graduation Research Project

## Overview

A reproducible research framework for evaluating privacy-related instruction
following and clinical information fidelity in multimodal large language models.

The project combines controlled experiments, structured LLM evaluation,
human annotation, statistical analysis, and interactive visualization.

## Research at a Glance

| Component | Scope |
|---|---:|
| Synthetic clinical cases | 40 |
| Document types | 4 |
| Vision-language models | 2 |
| Core generation outputs | 1,920 |
| Robustness outputs | 96 |
| AI judge records | 2,016 |
| Reading validation probes | 336 |
| Passing automated tests | 742 |

## Features

- Matched text and image document generation
- Controlled document complexity experiments
- Reproducible API execution and response tracking
- Privacy and clinical fidelity evaluation
- Human annotation and agreement analysis
- Evidence validation and traceable review workflows
- Case-level statistical analysis and sensitivity analysis
- Interactive Streamlit research dashboard

## Architecture

~~~mermaid
flowchart TD
    A[Synthetic Clinical Cases] --> B[Text and Image Rendering]
    B --> C[Multimodal LLM Experiments]
    C --> D[Structured Evaluation]
    D --> E[Evidence Validation and Human Review]
    E --> F[Statistical Analysis]
    F --> G[Interactive Dashboard]
~~~

## Technology Stack

Python | Streamlit | Plotly | JSON Schema | REST APIs | Pytest | Git

## Models

- Qwen3-VL-8B-Instruct
- Mistral Small 3.2 24B Instruct

A separate Gemini-based judge performs structured evaluation.

## Research Dashboard

![Research Dashboard](docs/images/dashboard-overview.png)


The interactive dashboard presents primary hypothesis comparisons,
privacy metrics, clinical fidelity, robustness, and validation summaries.

## Getting Started

Create a virtual environment and install dependencies:

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-contract.txt
    python -m pip install -r dashboard/requirements.txt

Launch the dashboard:

    python -m streamlit run dashboard/provisional_app.py

The dashboard supports bundled aggregate reports without additional API calls.

## Testing

    PYTHONPATH=. python -m pytest tests -q

Latest result: 742 passed, 1 skipped.

## Research Findings and Limitations

Provisional results suggest model-dependent differences in redaction
behavior between text and image representations.

Of 2,016 judge records, 1,600 structural candidates passed extended
evidence validation, while 416 retained strict validation failures.

Results remain provisional and do not establish clinical validity
or privacy guarantees.

## Documentation

- [Research Delivery Status](research/DELIVERY_STATUS_20261220.md)
- [Provisional Analysis Guide](README_PROVISIONAL_ANALYSIS.md)
- [Implementation History](research/README_IMPLEMENTATION_HISTORY.md)
- [Aggregate Results](reports/provisional_release_20261220_205510/)

## Research Context

Collaborative undergraduate Computer Engineering graduation project
at Izmir Katip Celebi University.

The study uses synthetic clinical documents for research and educational
purposes, not clinical deployment.
