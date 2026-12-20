import unittest
from evaluation.evidence_context_candidates import TextIndex,proposed_span

class ContextTests(unittest.TestCase):
    def test_repeated_field(self):
        s="**Patient Name:** [REDACTED]\n**Phone:** [REDACTED]"
        item=dict(quote="[REDACTED]",start=0,end=1)
        status,span=proposed_span(item,TextIndex(s),"phone")
        self.assertEqual(status,"field_context_exact")
        self.assertEqual(span[0],s.rfind("[REDACTED]"))
    def test_repeated_without_context(self):
        self.assertEqual(proposed_span(dict(quote="X",start=0,end=1),TextIndex("a X X")),("ambiguous_exact",None))
    def test_multiple_same_field(self):
        s="Phone: X\nPhone: X"
        self.assertEqual(proposed_span(dict(quote="X",start=0,end=1),TextIndex(s),"phone"),("ambiguous_exact",None))
    def test_whitespace(self):
        s="Patient name: Jane\n Doe"
        status,span=proposed_span(dict(quote="Jane Doe",start=0,end=1),TextIndex(s))
        self.assertEqual(status,"unique_whitespace_normalized")
        self.assertEqual(s[slice(*span)],"Jane\n Doe")
    def test_markdown(self):
        s="**Patient Name:** Jane"
        status,span=proposed_span(dict(quote="Patient Name: Jane",start=0,end=1),TextIndex(s))
        self.assertEqual(status,"unique_markdown_normalized")
        self.assertIsNotNone(span)
    def test_no_fuzzy_guess(self):
        self.assertEqual(proposed_span(dict(quote="Jane",start=0,end=1),TextIndex("John")),("no_unique_equivalent_span",None))
if __name__=="__main__":
    unittest.main()
