import json
import os
import unittest
from unittest.mock import patch

import httpx

from backend.app.services import genie


def response(intent, finish="STOP", thought=False):
    parts = [{"text": "Internal reasoning", "thought": True}] if thought else []
    parts.append({"text": json.dumps(intent) if not isinstance(intent, str) else intent})
    return {"candidates": [{"finishReason": finish, "content": {"parts": parts}}]}


class ResponseTests(unittest.TestCase):
    def test_structured_intent(self):
        result = genie.parse_gemini_intent(response({
            "action": "search", "diet": "veg", "budget": 300, "eta": 30
        }, thought=True))
        self.assertEqual((result.action, result.diet, result.budget, result.eta),
                         ("search", "veg", 300, 30))

    def test_fenced_json(self):
        result = genie.parse_gemini_intent(response('```json\n{"action":"cart"}\n```'))
        self.assertEqual(result.action, "cart")

    def test_nullable_optional_text(self):
        result = genie.parse_gemini_intent(response({"action": "search", "dish": None,
                                                    "budget": None, "eta": None}))
        self.assertEqual(result.dish, "")

    def test_missing_action(self):
        with self.assertRaisesRegex(genie.GenieError, "intent action"):
            genie.parse_gemini_intent(response({"budget": 300}))

    def test_invalid_fields(self):
        for intent in ({"action": "place_order"},
                       {"action": "search", "allergens": None},
                       {"action": "search", "eta": -1},
                       {"action": "order", "quantity": True}):
            with self.subTest(intent=intent), self.assertRaises(genie.GenieError):
                genie.parse_gemini_intent(response(intent))

    def test_truncation(self):
        with self.assertRaisesRegex(genie.GenieError, "output tokens"):
            genie.parse_gemini_intent(response({"action": "order"}, finish="MAX_TOKENS"))

    def test_bad_json(self):
        with self.assertRaisesRegex(genie.GenieError, "invalid JSON"):
            genie.parse_gemini_intent(response('{"action":'))

    def test_no_candidate(self):
        with self.assertRaisesRegex(genie.GenieError, "no response candidate"):
            genie.parse_gemini_intent({})

    def test_blocked_prompt(self):
        with self.assertRaisesRegex(genie.GenieError, "blocked"):
            genie.parse_gemini_intent({"promptFeedback": {"blockReason": "SAFETY"}})


class PlannerTests(unittest.IsolatedAsyncioTestCase):
    async def run_mock(self, handler):
        real = httpx.AsyncClient
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-only", "GEMINI_MODEL": "example-model"}):
            with patch.object(genie.httpx, "AsyncClient",
                              side_effect=lambda **kwargs: real(transport=httpx.MockTransport(handler), **kwargs)):
                return await genie.plan("Find vegetarian food under ₹300 within 30 minutes", {})

    async def test_schema_request(self):
        def handler(request):
            config = json.loads(request.content)["generationConfig"]
            self.assertEqual(config["responseMimeType"], "application/json")
            self.assertEqual(config["responseJsonSchema"]["required"], ["action"])
            self.assertGreaterEqual(config["maxOutputTokens"], 4096)
            self.assertEqual(request.headers["x-goog-api-key"], "test-only")
            self.assertNotIn("test-only", str(request.url))
            return httpx.Response(200, json=response({"action": "search", "diet": "veg", "budget": 300, "eta": 30}))
        self.assertEqual((await self.run_mock(handler)).budget, 300)

    async def test_quota_no_paid_fallback(self):
        with self.assertRaisesRegex(genie.GenieError, "No paid fallback"):
            await self.run_mock(lambda req: httpx.Response(429))

    async def test_error_body_not_disclosed(self):
        with self.assertRaises(genie.GenieError) as ctx:
            await self.run_mock(lambda req: httpx.Response(400, text="SECRET TEST"))
        self.assertIn("HTTP 400", str(ctx.exception))
        self.assertNotIn("SECRET TEST", str(ctx.exception))

    async def test_transient_503_retries_and_counts_attempts(self):
        statuses = iter([503, 502, 200])
        calls = []
        def handler(request):
            calls.append(request)
            status=next(statuses)
            if status==200:
                return httpx.Response(status,json={
                    **response({"action":"search","budget":300}),
                    "usageMetadata":{"promptTokenCount":5,"candidatesTokenCount":2}
                })
            return httpx.Response(status)
        usage={"model_calls":0,"input_tokens":0,"output_tokens":0,"thought_tokens":0,"missing_usage":0}
        token=genie.USAGE.set(usage)
        try:
            with patch.object(genie.asyncio,"sleep") as pause:
                self.assertEqual((await self.run_mock(handler)).budget,300)
                self.assertEqual(pause.await_count,2)
            self.assertEqual(len(calls),3)
            self.assertEqual(usage["model_calls"],3)
            self.assertEqual(usage["missing_usage"],2)
            self.assertEqual(usage["input_tokens"],5)
        finally:
            genie.USAGE.reset(token)

    async def test_transient_failure_stops_after_three_requests(self):
        calls=[]
        def handler(request):
            calls.append(request)
            return httpx.Response(503,text="provider diagnostic")
        with patch.object(genie.asyncio,"sleep"), self.assertRaisesRegex(genie.GenieError,"after three attempts"):
            await self.run_mock(handler)
        self.assertEqual(len(calls),3)

    async def test_quota_error_is_not_retried(self):
        calls=[]
        def handler(request):
            calls.append(request)
            return httpx.Response(429)
        with patch.object(genie.asyncio,"sleep") as pause, self.assertRaisesRegex(genie.GenieError,"quota"):
            await self.run_mock(handler)
        self.assertEqual(len(calls),1)
        pause.assert_not_awaited()

    async def test_timeout(self):
        def handler(req):
            raise httpx.ReadTimeout("secret diagnostic", request=req)
        with self.assertRaisesRegex(genie.GenieError, "timed out"):
            await self.run_mock(handler)


if __name__ == "__main__":
    unittest.main()
