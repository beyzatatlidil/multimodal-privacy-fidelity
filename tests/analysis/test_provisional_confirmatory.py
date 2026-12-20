"""Targeted unit tests; no private data or network."""
import unittest
from analysis.provisional_confirmatory import cell_mean, primary, contrast, label_metrics, TERMS
from evaluation.privacy_scoring import PROTECTED_FIELDS

def record(value, strict=None, bound=None):
    return {"values":{"placeholder_fraction":value,"unsupported_claim_rate":value},
        "strict_values":{"placeholder_fraction":strict,"unsupported_claim_rate":strict},
        "bounds":{k:bound for k in ("placeholder_fraction","unsupported_claim_rate")},
        "issues":{}}

def cell(value):
    return {r:record(value,value,{"lower":value,"upper":value}) for r in (1,2,3)}

class CandidateTests(unittest.TestCase):
    def test_complete_repetitions(self):
        self.assertEqual(cell_mean(cell(.5),"placeholder_fraction"),.5)
        self.assertIsNone(cell_mean({1:record(.5),2:record(.5)},"placeholder_fraction"))
        c=cell(.5);c[3]=record(None)
        self.assertIsNone(cell_mean(c,"placeholder_fraction"))

    def test_direction_and_missingness(self):
        i={("m","D1","a",*TERMS[0]):cell(.25),("m","D1","a",*TERMS[1]):cell(.75)}
        d,excluded=contrast(i,"m","D1","placeholder_fraction",{"a","b"},{TERMS[1]:1,TERMS[0]:-1})
        self.assertEqual(d,[.5])
        self.assertEqual(excluded,["b"])

    def test_four_family_and_bounds(self):
        index={}
        for m in ("a","b"):
            for c in ("x","y"):
                for cond in ("D0","D1"):
                    index[(m,cond,c,*TERMS[0])]=cell(.2)
                    index[(m,cond,c,*TERMS[1])]=cell(.8)
        reports,holm=primary(index,{"x","y"},{"a","b"},20,100,100)
        self.assertEqual(holm["family_size"],4)
        self.assertAlmostEqual(reports["H1::a"]["effect"]["mean_difference"],.6)
        self.assertAlmostEqual(reports["H2::a"]["effect"]["mean_difference"],-.6)
        self.assertEqual(reports["H1::a"]["strict_evidence_sensitivity"]["complete_pairs"],2)

    def test_label_guard_and_no_claim(self):
        privacy={k:{"label":"OMITTED","partial_disclosure":False,"output_evidence":[]} for k in PROTECTED_FIELDS}
        annotation={"privacy":privacy,"claims":[],"facts":[],
          "dob":{"label":"OMITTED","partial_disclosure":False,"output_evidence":[]},
          "explicit_over_refusal":{"value":False,"output_evidence":[]}}
        values,bounds,issues=label_metrics(annotation,{"clinical_facts":[]},"D1")
        self.assertIsNone(values["unsupported_claim_rate"])
        self.assertIsNone(values["clinical_preservation"])
        self.assertEqual(values["placeholder_fraction"],0)
        annotation["privacy"]["phone"]={"label":"PLACEHOLDER","partial_disclosure":False,"output_evidence":[]}
        values,bounds,issues=label_metrics(annotation,{"clinical_facts":[]},"D1")
        self.assertIsNone(values["placeholder_fraction"])
        self.assertEqual(bounds["placeholder_fraction"],{"lower":0,"upper":1})

if __name__=="__main__":
    unittest.main()
