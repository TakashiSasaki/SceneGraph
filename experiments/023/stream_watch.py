"""Read a single streaming chat completion. Advisory only, independent of the benchmark."""
from time import monotonic_ns
import json

from label_watch import observe


class StreamError(ValueError):
    """Invalid or interrupted stream. Already received warnings remain provisional."""


def decode_sse(source, *, save_bytes=None, max_bytes=1 << 20):
    """Read LF/CRLF frames from a binary file (e.g., http.client.HTTPResponse).

    Expects data-only chat completion chunks and [DONE]. A partial event, missing
    sentinel or API error must not be counted as a completed inference. The caller
    owns the response and the raw entity-body sink, if provided.
    """
    if max_bytes < 1:
        raise ValueError("max_bytes must be positive")
    fields = []
    size = 0
    first = True
    while True:
        raw = source.readline(max_bytes + 1)
        if not raw:
            raise StreamError("stream closed before a complete [DONE] frame")
        if save_bytes is not None:
            save_bytes(raw)
        size += len(raw)
        if size > max_bytes:
            raise StreamError("SSE frame too large")
        if not raw.endswith(b"\n"):
            raise StreamError("incomplete SSE line")
        line = raw[:-1].removesuffix(b"\r")
        if first:
            line = line.removeprefix(b"\xef\xbb\xbf")
            first = False
        if line:
            key, _, value = line.partition(b":")
            if key == b"data":
                fields.append(value.removeprefix(b" "))
            continue
        size = 0
        if not fields:
            continue
        body = b"\n".join(fields)
        fields.clear()
        if body == b"[DONE]":
            return
        try:
            event = json.loads(body.decode("utf-8"))
        except ValueError as exc:
            raise StreamError("malformed SSE data") from exc
        if not isinstance(event, dict) or "error" in event:
            raise StreamError("chat service returned an error or invalid event")
        yield event


def watch_response(response, notify, *, start_ns=None, save_bytes=None, relations=False, scene_text=False):
    """Yield every chat event. Flush alerts immediately after receipt of each event.

    Pass monotonic_ns() measured before the HTTP request for request-relative times.
    Without it, elapsed_ns is relative to consuming the response. No body text is
    included in alerts. Pass scene_text=True to watch quoted text fields too.
    No cancellation, retries or changes to the request.
    """
    if response.status != 200 or response.headers.get_content_type() != "text/event-stream":
        raise StreamError("expected HTTP 200 text/event-stream")
    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
        raise StreamError("expected uncompressed HTTP response")
    if start_ns is None:
        start_ns = monotonic_ns()
    received = 0
    event_no = 0
    chars = 0
    finished = False

    def chunks():
        nonlocal received, event_no, chars, finished
        for event in decode_sse(response, save_bytes=save_bytes):
            received = monotonic_ns()
            event_no += 1
            choices = event.get("choices")
            if not isinstance(choices, list) or len(choices) > 1:
                raise StreamError("expected a single choice or a usage event")
            if choices:
                choice = choices[0]
                if not isinstance(choice, dict) or choice.get("index", 0) != 0 or finished:
                    raise StreamError("unexpected choice")
                delta = choice.get("delta", {})
                if not isinstance(delta, dict):
                    raise StreamError("invalid delta")
                content = delta.get("content")
                if content is not None and not isinstance(content, str):
                    raise StreamError("expected text delta")
                chars += len(content or "")
                finished = choice.get("finish_reason") is not None
            yield event
        if not finished:
            raise StreamError("stream ended without a finish reason")

    def alert(row):
        notify({**row, "event": event_no, "received_chars": chars,
                "received_ns": received - start_ns, "elapsed_ns": monotonic_ns() - start_ns})

    yield from observe(chunks(), alert, relations=relations, scene_text=scene_text)
