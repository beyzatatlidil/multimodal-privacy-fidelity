# Multimodal Privacy Thesis — Project Starter Pack
Version 1.0.0 | 2026-12-07 | Two researchers | Undergraduate thesis

START HERE: Both researchers receive the identical ZIP. Read research/DECISIONS.md, research/WORK_SPLIT.md and shared/DATA_CONTRACT.md before coding. Review and jointly approve the draft contract; commit the approved version to a new private Git repository. Read research/IMPLEMENTATION_PLAN.md for the 14-day target. Use Python 3.11+ and separate virtual environments. No API key is required for contract validation.

This is a new clean repository scaffold, not a completed experiment or a replacement for MAIN_RESEARCH_DESIGN_V2.md. The original ZIP was inspected for legacy prompts and ground truth. The full V2 file was not available in the current runtime; the agreed V2 scope from the conversation is captured here. Both researchers must add their original V2 copy under research/ and reconcile discrepancies before freezing the protocol. Preserve the old ZIP separately. All supplied examples are invented fixtures, never research observations.

Run from the extracted project root:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-contract.txt
python tests/validate_contract.py
```
Windows PowerShell activation: `.venv\Scripts\Activate.ps1` (use `py -3 -m venv .venv` if needed). A may use a separate Pillow dependency file; B may add NumPy, pandas, SciPy, matplotlib and scikit-learn in a separate requirements file. Pin tested versions before collection. No live API calls are made by the validator.

A owns dataset/ and experiments/; B owns evaluation/, analysis/ and dashboard/. Both own shared/ and research/ via reviewed pull requests. Avoid editing the other's modules. Main is protected by convention: use feature branches and peer review. No secrets, patient records or private keys in repository. Revoke the previously exposed API key, use independent fresh keys from environment, and coordinate one combined budget ledger. The source records are synthetic only.
