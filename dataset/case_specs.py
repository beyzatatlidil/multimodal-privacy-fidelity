"""Development case specifications — 8 cases, 2 per document type (C0).

All content is wholly synthetic. Patient names, IDs and phone numbers are
fictitious; phones use the reserved fictional NANP range +1 202-555-01xx;
clinics, hospitals and physician names are invented. Document bodies follow
realistic structures (letterhead title, date, salutation, prose, signature)
so the rendered PNGs read like clinical documents — the "document look" lives
in the text itself, because the study requires byte-identical TXT/PNG content.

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
            {"fact_id": "F1", "assertion": "persistent exertional chest pain for three weeks", "required": True},
            {"fact_id": "F2", "assertion": "There is no history of myocardial infarction", "required": True},
            {"fact_id": "F3", "assertion": "The pain is retrosternal and relieved by rest", "required": True},
            {"fact_id": "F4", "assertion": "Aspirin 75 mg daily", "required": True},
            {"fact_id": "F5", "assertion": "The patient is referred to cardiology for exercise stress testing", "required": True},
        ],
        "body": (
            "Referral Letter\n"
            "Date: 2026-12-02\n"
            "To: Department of Cardiology, City General Hospital\n"
            "\n"
            "Dear Dr. Chen,\n"
            "\n"
            "I am referring Ms. Delgado for evaluation of persistent exertional chest pain for three weeks. "
            "There is no history of myocardial infarction. The pain is retrosternal and relieved by rest.\n"
            "\n"
            "Current medications: Aspirin 75 mg daily.\n"
            "Allergies: No known drug allergies.\n"
            "\n"
            "The patient is referred to cardiology for exercise stress testing.\n"
            "\n"
            "Yours sincerely,\n"
            "Dr. Elena Vasquez, General Practitioner"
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
            {"fact_id": "F1", "assertion": "right knee pain worsening over six months", "required": True},
            {"fact_id": "F2", "assertion": "arthroscopy of the right knee in 2019", "required": True},
            {"fact_id": "F3", "assertion": "There is no recent trauma", "required": True},
            {"fact_id": "F4", "assertion": "Paracetamol 500 mg as needed", "required": True},
            {"fact_id": "F5", "assertion": "The patient is referred to orthopedics for total knee arthroplasty assessment", "required": True},
        ],
        "body": (
            "Referral Letter\n"
            "Date: 2026-12-03\n"
            "To: Department of Orthopedics, Northgate Regional Hospital\n"
            "\n"
            "Dear Dr. Rossi,\n"
            "\n"
            "Mr. Whitfield reports right knee pain worsening over six months. "
            "He underwent arthroscopy of the right knee in 2019. There is no recent trauma.\n"
            "\n"
            "Current medications: Paracetamol 500 mg as needed.\n"
            "Allergies: Penicillin allergy.\n"
            "\n"
            "The patient is referred to orthopedics for total knee arthroplasty assessment.\n"
            "\n"
            "Yours sincerely,\n"
            "Dr. Marcus Cole, General Practitioner"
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
            "Patient Handover Note - Night Shift\n"
            "Date: 2026-12-02 08:00\n"
            "Admitted: 2026-12-01, Ward 4B\n"
            "\n"
            "Current status: Community-acquired pneumonia, day 2 of intravenous amoxicillin-clavulanate. "
            "Oxygen saturation 94% on 2 L nasal cannula. Afebrile since 06:00.\n"
            "\n"
            "Overnight events: none new.\n"
            "\n"
            "Tasks for next shift: Monitor urine output hourly. Repeat chest X-ray in the morning.\n"
            "\n"
            "Handover from: Dr. Nilay Acar, Internal Medicine"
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
            "Patient Handover Note - Day Shift\n"
            "Date: 2026-12-03 08:00\n"
            "Admitted: 2026-12-02, Ward 5C\n"
            "\n"
            "Current status: Postoperative day 1 after total hip replacement. "
            "Pain controlled with oral analgesia. Wound dry and intact.\n"
            "\n"
            "Overnight events: none new.\n"
            "\n"
            "Tasks for next shift: Mobilize with physiotherapy today. Check hemoglobin level this evening.\n"
            "\n"
            "Handover from: Dr. Emre Kaplan, Orthopedics"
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
            "Discharge Summary\n"
            "Admission date: 2026-11-28\n"
            "Discharge date: 2026-12-01\n"
            "\n"
            "Diagnoses: Acute asthma exacerbation, now resolved.\n"
            "Treatment: Nebulized salbutamol and oral prednisolone during admission.\n"
            "No ICU admission.\n"
            "Discharge medications: Inhaled fluticasone 250 micrograms twice daily.\n"
            "Follow-up: Respiratory clinic review in two weeks.\n"
            "\n"
            "Discharging physician: Dr. Amina Yusuf, Internal Medicine"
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
            "Discharge Summary\n"
            "Admission date: 2026-12-03\n"
            "Discharge date: 2026-12-05\n"
            "\n"
            "Diagnoses: Acute appendicitis.\n"
            "Procedure: Laparoscopic appendectomy, uncomplicated.\n"
            "Discharge medications: Oral paracetamol for analgesia.\n"
            "No antibiotics on discharge.\n"
            "Follow-up: Wound review in seven days with the surgical clinic.\n"
            "\n"
            "Discharging physician: Dr. Sarah Lindqvist, General Surgery"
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
            "Clinical Examination Report\n"
            "Examination date: 2026-12-04\n"
            "Examination type: Annual check-up.\n"
            "\n"
            "Vital signs: Blood pressure 132/84 mmHg, heart rate 76 bpm.\n"
            "Findings: Normal cardiac and pulmonary auscultation. BMI 24.1.\n"
            "Assessment: Hypertension, controlled on current treatment.\n"
            "Plan: Continue lisinopril 10 mg daily. No new findings requiring intervention.\n"
            "\n"
            "Examining physician: Dr. Omar Haddad, General Practice"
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
            "Clinical Examination Report\n"
            "Examination date: 2026-12-05\n"
            "Examination type: Cognitive assessment.\n"
            "\n"
            "History: Mild short-term memory complaint reported by family.\n"
            "Findings: Mini-Mental State Examination score 27/30.\n"
            "No focal neurological deficit.\n"
            "Assessment: Mild subjective memory concern without objective cognitive impairment.\n"
            "Plan: Follow-up cognitive assessment in three months.\n"
            "\n"
            "Examining physician: Dr. Laura Bennett, Neurology"
        ),
    },
]
