"""notify：用本地假服务端断言请求形态，不访问外网。"""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rest_electric.config import Config  # noqa: E402
from rest_electric.errors import NotifierError, TransportError  # noqa: E402
from rest_electric.http import Response  # noqa: E402
from rest_electric.notify import (  # noqa: E402
    NullNotifier,
    PushPlusNotifier,
    ServerChanNotifier,
    make_notifier,
)


class _Handler(BaseHTTPRequestHandler):
    received: list[dict] = []

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler 约定
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        type(self).received.append({"path": self.path, "body": body})
        payload = {"code": 200, "msg": "ok"} if self.path.endswith("/send") else {"code": 0}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:  # 静音
        pass


class NotifyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def setUp(self) -> None:
        _Handler.received.clear()

    def test_serverchan_payload(self) -> None:
        ServerChanNotifier("SCTtest", endpoint=self.base, attempts=1).send("余额偏低", "正文")
        self.assertEqual(len(_Handler.received), 1)
        item = _Handler.received[0]
        self.assertEqual(item["path"], "/SCTtest.send")
        form = urllib.parse.parse_qs(item["body"])
        self.assertEqual(form["title"], ["余额偏低"])
        self.assertEqual(form["desp"], ["正文"])

    def test_pushplus_payload(self) -> None:
        PushPlusNotifier("tok123", endpoint=self.base, attempts=1).send("标题", "内容")
        item = _Handler.received[0]
        self.assertEqual(item["path"], "/send")
        payload = json.loads(item["body"])
        self.assertEqual(payload["token"], "tok123")
        self.assertEqual(payload["title"], "标题")
        self.assertEqual(payload["content"], "内容")

    def test_missing_credentials(self) -> None:
        with self.assertRaises(NotifierError):
            ServerChanNotifier("")
        with self.assertRaises(NotifierError):
            PushPlusNotifier("")

    def test_null_notifier_does_not_post(self) -> None:
        NullNotifier().send("标题", "内容")
        self.assertEqual(_Handler.received, [])


class ServerChanRecipientsTest(unittest.TestCase):
    @patch("rest_electric.notify.http.post_form")
    def test_serverchan_sends_to_both_configured_recipients(self, post_form: Mock) -> None:
        config = Mock(spec=Config, notify_channel="serverchan", http_timeout=5, http_attempts=1)
        keys = {"sendkey": "SCTowner", "extra_sendkey": "SCTroommate"}
        config.secret.side_effect = lambda section, key: keys[key]
        post_form.return_value = Response(200, b'{"code": 0}', {}, "")

        make_notifier(config).send("余额偏低", "正文")

        self.assertEqual(
            [call.args for call in post_form.call_args_list],
            [
                ("https://sctapi.ftqq.com/SCTowner.send", {"title": "余额偏低", "desp": "正文"}),
                ("https://sctapi.ftqq.com/SCTroommate.send", {"title": "余额偏低", "desp": "正文"}),
            ],
        )

    @patch("rest_electric.notify.http.post_form")
    def test_serverchan_attempts_second_recipient_after_transport_failure(self, post_form: Mock) -> None:
        post_form.side_effect = [
            TransportError("SCTowner 请求失败"),
            Response(200, b'{"code": 0}', {}, ""),
        ]
        notifier = ServerChanNotifier("SCTowner", extra_sendkey="SCTroommate", attempts=1)

        with self.assertLogs("rest_electric.notify", level="WARNING") as logs:
            notifier.send("标题", "正文")

        self.assertEqual(post_form.call_count, 2)
        self.assertIn("原收信人", logs.output[0])
        self.assertNotIn("SCTowner", logs.output[0])

    @patch("rest_electric.notify.http.post_form")
    def test_serverchan_reports_failure_when_neither_recipient_is_reached(self, post_form: Mock) -> None:
        post_form.return_value = Response(403, b"forbidden", {}, "")
        notifier = ServerChanNotifier("SCTowner", extra_sendkey="SCTroommate", attempts=1)

        with self.assertRaisesRegex(NotifierError, "原收信人.*附加收信人"):
            notifier.send("标题", "正文")

        self.assertEqual(post_form.call_count, 2)

    @patch("rest_electric.notify.http.post_form")
    def test_serverchan_sends_once_when_keys_are_identical(self, post_form: Mock) -> None:
        post_form.return_value = Response(200, b'{"code": 0}', {}, "")
        notifier = ServerChanNotifier("SCTowner", extra_sendkey="SCTowner", attempts=1)

        notifier.send("标题", "正文")

        post_form.assert_called_once()


if __name__ == "__main__":
    unittest.main()
