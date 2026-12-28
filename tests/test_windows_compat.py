from __future__ import annotations

import os
from pathlib import Path
import runpy
import sys

import pytest


@pytest.mark.parametrize("module, names", [
    ("test_extract_cli.py", [
        "test_out_file_is_private", "test_existing_cache_dir_permissions_tightened",
        "test_symlinked_out_file_refused", "test_unreadable_file_skipped_and_counted",
        "test_out_dir_gives_each_run_its_own_private_file", "test_symlinked_session_file_ignored",
        "test_symlinked_project_folder_ignored", "test_remove_deletes_only_extract_files",
    ]),
    ("test_append_log.py", ["test_appends_with_heading_and_redaction", "test_symlinked_log_refused"]),
    ("test_safe_io.py", ["test_atomic_write_replaces_and_is_private"]),
])
def test_windows_collection_without_geteuid(monkeypatch, module, names):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delattr(os, "geteuid", raising=False)
    namespace = runpy.run_path(str(Path(__file__).with_name(module)))
    for name in names:
        marks = namespace[name].pytestmark
        assert any(mark.name == "skipif" and mark.args == (True,) for mark in marks), name
