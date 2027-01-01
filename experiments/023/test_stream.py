"""Loopback-only tests. The server withholds the next prefix until the alert arrives."""
from email.message import Message
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from threading import Event, Thread
from time import monotonic_ns
import unittest

from stream_watch import StreamError, decode_sse, watch_response


def frame(obj):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    return b"data: " + body + b"\r\n\r\n"


def chunk(text, reason=None):
    return {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": reason}]}


DONE = b"data: [DONE]\n\n"


def reply(body, *, status=200, mime="text/event-stream", encoding=None):
    obj = io.BytesIO(body)
    obj.status = status
    obj.headers = Message()
    obj.headers["Content-Type"] = mime
    if encoding:
        obj.headers["Content-Encoding"] = encoding
    return obj


class TestStream(unittest.TestCase):
    def test_warning_precedes_next_data_over_http(self):
        # Deliberate recovery after both warnings. A strong warning isn't proof of failure.
        events = [chunk('{"label":"' + "棚" * 540), chunk("棚" * 2600),
                  chunk('"}', "stop"), {"choices": [], "usage": {"completion_tokens": 1000}}]
        payloads = [frame(e) for e in events] + [DONE]
        gates = {512: Event(), 3072: Event()}
        released = []

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                for i, data in enumerate(payloads):
                    # Deliberately split a UTF-8 code point across HTTP chunks.
                    cut = data.index("棚".encode()) + 1 if i < 2 else len(data) // 2
                    for part in (data[:cut], data[cut:]):
                        self.wfile.write(b"%x\r\n" % len(part) + part + b"\r\n")
                    self.wfile.flush()
                    if i in (0, 1):
                        minimum = [512, 3072][i]
                        if not gates[minimum].wait(5):
                            return
                        released.append(minimum)
                self.wfile.write(b"0\r\n\r\n")

            def log_message(self, *args):
                pass

        warnings = []
        wire = io.BytesIO()

        def notify(row):
            warnings.append(row)
            if row["minimum"] in gates:
                gates[row["minimum"]].set()

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.timeout = 8
            worker = Thread(target=server.handle_request, daemon=True)
            worker.start()
            connection = HTTPConnection(*server.server_address, timeout=8)
            try:
                start = monotonic_ns()
                connection.request("POST", "/v1/chat/completions", b"")
                with connection.getresponse() as response:
                    observed = list(watch_response(response, notify, start_ns=start,
                                                   save_bytes=wire.write, relations=True))
            finally:
                connection.close()
                for gate in gates.values():
                    gate.set()
                worker.join(9)
                self.assertFalse(worker.is_alive())
        self.assertEqual(released, [512, 3072])
        self.assertEqual(observed, events)
        self.assertEqual(wire.getvalue(), b"".join(payloads))
        self.assertEqual([(a["minimum"], a["event"]) for a in warnings], [(512, 1), (2048, 2), (3072, 2)])
        for alert in warnings:
            self.assertLessEqual(alert["at"], alert["received_chars"])
            self.assertTrue(0 <= alert["received_ns"] <= alert["elapsed_ns"])
            self.assertNotIn("棚", str(alert))

    def test_optional_scene_text_isolated_ordered_and_chunk_independent(self):
        text = json.dumps({"nodes": [{"text": "123 " * 850}, {"label": "x" * 3200}]})
        reference = None
        for n in [1, 37, 1024, len(text)]:
            wire = b"".join(frame(chunk(text[i:i+n])) for i in range(0, len(text), n))
            wire += frame(chunk("", "stop")) + DONE
            alerts = []
            list(watch_response(reply(wire), alerts.append, scene_text=True, relations=True))
            row = [(a["at"], a["kind"], a["minimum"]) for a in alerts]
            self.assertEqual(row, sorted(row))
            self.assertEqual([k for _, k, _ in row], ["text"] * 3 + ["label"] * 3)
            self.assertEqual(reference or row, row)
            reference = row
            original = []
            list(watch_response(reply(wire), original.append))
            self.assertEqual([(a["at"], a["kind"], a["minimum"]) for a in original], row[3:])
        for obj in [{"text": "x"*300, "label": "x"*300}, [{"text": "x"*300}]*20,
                    {"textual": "x"*520}, {"other": '"text":"'+"x"*520}]:
            list(watch_response(reply(frame(chunk(json.dumps(obj), "stop")) + DONE),
                                self.fail, scene_text=True))

    def test_multiline_data_with_heartbeat_and_utf8(self):
        prefix = b"\xef\xbb\xbf: ping\n\nid: id\nevent: message\n"
        obj = chunk("工具🧰\n", "stop")
        wire = prefix + frame(obj).replace(b"[{", b"[\ndata:{") + DONE
        self.assertEqual(list(watch_response(reply(wire), self.fail)), [obj])

    def test_transport_errors_do_not_count_as_completion(self):
        final = frame(chunk("", "length"))
        for body in (b"", b"data: ", final, final + DONE[:-1], frame(chunk("x")) + DONE,
                     b"data: nope\n\n", b"data: \xff\n\n", frame({"error": {}}),
                     frame({"choices": "x"}), final + final + DONE, final + frame(chunk("x")) + DONE,
                     frame({"choices": [{"delta": {"content": 1}}]}),
                     frame({"choices": [{"index": 1}]}), frame({"choices": [{}, {}]})):
            with self.subTest(body=body), self.assertRaises(StreamError):
                list(watch_response(reply(body), self.fail))
        with self.assertRaises(StreamError):
            list(decode_sse(reply(final + DONE), max_bytes=32))
        for kw in ({"status": 404}, {"mime": "application/json"}, {"encoding": "gzip"}):
            with self.assertRaises(StreamError):
                list(watch_response(reply(final + DONE, **kw), self.fail))
        self.assertEqual(list(watch_response(reply(final + DONE), self.fail)), [chunk("", "length")])

    def test_independent_responses_and_relation_notifications(self):
        half = frame(chunk('{"label":"' + "x" * 450, "length")) + DONE
        for _ in range(2):
            list(watch_response(reply(half), self.fail))
        edge = {"subject_id": "n1", "predicate": "on", "object_id": "n2"}
        data = json.dumps({"edges": [edge] * 55})
        body = frame(chunk(data, "length")) + DONE
        out = []
        list(watch_response(reply(body), out.append, relations=True))
        self.assertEqual([(r["kind"], r["copies"], r["minimum_text"]) for r in out],
                         [("edge", 4, 0), ("edge", 8, 0), ("edge", 16, 0), ("edge", 8, 3072)])
        self.assertTrue(all(r["received_chars"] == len(data) for r in out))


if __name__ == "__main__":
    unittest.main()
