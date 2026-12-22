"""Workspace-scoped MCP stdio tools for a local coding agent."""
from __future__ import annotations

import difflib
import fnmatch
import os
import re
import shlex
import stat
import subprocess
import sys
from pathlib import Path, PureWindowsPath
from typing import Iterable

from mcp.server.mcpserver import MCPServer


class PathSecurityError(ValueError):
    pass


class ToolInputError(ValueError):
    pass

_SKIP_NAMES = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
_PROTECTED_EXACT = {".git", ".venv"}
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def _canonical_root(root: str | Path) -> Path:
    try:
        candidate = Path(root).expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        raise PathSecurityError("Workspace root could not be resolved.") from None
    if not candidate.is_dir():
        raise PathSecurityError("Workspace root must be a directory.")
    return candidate


WORKSPACE_ROOT = _canonical_root(os.getenv("WORKSPACE_ROOT") or Path.cwd())
server = MCPServer("mini-coder-workspace")


def set_workspace_root(root: str | Path) -> Path:
    global WORKSPACE_ROOT
    WORKSPACE_ROOT = _canonical_root(root)
    return WORKSPACE_ROOT


def _is_protected_component(component: str) -> bool:
    folded = component.casefold()
    if folded in _PROTECTED_EXACT or folded.startswith(".env"):
        return True
    if folded.endswith(".key") or folded.endswith(".pem"):
        return True
    return False


def _is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = getattr(info, "st_file_attributes", 0)
    return bool(attrs & _REPARSE_POINT)


def _inside_root(target: Path) -> bool:
    try:
        return os.path.commonpath((os.path.normcase(str(WORKSPACE_ROOT)), os.path.normcase(str(target)))) == os.path.normcase(str(WORKSPACE_ROOT))
    except (ValueError, OSError):
        return False


def safe_path(user_path: str, *, allow_missing: bool = False) -> Path:
    if not isinstance(user_path, str) or not user_path or "\x00" in user_path:
        raise PathSecurityError("Invalid workspace-relative path.")
    normalized = user_path.replace("\\", "/")
    win = PureWindowsPath(user_path)
    if win.is_absolute() or win.drive or normalized.startswith("/"):
        raise PathSecurityError("Absolute paths are not allowed.")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        raise PathSecurityError("Parent traversal is not allowed.")
    for part in parts:
        if _is_protected_component(part):
            raise PathSecurityError("Access to protected paths is not allowed.")
        if ":" in part or part != part.rstrip(" ."):
            raise PathSecurityError("Windows-special path syntax is not allowed.")
        stem = part.split(".", 1)[0].casefold()
        if stem in {"con", "prn", "aux", "nul"} or re.fullmatch(r"(?:com|lpt)[1-9]", stem):
            raise PathSecurityError("Windows device paths are not allowed.")
    candidate = WORKSPACE_ROOT
    for part in parts:
        candidate = candidate / part
        if _is_reparse(candidate):
            raise PathSecurityError("Symlink or junction paths are not allowed.")
    try:
        resolved = candidate.resolve(strict=not allow_missing)
    except (OSError, RuntimeError):
        if allow_missing:
            resolved = candidate.resolve(strict=False)
        else:
            raise PathSecurityError("Path could not be resolved inside the workspace.") from None
    if not _inside_root(resolved):
        raise PathSecurityError("Path is outside the workspace.")
    return resolved


def _safe_error(exc: Exception) -> str:
    if isinstance(exc, PathSecurityError):
        return f"Path rejected: {exc}"
    if isinstance(exc, ToolInputError):
        return f"Input rejected: {exc}"
    return f"Operation failed ({type(exc).__name__})."


def _skip_name(name: str) -> bool:
    folded = name.casefold()
    return folded in _SKIP_NAMES or folded.startswith(".env") or folded.endswith(".key") or folded.endswith(".pem")


def _relative(path: Path) -> str:
    return path.relative_to(WORKSPACE_ROOT).as_posix() or "."


def _walk_files(start: Path, max_depth: int) -> Iterable[tuple[Path, int]]:
    stack: list[tuple[Path, int]] = [(start, 0)]
    while stack:
        directory, depth = stack.pop()
        try:
            entries = sorted(os.scandir(directory), key=lambda item: item.name.casefold(), reverse=True)
        except OSError:
            continue
        for entry in entries:
            if _skip_name(entry.name):
                continue
            child = Path(entry.path)
            try:
                if _is_reparse(child):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if depth < max_depth:
                        stack.append((child, depth + 1))
                elif entry.is_file(follow_symlinks=False):
                    yield child, depth + 1
            except OSError:
                continue


def list_files_impl(subdir: str = ".", max_depth: int = 3) -> str:
    try:
        if max_depth < 0 or max_depth > 12:
            raise ToolInputError("max_depth must be between 0 and 12.")
        target = safe_path(subdir)
        if not target.is_dir():
            raise ToolInputError("subdir must name a directory.")
        rows = [_relative(target)] if target != WORKSPACE_ROOT else ["."]
        for path, _ in _walk_files(target, max_depth):
            rows.append(_relative(path))
        # Include directories without following reparse points.
        for current, dirs, _files in os.walk(target, followlinks=False):
            current_path = Path(current)
            level = len(current_path.relative_to(target).parts)
            if level >= max_depth:
                dirs[:] = []
            dirs[:] = [name for name in dirs if not _skip_name(name) and not _is_reparse(current_path / name)]
            rows.extend(_relative(current_path / name) + "/" for name in dirs)
        unique = sorted(set(rows), key=str.casefold)
        return "\n".join(unique[:1000]) if unique else "(no files)"
    except Exception as exc:
        return _safe_error(exc)


def search_code_impl(pattern: str, file_glob: str = "*") -> str:
    try:
        if not pattern or len(pattern) > 2000:
            raise ToolInputError("pattern must contain 1–2000 characters.")
        try:
            regex = re.compile(pattern)
        except re.error as exc:
            raise ToolInputError(f"Invalid regular expression ({exc.__class__.__name__}).") from None
        matches: list[str] = []
        for path, _ in _walk_files(WORKSPACE_ROOT, 20):
            relative = _relative(path)
            if not (fnmatch.fnmatchcase(path.name, file_glob) or fnmatch.fnmatchcase(relative, file_glob)):
                continue
            try:
                with path.open("r", encoding="utf-8", errors="replace") as stream:
                    for line_no, line in enumerate(stream, 1):
                        if regex.search(line):
                            matches.append(f"{relative}:{line_no}: {line.rstrip()}")
                            if len(matches) >= 50:
                                return "\n".join(matches) + "\n(match limit: 50)"
            except OSError:
                continue
        return "\n".join(matches) if matches else "(no matches)"
    except Exception as exc:
        return _safe_error(exc)


def read_file_impl(path: str, start_line: int = 1, end_line: int = 120) -> str:
    try:
        if start_line < 1 or end_line < start_line or end_line - start_line > 2000:
            raise ToolInputError("Line range must be positive and no wider than 2001 lines.")
        target = safe_path(path)
        if not target.is_file():
            raise ToolInputError("path must name a file.")
        with target.open("r", encoding="utf-8", errors="replace", newline="") as stream:
            lines = stream.readlines()
        return "\n".join(f"{i}: {lines[i - 1].rstrip()}" for i in range(start_line, min(end_line, len(lines)) + 1)) or "(empty range)"
    except Exception as exc:
        return _safe_error(exc)


def _read_text(target: Path) -> str:
    with target.open("r", encoding="utf-8", newline="") as stream:
        return stream.read()


def _edit_result(path: str, old_text: str, new_text: str) -> tuple[Path, str, str]:
    if not old_text:
        raise ToolInputError("old_text must not be empty.")
    target = safe_path(path)
    if not target.is_file():
        raise ToolInputError("path must name an existing file.")
    original = _read_text(target)
    match_old, match_new = old_text, new_text
    count = original.count(match_old)
    if count == 0 and "\r\n" in original and "\r" not in old_text:
        crlf_old = old_text.replace("\n", "\r\n")
        crlf_count = original.count(crlf_old)
        if crlf_count > 0:
            match_old = crlf_old
            match_new = new_text.replace("\r\n", "\n").replace("\n", "\r\n")
            count = crlf_count
    if count == 0:
        raise ToolInputError("old_text was not found exactly in the target file.")
    if count > 1:
        raise ToolInputError("old_text is ambiguous; it occurs more than once.")
    updated = original.replace(match_old, match_new, 1)
    return target, original, updated


def preview_edit_impl(path: str, old_text: str, new_text: str) -> str:
    try:
        target, original, updated = _edit_result(path, old_text, new_text)
        diff = "".join(difflib.unified_diff(original.splitlines(keepends=True), updated.splitlines(keepends=True), fromfile=f"a/{_relative(target)}", tofile=f"b/{_relative(target)}"))
        return diff or "(no change)"
    except Exception as exc:
        return _safe_error(exc)


def apply_edit_impl(path: str, old_text: str, new_text: str) -> str:
    try:
        target, _original, updated = _edit_result(path, old_text, new_text)
        with target.open("w", encoding="utf-8", newline="") as stream:
            stream.write(updated)
        return f"Updated {_relative(target)} (one exact replacement)."
    except Exception as exc:
        return _safe_error(exc)


def write_new_file_impl(path: str, content: str, overwrite: bool = False) -> str:
    try:
        target = safe_path(path, allow_missing=True)
        # Validate each ancestor again immediately before creating directories/writing.
        relative_parts = target.relative_to(WORKSPACE_ROOT).parts
        current = WORKSPACE_ROOT
        for part in relative_parts[:-1]:
            current = current / part
            if _is_reparse(current):
                raise PathSecurityError("Symlink or junction paths are not allowed.")
            if not current.exists():
                current.mkdir()
            if not current.is_dir():
                raise ToolInputError("A parent path is not a directory.")
        if _is_reparse(target):
            raise PathSecurityError("Symlink or junction paths are not allowed.")
        if target.exists() and not overwrite:
            raise ToolInputError("File already exists; set overwrite=true to replace it.")
        with target.open("w" if overwrite else "x", encoding="utf-8", newline="") as stream:
            stream.write(content)
        return f"Wrote {_relative(target)} ({len(content)} characters)."
    except Exception as exc:
        return _safe_error(exc)


def _parse_verification_command(command: str) -> tuple[list[str], str]:
    if not isinstance(command, str) or not command.strip():
        raise ToolInputError("command is empty.")
    if len(command) > 2000 or "\n" in command or "\r" in command:
        raise ToolInputError("command is too long or contains a line break.")
    if re.search(r"[;&|<>`]|\$\(|\$\{|%[^%]+%", command):
        raise ToolInputError("Shell chaining, redirection, expansion, and metacharacters are not allowed.")
    try:
        raw_args = shlex.split(command, posix=False)
        args = []
        for item in raw_args:
            if len(item) >= 2 and item[0] == item[-1] and item[0] in ("'", '"'):
                item = item[1:-1]
            elif item.startswith(("'", '"')) or item.endswith(("'", '"')):
                raise ValueError("unbalanced quotes")
            args.append(item)
    except ValueError:
        raise ToolInputError("command quoting is invalid.") from None
    if not args:
        raise ToolInputError("command is empty.")
    if args[0].casefold() == "pytest":
        if any(arg not in ("-q", "-v", "-x") for arg in args[1:]):
            raise ToolInputError("pytest accepts only -q, -v, and -x here; tests run from the workspace root.")
        return [sys.executable, "-m", "pytest", *args[1:]], "pytest"
    if args[0].casefold() in {"python", "py"}:
        if len(args) < 4 or args[1:3] != ["-m", "py_compile"]:
            raise ToolInputError("python is restricted to: python -m py_compile <workspace .py files>.")
        targets: list[str] = []
        for item in args[3:]:
            if item.startswith("-") or not item.casefold().endswith(".py"):
                raise ToolInputError("py_compile arguments must be workspace-relative .py files.")
            try:
                resolved = safe_path(item)
            except PathSecurityError:
                raise ToolInputError("py_compile target must stay inside the workspace.") from None
            if not resolved.is_file():
                raise ToolInputError("py_compile target must be an existing file.")
            targets.append(str(resolved))
        return [sys.executable, "-m", "py_compile", *targets], "py_compile"
    if args[0].casefold() == "git":
        if args[1:] not in (["status"], ["status", "--short"], ["status", "--porcelain"]):
            raise ToolInputError("git is restricted to git status, optionally --short or --porcelain.")
        return ["git", *args[1:]], "git status"
    raise ToolInputError("Only pytest, python -m py_compile, and git status are allowed.")


def run_command_impl(command: str, timeout_sec: int = 30) -> str:
    try:
        if timeout_sec < 1 or timeout_sec > 120:
            raise ToolInputError("timeout_sec must be between 1 and 120.")
        argv, label = _parse_verification_command(command)
        try:
            completed = subprocess.run(argv, cwd=WORKSPACE_ROOT, shell=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout_sec, check=False)
        except subprocess.TimeoutExpired:
            return f"{label} timed out after {timeout_sec} seconds."
        output = "\n".join(part for part in (completed.stdout.strip(), completed.stderr.strip()) if part)
        if len(output) > 20000:
            output = output[:20000] + "\n(output truncated at 20,000 characters)"
        return f"Exit code: {completed.returncode}\n{output or '(no output)'}"
    except Exception as exc:
        return _safe_error(exc)


@server.tool()
def list_files(subdir: str = ".", max_depth: int = 3) -> str:
    """List workspace files under subdir, skipping private and dependency directories."""
    return list_files_impl(subdir, max_depth)


@server.tool()
def search_code(pattern: str, file_glob: str = "*") -> str:
    """Search workspace text files with a regular expression; return up to 50 file:line matches."""
    return search_code_impl(pattern, file_glob)


@server.tool()
def read_file(path: str, start_line: int = 1, end_line: int = 120) -> str:
    """Read a numbered line range from a workspace file."""
    return read_file_impl(path, start_line, end_line)


@server.tool()
def preview_edit(path: str, old_text: str, new_text: str) -> str:
    """Preview a unique exact-text replacement as a unified diff."""
    return preview_edit_impl(path, old_text, new_text)


@server.tool()
def apply_edit(path: str, old_text: str, new_text: str) -> str:
    """Apply one unique exact-text replacement within the workspace."""
    return apply_edit_impl(path, old_text, new_text)


@server.tool()
def write_new_file(path: str, content: str, overwrite: bool = False) -> str:
    """Write a workspace file, refusing to overwrite an existing file by default."""
    return write_new_file_impl(path, content, overwrite)


@server.tool()
def run_command(command: str, timeout_sec: int = 30) -> str:
    """Run an allowlisted verification command from the workspace root."""
    return run_command_impl(command, timeout_sec)


if __name__ == "__main__":
    server.run(transport="stdio")