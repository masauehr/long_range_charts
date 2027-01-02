"""公開の push のやり直し（build_site.push_with_retry）のテスト。"""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build_site  # noqa: E402


def _fake(monkeypatch, fail_times):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if len(calls) <= fail_times:
            raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(build_site.subprocess, "run", run)
    monkeypatch.setattr(build_site.time, "sleep", lambda s: None)
    return calls


def test_retry_then_success(monkeypatch):
    calls = _fake(monkeypatch, 2)
    build_site.push_with_retry(["git", "push"], ".")
    assert len(calls) == 3


def test_give_up_after_tries(monkeypatch):
    calls = _fake(monkeypatch, 9)
    with pytest.raises(subprocess.CalledProcessError):
        build_site.push_with_retry(["git", "push"], ".")
    assert len(calls) == 3
