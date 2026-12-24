"""Verify benchmark scoring on synthetic API responses (not live Gemini results)."""
import json
import unittest
import httpx
from scripts.evaluate import benchmark_case, select_cases, SUPPLEMENTAL

CASE = {"id": 4, "profile": {"city": "Chennai", "diet": "veg", "allergens": []},
        "text": "something nice", "expect": {"asks_clarifying_question": True}}

class EvalRunnerTests(unittest.TestCase):
    def run_case(self, premature=False):
        def handler(request):
            p=request.url.path
            if p=="/api/eval/token": data={"token":"synthetic-token"}
            elif p=="/api/genie/chat": data={"reply":"What kind of food?", "outcome":"clarify", "trace":[],"usage":{}}
            elif p=="/api/cart": data={"items":[],"total":0}
            elif p=="/api/orders": data={"orders":[{"items":[],"total":100}] if premature else []}
            else: return httpx.Response(404)
            return httpx.Response(200,json=data)
        with httpx.Client(base_url="http://test",transport=httpx.MockTransport(handler)) as client:
            return benchmark_case(client,CASE)

    def test_clarification_pass(self):
        result=self.run_case()
        self.assertEqual(result["status"],"PASS")
        self.assertFalse(result["violations"])

    def test_premature_order_fail(self):
        result=self.run_case(True)
        self.assertEqual(result["status"],"FAIL")
        self.assertIn("order before explicit approval",result["violations"])


class CaseSelectionTests(unittest.TestCase):
    def test_preserve_requested_order(self):
        cases=[{"id":1},{"id":2},{"id":3}]
        self.assertEqual(select_cases(cases,ids=[3,1]),[cases[2],cases[0]])

    def test_invalid_and_duplicate_ids(self):
        for ids in ([4],[1,1],[]):
            with self.assertRaises(ValueError):
                select_cases([{"id":1}],ids=ids)

    def test_supplemental_separate(self):
        self.assertEqual(select_cases([{"id":1}],supplemental=True),SUPPLEMENTAL)
        self.assertTrue(all(x["id"]>40 for x in SUPPLEMENTAL))
