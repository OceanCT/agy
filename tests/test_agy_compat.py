import json
import os
import unittest

import httpx

os.environ["AGY_UPSTREAM_URL"] = "http://test-upstream"
os.environ["AGY_PROXY_KEY"] = "test-local-proxy-key"
os.environ["AGY_UPSTREAM_KEY"] = "test-upstream-api-key"
from agy_compat import KEY, GeminiCollector, StreamError, app, collect_sse, route_path


def sse(*events):
    return "".join("data: " + json.dumps(event) + "\n\n" for event in events)


class CompatibilityTests(unittest.IsolatedAsyncioTestCase):
    def test_helper_mapping_leaves_main_models_and_methods_intact(self):
        self.assertEqual(route_path("v1beta/models/gemini-3.1-flash-lite-preview:generateContent"),
            ("/v1beta/models/gemini-3.5-flash-lite:streamGenerateContent", True))
        for action in ("streamGenerateContent", "countTokens"):
            path = "v1beta/models/gemini-4-neon:" + action
            self.assertEqual(route_path(path), ("/" + path, False))
        with self.assertRaises(ValueError):
            route_path("api/config")

    async def test_grounding_url_metadata_and_tools_survive_stream_collection(self):
        grounding = {"webSearchQueries": ["pathlib"], "groundingChunks": [{"web": {"uri": "https://docs.python.org/3/library/pathlib.html"}}],
            "groundingSupports": [{"segment": {"startIndex": 0, "endIndex": 11}, "groundingChunkIndices": [0]}]}
        events = [
            {"candidates": [{"index": 0, "content": {"role": "model", "parts": [{"text": "hello "}]}}]},
            {"candidates": [{"index": 0, "content": {"parts": [{"text": "world"}, {"functionCall": {"name": "read", "args": {"path": "x"}}, "thoughtSignature": "test-signature"}]},
                "groundingMetadata": grounding, "urlContextMetadata": {"urlMetadata": [{"retrievedUrl": "https://example.com"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"totalTokenCount": 42}, "modelVersion": "helper"},
        ]
        async def lines():
            # Include keepalive, multiline JSON and a final frame without a blank line.
            yield ": heartbeat"
            yield ""
            yield "data: " + json.dumps(events[0])
            yield ""
            for line in json.dumps(events[1], indent=2).splitlines():
                yield "data: " + line
        response = await collect_sse(lines())
        candidate = response["candidates"][0]
        self.assertEqual(candidate["groundingMetadata"], grounding)
        self.assertEqual(candidate["urlContextMetadata"], events[-1]["candidates"][0]["urlContextMetadata"])
        self.assertEqual(candidate["content"]["parts"][0]["text"], "hello world")
        self.assertEqual(candidate["content"]["parts"][1]["thoughtSignature"], "test-signature")
        self.assertEqual(response["usageMetadata"], {"totalTokenCount": 42})

    def test_errors_and_truncated_streams_are_not_successful_answers(self):
        collector = GeminiCollector()
        with self.assertRaises(ValueError):
            collector.finish()
        collector.add({"candidates": [{"content": {"parts": [{"text": "partial"}]}}]})
        with self.assertRaises(ValueError):
            collector.finish()
        with self.assertRaises(StreamError):
            collector.add({"error": {"code": 429, "message": "quota"}})

    def test_multiple_candidates_thoughts_and_blocked_prompts(self):
        collector = GeminiCollector()
        collector.add({"candidates": [
            {"index": 1, "content": {"parts": [{"text": "think", "thought": True}, {"text": "answer"}]}, "finishReason": "STOP"},
            {"index": 0, "content": {"parts": [{"text": "other"}]}, "finishReason": "STOP"}]})
        result = collector.finish()["candidates"]
        self.assertEqual([c["index"] for c in result], [0, 1])
        self.assertEqual(len(result[1]["content"]["parts"]), 2)
        collector = GeminiCollector()
        collector.add({"promptFeedback": {"blockReason": "SAFETY"}})
        self.assertEqual(collector.finish()["promptFeedback"]["blockReason"], "SAFETY")

    async def test_http_generate_routes_helper_and_preserves_source_fields(self):
        grounding = {"groundingChunks": [{"web": {"uri": "https://example.com"}}]}
        body = {"contents": [{"parts": [{"text": "search"}]}], "tools": [{"googleSearch": {}}]}
        def upstream(request):
            self.assertEqual(request.headers["Authorization"], "Bearer test-upstream-api-key")
            self.assertNotIn("x-goog-api-key", request.headers)
            self.assertEqual(request.url.path, "/v1beta/models/gemini-3.5-flash-lite:streamGenerateContent")
            self.assertEqual(request.url.params["alt"], "sse")
            self.assertNotIn("key", request.url.params)
            self.assertEqual(json.loads(request.content), body)
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content=sse(
                {"candidates": [{"content": {"parts": [{"thought": True, "text": ""}]}}]},
                {"candidates": [{"content": {"parts": [{"text": "found"}]}, "groundingMetadata": grounding, "finishReason": "STOP"}]}))
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as backend:
            app.state.client = backend
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
                response = await client.post("/v1beta/models/gemini-3.1-flash-lite-preview:generateContent", json=body, headers={"x-goog-api-key": KEY})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["candidates"][0]["groundingMetadata"], grounding)
        self.assertEqual(response.json()["candidates"][0]["content"]["parts"][0]["text"], "found")

    async def test_http_auth_stream_passthrough_and_upstream_errors(self):
        calls = []
        raw = sse({"candidates": [{"content": {"parts": [{"functionCall": {"name": "search_web", "args": {"query": "x"}}}]}, "finishReason": "STOP"}]})
        def upstream(request):
            calls.append(request.url.path)
            if "missing" in request.url.path:
                return httpx.Response(404, json={"error": {"code": 404, "message": "model not exist"}})
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content=raw)
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as backend:
            app.state.client = backend
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
                self.assertEqual((await client.get("/v1/models")).status_code, 401)
                self.assertFalse(calls)
                headers = {"Authorization": "Bearer " + KEY}
                response = await client.post("/v1beta/models/gemini-4-neon:streamGenerateContent", json={}, headers=headers)
                self.assertEqual(response.text, raw)
                response = await client.post("/v1beta/models/missing:generateContent", json={}, headers=headers)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json()["error"]["message"], "model not exist")


if __name__ == "__main__":
    unittest.main()
