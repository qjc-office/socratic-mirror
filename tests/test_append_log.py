from __future__ import annotations
import io
import os
import stat
import sys

import pytest

import append_log


@pytest.mark.skipif(sys.platform == "win32", reason="requires POSIX permissions")
def test_appends_with_heading_and_redaction(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path / "home"))
    entry = "- 무너진 전제: 혼자 해야 빠르다\n- 메모 API_KEY=abc123"
    assert append_log.main(["--project", "demo"], io.StringIO(entry)) == 0
    log = tmp_path / "home" / "log.md"
    text = log.read_text(encoding="utf-8")
    assert "· demo" in text and "혼자 해야 빠르다" in text and "abc123" not in text
    assert stat.S_IMODE(os.stat(log).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(log.parent).st_mode) == 0o700
    assert str(log) in capsys.readouterr().out


def test_second_entry_appends(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path))
    append_log.main(["--project", "a"], io.StringIO("첫째"))
    append_log.main(["--project", "b"], io.StringIO("둘째"))
    text = (tmp_path / "log.md").read_text(encoding="utf-8")
    assert text.index("첫째") < text.index("둘째")
    assert text.count("\n## ") == 2


def test_empty_stdin_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path))
    assert append_log.main(["--project", "a"], io.StringIO("   \n")) == 1
    assert not (tmp_path / "log.md").exists()


def test_project_defaults_to_cwd_name_without_shell(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path / "home"))
    folder = 'x$(touch pwned)"; echo "' if sys.platform != "win32" else 'x$(touch pwned); echo pwned'
    weird = tmp_path / folder
    weird.mkdir()
    monkeypatch.chdir(weird)
    assert append_log.main([], io.StringIO("항목")) == 0
    text = (tmp_path / "home" / "log.md").read_text(encoding="utf-8")
    assert f"· {folder}" in text
    assert not (weird / "pwned").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks require Windows privileges")
def test_symlinked_log_refused(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    victim = tmp_path / "victim.txt"
    victim.write_text("원본", encoding="utf-8")
    (home / "log.md").symlink_to(victim)
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(home))
    assert append_log.main(["--project", "a"], io.StringIO("새면 안 되는 말")) == 1
    assert victim.read_text(encoding="utf-8") == "원본"


def test_oversized_entry_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path))
    assert append_log.main(["--project", "a"], io.StringIO("가" * (append_log.MAX_ENTRY + 1))) == 1
    assert not (tmp_path / "log.md").exists()


@pytest.mark.parametrize("errors", ["strict", "surrogateescape"])
def test_windows_stdin_decodes_utf8_not_cp949(tmp_path, monkeypatch, errors):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path))
    entry = "한글 입력 🪞"
    with io.TextIOWrapper(io.BytesIO(entry.encode("utf-8")), encoding="cp949",
                          errors=errors) as stdin:
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(sys, "stdin", stdin)
        assert append_log.main(["--project", "한글 프로젝트"]) == 0
    assert entry in (tmp_path / "log.md").read_text(encoding="utf-8")


def test_windows_log_path_stdout_is_utf8(tmp_path, monkeypatch):
    home = tmp_path / "한글_경로_🪞"
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(home))
    buffer = io.BytesIO()
    with io.TextIOWrapper(buffer, encoding="cp949") as stdout:
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(sys, "stdout", stdout)
        assert append_log.main(["--project", "한글"], io.StringIO("입력 🪞")) == 0
        stdout.flush()
        assert buffer.getvalue().decode("utf-8").strip() == str(home / "log.md")
    assert "입력 🪞" in (home / "log.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("field", ["entry", "project"])
def test_unencodable_input_rejected_before_open(tmp_path, monkeypatch, existing, field):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path))
    log = tmp_path / "log.md"
    original = "기존 로그\n".encode("utf-8")
    if existing:
        log.write_bytes(original)
    entry, project = ("잘못된 \udcff", "demo") if field == "entry" else ("정상 입력", "\udcff")
    assert append_log.main(["--project", project], io.StringIO(entry)) == 1
    if existing:
        assert log.read_bytes() == original
    else:
        assert not log.exists()


def test_invalid_utf8_stdin_leaves_no_log(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(tmp_path))
    with io.TextIOWrapper(io.BytesIO(b"invalid \xff"), encoding="cp949",
                          errors="surrogateescape") as stdin:
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(sys, "stdin", stdin)
        assert append_log.main(["--project", "demo"]) == 1
    assert not (tmp_path / "log.md").exists()


@pytest.mark.parametrize("platform", ["linux", "darwin"])
def test_posix_stdio_encoding_unchanged(tmp_path, monkeypatch, platform):
    home = tmp_path / "한글_경로"
    monkeypatch.setenv("SOCRATIC_MIRROR_HOME", str(home))
    entry = "기존 로캘 입력"
    buffer = io.BytesIO()
    with io.TextIOWrapper(io.BytesIO(entry.encode("cp949")), encoding="cp949") as stdin, \
            io.TextIOWrapper(buffer, encoding="cp949") as stdout:
        monkeypatch.setattr(sys, "platform", platform)
        monkeypatch.setattr(sys, "stdin", stdin)
        monkeypatch.setattr(sys, "stdout", stdout)
        assert append_log.main(["--project", "한글"]) == 0
        stdout.flush()
        assert buffer.getvalue().decode("cp949").strip() == str(home / "log.md")
    assert entry in (home / "log.md").read_text(encoding="utf-8")
