"""Run against the UI image with an offline stub for the API."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4


def exercise():
    import requests
    from streamlit.testing.v1 import AppTest

    class Response:
        headers = {"content-type": "text/event-stream"}
        status_code = 200
        lines = []

        def iter_lines(self, **kwargs):
            return iter(self.lines)

        def close(self):
            pass

    response = Response()
    with patch.object(requests, "post", return_value=response) as post:
        ui = AppTest.from_file("/ui/app.py", default_timeout=25).run()
        assert not ui.exception
        ui.text_input[0].set_value("sample").run()
        token = ["event: token", 'data: {"delta":"Alder [1]"}']
        good = token + [
            "event: done",
            'data: {"message_id":"m1","outcome":"generated"}',
        ]
        results = {}
        for case, lines in [
            ("normal", good),
            ("interrupted", token),
            ("invalid", ["event: token", "data: {"]),
            (
                "rate_limited",
                ["event: error", 'data: {"code":"rate_limited","message":"Slow down"}'],
            ),
        ]:
            response.lines = lines
            ui.chat_input[0].set_value("fixture").run()
            assert not ui.exception
            kwargs = post.call_args.kwargs
            assert (
                kwargs["allow_redirects"] is False
                and kwargs["headers"]["X-API-Key"] == "sample"
            )
            results[case] = ui.session_state["messages"][-1]["state_type"]
        ui.text_input[0].set_value("second").run()
        assert not ui.exception and not ui.session_state["messages"]
        print(
            json.dumps(
                dict(
                    states=results,
                    identity_reset=True,
                    redirects=False,
                    uid=os.getuid(),
                )
            )
        )
        assert results == {
            "normal": "normal",
            "interrupted": "error",
            "invalid": "error",
            "rate_limited": "rate_limited",
        }


def main():
    def docker(*args):
        return subprocess.check_output(
            ["docker", *args], text=True, timeout=140
        ).strip()

    tag = "trustrag-ui:v1-review"
    image = docker("image", "inspect", "--format={{.Id}}", tag)
    here = Path(__file__).resolve()
    name = "v1-ui-" + uuid4().hex[:10]
    docker(
        "run",
        "-d",
        "--rm",
        "--network",
        "none",
        "--cap-drop=ALL",
        "--name",
        name,
        image,
    )
    try:
        for _ in range(30):
            if (
                docker("inspect", "--format={{.State.Health.Status}}", name)
                == "healthy"
            ):
                break
            time.sleep(2)
        else:
            raise RuntimeError("UI health probe failed")
        test = docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--mount",
            f"type=bind,source={here},target=/tmp/test_ui.py,readonly",
            image,
            "python",
            "/tmp/test_ui.py",
            "inside",
        )
        result = dict(
            image=image, health="healthy", **json.loads(test.splitlines()[-1])
        )
        print(result)
        (here.parent / "ui-smoke.json").write_text(json.dumps(result, indent=2))
    finally:
        docker("stop", name)


if __name__ == "__main__":
    exercise() if sys.argv[1:] == ["inside"] else main()
