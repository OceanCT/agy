"""Gemini compatibility for agy: legacy helper models and search metadata.

Manager 5.0.4 drops candidate metadata when collecting generateContent from SSE.
Collect its streaming endpoint here, preserving grounding and URL context fields.
Only agy uses this listener; the existing Codex adapter is independent.
"""
import copy
import hashlib
import json
import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

ROOT = Path(__file__).resolve().parent
UPSTREAM = os.environ["AGY_UPSTREAM_URL"].rstrip("/")
VERSION = "agy-compat-1-" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
KEY = os.environ["AGY_PROXY_KEY"]
UPSTREAM_KEY = os.environ["AGY_UPSTREAM_KEY"]
HELPER_MODEL = os.environ.get("AGY_HELPER_MODEL", "gemini-3.5-flash-lite")
ENDPOINT = re.compile(r"^(v1beta|v1)/models(?:/([^/:]+)(?::(generateContent|streamGenerateContent|countTokens))?)?$")


def route_path(path):
    match = ENDPOINT.fullmatch(path)
    if not match:
        raise ValueError("Unsupported Gemini endpoint")
    version, model, action = match.groups()
    if model and re.fullmatch(r"gemini-3\.1-flash-lite(?:-preview(?:-\d{2}-\d{2})?)?", model):
        model = HELPER_MODEL
    collect = action == "generateContent"
    if collect:
        action = "streamGenerateContent"
    result = f"/{version}/models"
    if model:
        result += "/" + model
    if action:
        result += ":" + action
    return result, collect


class StreamError(Exception):
    def __init__(self, payload):
        self.payload = payload
        super().__init__(str(payload.get("error", payload)))


class GeminiCollector:
    def __init__(self):
        self.response = {}
        self.candidates = {}

    def add(self, event):
        if not isinstance(event, dict):
            raise ValueError("Expected a Gemini response object")
        event = event.get("response", event)
        if "error" in event:
            raise StreamError({"error": event["error"]})
        for key, value in event.items():
            if key != "candidates":
                self.response[key] = copy.deepcopy(value)
        for position, candidate in enumerate(event.get("candidates", [])):
            index = candidate.get("index", position)
            target = self.candidates.setdefault(index, {"index": index})
            for key, value in candidate.items():
                if key != "content":
                    target[key] = copy.deepcopy(value)
            if "content" in candidate:
                content = target.setdefault("content", {"parts": []})
                for key, value in candidate["content"].items():
                    if key != "parts":
                        content[key] = copy.deepcopy(value)
                for part in candidate["content"].get("parts", []):
                    # Manager can emit an empty thinking placeholder first. agy's
                    # search helper reads Parts[0].Text, so omit contentless deltas.
                    # Signatures and all nonempty thoughts remain untouched.
                    if part.get("text") == "" and set(part) <= {"text", "thought"}:
                        continue
                    parts = content["parts"]
                    # Join text deltas only when all other part metadata agrees.
                    metadata = {k: v for k, v in part.items() if k != "text"}
                    previous = {k: v for k, v in parts[-1].items() if k != "text"} if parts else None
                    if parts and isinstance(part.get("text"), str) and isinstance(parts[-1].get("text"), str) and metadata == previous:
                        parts[-1]["text"] += part["text"]
                    else:
                        parts.append(copy.deepcopy(part))

    def finish(self):
        if not self.candidates and not self.response.get("promptFeedback"):
            raise ValueError("Empty Gemini stream")
        if any(not c.get("finishReason") for c in self.candidates.values()):
            raise ValueError("Gemini stream ended before finishReason")
        if self.candidates:
            self.response["candidates"] = [self.candidates[k] for k in sorted(self.candidates)]
        return self.response


async def collect_sse(lines):
    collector = GeminiCollector()
    data = []

    def consume():
        if data:
            raw = "\n".join(data)
            data.clear()
            if raw != "[DONE]":
                collector.add(json.loads(raw))

    async for line in lines:
        if not line:
            consume()
        elif line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))
    consume()
    return collector.finish()


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(trust_env=False, timeout=httpx.Timeout(180, connect=5)) as client:
        app.state.client = client
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
async def health():
    return {"status": "ok", "version": VERSION}


@app.api_route("/{path:path}", methods=["GET", "POST"])
async def proxy(path: str, request: Request):
    credentials = [request.headers.get("x-goog-api-key"), request.query_params.get("key")]
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        credentials.append(auth[7:])
    if not any(value and secrets.compare_digest(value, KEY) for value in credentials):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    try:
        upstream_path, collect = route_path(path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    params = [(k, v) for k, v in request.query_params.multi_items() if k != "key" and not (collect and k == "alt")]
    if collect:
        params.append(("alt", "sse"))
    excluded = {"host", "content-length", "connection", "transfer-encoding", "accept-encoding", "authorization", "x-goog-api-key"}
    headers = {k: v for k, v in request.headers.items() if k not in excluded}
    headers["Authorization"] = "Bearer " + UPSTREAM_KEY
    upstream_request = app.state.client.build_request(request.method, UPSTREAM + upstream_path,
        params=params, headers=headers, content=await request.body())
    try:
        upstream = await app.state.client.send(upstream_request, stream=True)
    except httpx.HTTPError:
        return JSONResponse({"error": "Local Antigravity Manager is unavailable"}, status_code=502)
    content_type = upstream.headers.get("content-type", "application/json")
    is_stream = "text/event-stream" in content_type
    if is_stream and not collect and upstream.is_success:
        async def stream():
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()
        return StreamingResponse(stream(), status_code=upstream.status_code,
            media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
    try:
        if collect and is_stream and upstream.is_success:
            return JSONResponse(await collect_sse(upstream.aiter_lines()))
        return Response(await upstream.aread(), status_code=upstream.status_code, media_type=content_type)
    except StreamError as exc:
        code = exc.payload.get("error", {}).get("code", 502)
        status = code if isinstance(code, int) and 400 <= code <= 599 else 502
        return JSONResponse(exc.payload, status_code=status)
    except (ValueError, httpx.HTTPError):
        return JSONResponse({"error": {"code": 502, "message": "Incomplete or invalid Gemini response", "status": "UNAVAILABLE"}}, status_code=502)
    finally:
        await upstream.aclose()


if __name__ == "__main__":
    import uvicorn
    os.umask(0o077)
    uvicorn.run(app, host="127.0.0.1", port=17844, access_log=False)
