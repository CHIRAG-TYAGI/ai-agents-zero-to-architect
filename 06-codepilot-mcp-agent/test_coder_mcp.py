import os
import tempfile
from pathlib import Path

import pytest

import coder_mcp


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()
    monkeypatch.setattr(coder_mcp, "WORKSPACE_ROOT", root.resolve())
    return root


@pytest.mark.parametrize("value", ["../outside.txt", "sub/../../outside", "C:\\temp\\x.py", "\\\\server\\share\\x", ".env", ".env.local", "nested/secret.KEY", "nested/id.pem", ".git/config", ".venv/pyvenv.cfg", "CON.txt", "dir/file:stream"])
def test_rejects_traversal_and_protected_paths(workspace, value):
    with pytest.raises(coder_mcp.PathSecurityError):
        coder_mcp.safe_path(value, allow_missing=True)


def test_allows_workspace_relative_path(workspace):
    assert coder_mcp.safe_path("src/new.py", allow_missing=True) == workspace / "src" / "new.py"


def test_symlink_escape_is_rejected_where_supported(workspace, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("do not read", encoding="utf-8")
    link = workspace / "escape"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlink creation is unavailable")
    with pytest.raises(coder_mcp.PathSecurityError):
        coder_mcp.safe_path("escape/secret.txt")
    assert "do not read" not in coder_mcp.list_files_impl()
    assert "do not read" not in coder_mcp.search_code_impl("do not read")


def test_exact_edit_preview_and_apply(workspace):
    path = workspace / "sample.py"
    path.write_text("before\nold value\nafter\n", encoding="utf-8")
    diff = coder_mcp.preview_edit_impl("sample.py", "old value", "new value")
    assert "-old value" in diff and "+new value" in diff
    assert "old value" in path.read_text(encoding="utf-8")
    assert coder_mcp.apply_edit_impl("sample.py", "old value", "new value").startswith("Updated sample.py")
    assert path.read_text(encoding="utf-8") == "before\nnew value\nafter\n"


def test_edit_rejects_missing_or_ambiguous_old_text(workspace):
    path = workspace / "sample.txt"
    path.write_text("same same", encoding="utf-8")
    assert "ambiguous" in coder_mcp.preview_edit_impl("sample.txt", "same", "new")
    assert "not found" in coder_mcp.apply_edit_impl("sample.txt", "missing", "new")


def test_write_refuses_overwrite_unless_requested(workspace):
    path = workspace / "note.txt"
    assert "Wrote note.txt" in coder_mcp.write_new_file_impl("note.txt", "first")
    assert "already exists" in coder_mcp.write_new_file_impl("note.txt", "second")
    assert path.read_text(encoding="utf-8") == "first"
    assert "Wrote note.txt" in coder_mcp.write_new_file_impl("note.txt", "second", overwrite=True)
    assert path.read_text(encoding="utf-8") == "second"


def test_command_allowlist_and_shell_rejection(workspace):
    argv, _ = coder_mcp._parse_verification_command("pytest -q")
    assert argv[-2:] == ["-m", "pytest"] or argv[-1] == "-q"
    (workspace / "coder_mcp.py").write_text("value = 1\n", encoding="utf-8")
    argv, label = coder_mcp._parse_verification_command("python -m py_compile coder_mcp.py")
    assert label == "py_compile" and argv[-1].endswith("coder_mcp.py")
    argv, label = coder_mcp._parse_verification_command("git status --short")
    assert label == "git status"
    for command in ["pytest; whoami", "pytest > out.txt", "python -c print(1)", "python -m py_compile ..\\secret.py", "python -m py_compile C:\\temp\\x.py", "git status --ignored"]:
        with pytest.raises(coder_mcp.ToolInputError):
            coder_mcp._parse_verification_command(command)


def test_run_command_reports_exit_code(workspace):
    (workspace / "ok.py").write_text("value = 1\n", encoding="utf-8")
    result = coder_mcp.run_command_impl("python -m py_compile ok.py", timeout_sec=10)
    assert "Exit code: 0" in result


def test_edit_preserves_windows_crlf_when_llm_uses_lf(workspace):
    path = workspace / "win.py"
    path.write_bytes(b"line1\r\nold_a\r\nold_b\r\nline4\r\n")
    diff = coder_mcp.preview_edit_impl("win.py", "old_a\nold_b", "new_a\nnew_b")
    assert "-old_a" in diff and "+new_b" in diff
    assert coder_mcp.apply_edit_impl("win.py", "old_a\nold_b", "new_a\nnew_b").startswith("Updated win.py")
    assert path.read_bytes() == b"line1\r\nnew_a\r\nnew_b\r\nline4\r\n"