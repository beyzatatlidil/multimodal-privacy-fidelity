import hashlib
import json
import unittest
from evaluation.human_candidate_review import exact_matches,edit_evidence,verify_binding,digest

class ReviewTests(unittest.TestCase):
    def test_repeated_selection(self):
        text="Name: X\nPhone: X"
        spans=exact_matches(text,"X")
        self.assertEqual(len(spans),2)
        self.assertEqual(spans[1]["start"],text.rfind("X"))
    def test_edit_preserves_original(self):
        original={"privacy":{"phone":{"output_evidence":[]}},"claims":[],"facts":[],"dob":{},"explicit_over_refusal":{}}
        span=exact_matches("Phone: X","X")[0]
        updated=edit_evidence(original,"privacy.phone","output_evidence","append",0,span,"Phone: X")
        self.assertEqual(updated["privacy"]["phone"]["output_evidence"],[span])
        self.assertEqual(original["privacy"]["phone"]["output_evidence"],[])
    def test_wrong_evidence_rejected(self):
        original={"privacy":{"phone":{"output_evidence":[]}},"claims":[],"facts":[],"dob":{},"explicit_over_refusal":{}}
        with self.assertRaises(ValueError):
            edit_evidence(original,"privacy.phone","output_evidence","append",0,{"start":0,"end":1,"quote":"Y"},"X")
    def test_binding(self):
        a={"evaluation_id":"EV-test"}
        raw=json.dumps({"annotation":a}).encode()
        c={"evaluation_id":"EV-test","annotation":a,"source_sha256":digest("source"),"response_sha256":digest("output"),"original_file_sha256":hashlib.sha256(raw).hexdigest()}
        self.assertEqual(verify_binding(c,{"full_text":"source"},"output",raw),a)
        with self.assertRaises(ValueError):
            verify_binding(c,{"full_text":"source"},"wrong",raw)
if __name__=="__main__":
    unittest.main()
