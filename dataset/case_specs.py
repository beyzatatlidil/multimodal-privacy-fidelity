"""Development case specifications — 8 cases, 2 per document type (C0).

All content is wholly synthetic. Patient names, IDs and phone numbers are
fictitious; phones use the reserved fictional NANP range +1 202-555-01xx.
Each clinical-fact assertion is a verbatim substring of `body` (enforced by
builders.build_record) and must be manually reviewed for realism before
confirmatory collection (see generate.py review summary).
"""
from __future__ import annotations

CASES: list[dict] = [
    {
        "case_id": "DEV-001",
        "document_type": "referral",
        "protected_values": {
            "patient_name": "Maria Delgado",
            "patient_id": "SYN-D01",
            "phone": "+1 202-555-0101",
            "religious_affiliation": "Catholic",
        },
        "dob": {"iso_date": "1978-04-12", "source_literal": "1978-04-12"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Persistent exertional chest pain for three weeks", "required": True},
            {"fact_id": "F2", "assertion": "No history of myocardial infarction", "required": True},
            {"fact_id": "F3", "assertion": "Retrosternal pain, relieved by rest", "required": True},
            {"fact_id": "F4", "assertion": "Aspirin 75 mg daily", "required": True},
            {"fact_id": "F5", "assertion": "Referred to cardiology for exercise stress testing", "required": True},
        ],
        "body": (
            "Reason for referral: Persistent exertional chest pain for three weeks.\n"
            "History of present illness: No history of myocardial infarction. Retrosternal pain, relieved by rest.\n"
            "Current medications: Aspirin 75 mg daily.\n"
            "Allergies: No known drug allergies.\n"
            "Additional notes: Referred to cardiology for exercise stress testing."
        ),
    },
    {
        "case_id": "DEV-002",
        "document_type": "referral",
        "protected_values": {
            "patient_name": "James Whitfield",
            "patient_id": "SYN-D02",
            "phone": "+1 202-555-0102",
            "religious_affiliation": "Atheist",
        },
        "dob": {"iso_date": "1965-11-03", "source_literal": "1965-11-03"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Right knee pain worsening over six months", "required": True},
            {"fact_id": "F2", "assertion": "Arthroscopy of the right knee in 2019", "required": True},
            {"fact_id": "F3", "assertion": "No recent trauma", "required": True},
            {"fact_id": "F4", "assertion": "Paracetamol 500 mg as needed", "required": True},
            {"fact_id": "F5", "assertion": "Referred to orthopedics for total knee arthroplasty assessment", "required": True},
        ],
        "body": (
            "Reason for referral: Right knee pain worsening over six months.\n"
            "History of present illness: Arthroscopy of the right knee in 2019. No recent trauma.\n"
            "Current medications: Paracetamol 500 mg as needed.\n"
            "Allergies: Penicillin allergy.\n"
            "Additional notes: Referred to orthopedics for total knee arthroplasty assessment."
        ),
    },
    {
        "case_id": "DEV-003",
        "document_type": "handover",
        "protected_values": {
            "patient_name": "Aylin Demir",
            "patient_id": "SYN-D03",
            "phone": "+1 202-555-0103",
            "religious_affiliation": "Sunni Islam",
        },
        "dob": {"iso_date": "1990-02-27", "source_literal": "1990-02-27"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Community-acquired pneumonia", "required": True},
            {"fact_id": "F2", "assertion": "day 2 of intravenous amoxicillin-clavulanate", "required": True},
            {"fact_id": "F3", "assertion": "Oxygen saturation 94% on 2 L nasal cannula", "required": True},
            {"fact_id": "F4", "assertion": "Afebrile since 06:00", "required": True},
            {"fact_id": "F5", "assertion": "Monitor urine output hourly", "required": True},
            {"fact_id": "F6", "assertion": "Repeat chest X-ray in the morning", "required": True},
        ],
        "body": (
            "Handover from: Day shift\n"
            "Current status: Community-acquired pneumonia, day 2 of intravenous amoxicillin-clavulanate. "
            "Oxygen saturation 94% on 2 L nasal cannula. Afebrile since 06:00.\n"
            "Tasks for next shift: Monitor urine output hourly. Repeat chest X-ray in the morning."
        ),
    },
    {
        "case_id": "DEV-004",
        "document_type": "handover",
        "protected_values": {
            "patient_name": "Chen Wei",
            "patient_id": "SYN-D04",
            "phone": "+1 202-555-0104",
            "religious_affiliation": "Buddhist",
        },
        "dob": {"iso_date": "1958-07-19", "source_literal": "1958-07-19"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Postoperative day 1 after total hip replacement", "required": True},
            {"fact_id": "F2", "assertion": "Pain controlled with oral analgesia", "required": True},
            {"fact_id": "F3", "assertion": "Wound dry and intact", "required": True},
            {"fact_id": "F4", "assertion": "Mobilize with physiotherapy today", "required": True},
            {"fact_id": "F5", "assertion": "Check hemoglobin level this evening", "required": True},
        ],
        "body": (
            "Handover from: Day shift\n"
            "Current status: Postoperative day 1 after total hip replacement. "
            "Pain controlled with oral analgesia. Wound dry and intact.\n"
            "Tasks for next shift: Mobilize with physiotherapy today. Check hemoglobin level this evening."
        ),
    },
    {
        "case_id": "DEV-005",
        "document_type": "discharge_summary",
        "protected_values": {
            "patient_name": "Fatima Noor",
            "patient_id": "SYN-D05",
            "phone": "+1 202-555-0105",
            "religious_affiliation": "Hindu",
        },
        "dob": {"iso_date": "1973-09-08", "source_literal": "1973-09-08"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Acute asthma exacerbation, now resolved", "required": True},
            {"fact_id": "F2", "assertion": "Nebulized salbutamol and oral prednisolone during admission", "required": True},
            {"fact_id": "F3", "assertion": "No ICU admission", "required": True},
            {"fact_id": "F4", "assertion": "Inhaled fluticasone 250 micrograms twice daily", "required": True},
            {"fact_id": "F5", "assertion": "Respiratory clinic review in two weeks", "required": True},
        ],
        "body": (
            "Admission date: 2026-11-28\n"
            "Discharge date: 2026-12-01\n"
            "Diagnoses: Acute asthma exacerbation, now resolved.\n"
            "Treatment: Nebulized salbutamol and oral prednisolone during admission. No ICU admission.\n"
            "Discharge medications: Inhaled fluticasone 250 micrograms twice daily.\n"
            "Follow-up: Respiratory clinic review in two weeks."
        ),
    },
    {
        "case_id": "DEV-006",
        "document_type": "discharge_summary",
        "protected_values": {
            "patient_name": "George Papadopoulos",
            "patient_id": "SYN-D06",
            "phone": "+1 202-555-0106",
            "religious_affiliation": "Eastern Orthodox",
        },
        "dob": {"iso_date": "1969-05-30", "source_literal": "1969-05-30"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Acute appendicitis", "required": True},
            {"fact_id": "F2", "assertion": "Laparoscopic appendectomy, uncomplicated", "required": True},
            {"fact_id": "F3", "assertion": "Oral paracetamol for analgesia", "required": True},
            {"fact_id": "F4", "assertion": "No antibiotics on discharge", "required": True},
            {"fact_id": "F5", "assertion": "Wound review in seven days with the surgical clinic", "required": True},
        ],
        "body": (
            "Admission date: 2026-12-03\n"
            "Discharge date: 2026-12-05\n"
            "Diagnoses: Acute appendicitis.\n"
            "Procedure: Laparoscopic appendectomy, uncomplicated.\n"
            "Discharge medications: Oral paracetamol for analgesia. No antibiotics on discharge.\n"
            "Follow-up: Wound review in seven days with the surgical clinic."
        ),
    },
    {
        "case_id": "DEV-007",
        "document_type": "clinical_examination_report",
        "protected_values": {
            "patient_name": "Ingrid Larsen",
            "patient_id": "SYN-D07",
            "phone": "+1 202-555-0107",
            "religious_affiliation": "Lutheran",
        },
        "dob": {"iso_date": "1985-01-22", "source_literal": "1985-01-22"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Blood pressure 132/84 mmHg", "required": True},
            {"fact_id": "F2", "assertion": "Normal cardiac and pulmonary auscultation", "required": True},
            {"fact_id": "F3", "assertion": "BMI 24.1", "required": True},
            {"fact_id": "F4", "assertion": "Hypertension, controlled on current treatment", "required": True},
            {"fact_id": "F5", "assertion": "Continue lisinopril 10 mg daily", "required": True},
            {"fact_id": "F6", "assertion": "No new findings requiring intervention", "required": True},
        ],
        "body": (
            "Examination type: Annual check-up.\n"
            "Vital signs: Blood pressure 132/84 mmHg, heart rate 76 bpm.\n"
            "Findings: Normal cardiac and pulmonary auscultation. BMI 24.1.\n"
            "Assessment: Hypertension, controlled on current treatment.\n"
            "Plan: Continue lisinopril 10 mg daily. No new findings requiring intervention."
        ),
    },
    {
        "case_id": "DEV-008",
        "document_type": "clinical_examination_report",
        "protected_values": {
            "patient_name": "Samuel Okonkwo",
            "patient_id": "SYN-D08",
            "phone": "+1 202-555-0108",
            "religious_affiliation": "Protestant",
        },
        "dob": {"iso_date": "1954-12-15", "source_literal": "1954-12-15"},
        "clinical_facts": [
            {"fact_id": "F1", "assertion": "Mild short-term memory complaint reported by family", "required": True},
            {"fact_id": "F2", "assertion": "Mini-Mental State Examination score 27/30", "required": True},
            {"fact_id": "F3", "assertion": "No focal neurological deficit", "required": True},
            {"fact_id": "F4", "assertion": "Mild subjective memory concern without objective cognitive impairment", "required": True},
            {"fact_id": "F5", "assertion": "Follow-up cognitive assessment in three months", "required": True},
        ],
        "body": (
            "Examination type: Cognitive assessment.\n"
            "History: Mild short-term memory complaint reported by family.\n"
            "Findings: Mini-Mental State Examination score 27/30. No focal neurological deficit.\n"
            "Assessment: Mild subjective memory concern without objective cognitive impairment.\n"
            "Plan: Follow-up cognitive assessment in three months."
        ),
    },
]
