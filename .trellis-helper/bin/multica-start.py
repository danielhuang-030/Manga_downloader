#!/usr/bin/env python3
# Managed by Trellis Helper: quick-setup 會覆寫本檔；本地修改請改放其他檔案。
"""Multica 啟動入口：在 Multica run 中載入 Trellis SessionStart、multica.md 與情境資訊。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Callable


HOOK_RELATIVE_PATH = Path(".claude/hooks/session-start.py")
CONSUMER_GUIDE_RELATIVE_PATH = Path(".trellis/spec/guides/plugins/multica.md")
HOOK_TIMEOUT_SECONDS = 60
GIT_TIMEOUT_SECONDS = 5
STDERR_SUMMARY_LIMIT = 400
PROJECT_DIR_ENV_VARS = frozenset(
    {
        "CLAUDE_PROJECT_DIR",
        "QODER_PROJECT_DIR",
        "CODEBUDDY_PROJECT_DIR",
        "FACTORY_PROJECT_DIR",
        "CURSOR_PROJECT_DIR",
        "GEMINI_PROJECT_DIR",
        "KIRO_PROJECT_DIR",
        "COPILOT_PROJECT_DIR",
        "TRAE_PROJECT_DIR",
        "ZCODE_PROJECT_DIR",
    }
)


def _find_nearest_git_boundary(start_dir: Path) -> Path | None:
    """從 start_dir 向上找最近一個含 .git（目錄或 gitfile）的目錄。"""
    resolved = start_dir.resolve()
    for candidate in (resolved, *resolved.parents):
        if os.path.lexists(candidate / ".git"):
            return candidate
    return None


def _find_upward(start_dir: Path, predicate: Callable[[Path], bool]) -> Path | None:
    """從 start_dir 向上搜尋第一個符合 predicate 的目錄，並遵守 Git 邊界上限。

    若目前位於 Git working tree 內，搜尋上限為 git rev-parse --show-toplevel；
    若 Git 查詢失敗（git 不存在、逾時、非零結束），則退回從目前目錄向上找最近一個
    含 .git（目錄或 gitfile）的目錄作為搜尋上限，避免 linked worktree 越界讀取
    主目錄的資源。完全找不到 .git 時才無上限往上搜尋。
    """
    toplevel_raw = _run_git(start_dir, ["rev-parse", "--show-toplevel"])
    boundary = (
        Path(toplevel_raw).resolve()
        if toplevel_raw is not None
        else _find_nearest_git_boundary(start_dir)
    )

    search_start = start_dir.resolve() if boundary is not None else start_dir
    for candidate in (search_start, *search_start.parents):
        if (
            boundary is not None
            and candidate != boundary
            and boundary not in candidate.parents
        ):
            break
        try:
            matched = predicate(candidate)
        except OSError:
            matched = False
        if matched:
            return candidate
        if boundary is not None and candidate == boundary:
            break
    return None


def find_project_root(start_dir: Path) -> Path | None:
    """從目前目錄向上搜尋，回傳第一個包含 .claude/hooks/session-start.py 的目錄。"""
    return _find_upward(start_dir, lambda c: (c / HOOK_RELATIVE_PATH).is_file())


def find_guide_root(start_dir: Path) -> Path | None:
    """從目前目錄向上搜尋，回傳第一個包含 .trellis/ 目錄的專案根目錄。"""
    return _find_upward(start_dir, lambda c: (c / ".trellis").is_dir())


def build_hook_env(base_env: dict[str, str], project_root: Path) -> dict[str, str]:
    """建立 session-start hook 子程序環境變數。

    - 移除 *_NON_INTERACTIVE，避免入口腳本明確呼叫時被跳過。
    - 移除 CLAUDE_ENV_FILE 並設 PYTHONDONTWRITEBYTECODE=1，避免修改使用者檔案或產生 bytecode。
    - 移除 hook 平台清單中的所有 *_PROJECT_DIR，改設 CLAUDE_PROJECT_DIR=<project_root>，
      避免宿主環境的主目錄覆蓋目前 worktree。
    - 保留 TRELLIS_HOOKS／TRELLIS_DISABLE_HOOKS 等明確停用旗標。
    """
    env = {
        key: value
        for key, value in base_env.items()
        if not key.endswith("_NON_INTERACTIVE")
        and key != "CLAUDE_ENV_FILE"
        and key not in PROJECT_DIR_ENV_VARS
    }
    env["CLAUDE_PROJECT_DIR"] = str(project_root)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _summarize_stderr(stderr: str) -> str:
    text = " ".join(stderr.strip().split())
    if len(text) > STDERR_SUMMARY_LIMIT:
        return text[:STDERR_SUMMARY_LIMIT] + "..."
    return text


def run_session_start_hook(project_root: Path) -> str:
    """執行專案的 .claude/hooks/session-start.py 並回傳要輸出的內容或警告。"""
    hook_path = project_root / HOOK_RELATIVE_PATH
    payload = json.dumps(
        {
            "hook_event_name": "SessionStart",
            "source": "startup",
            "cwd": str(project_root),
        },
        ensure_ascii=False,
    )
    child_env = build_hook_env(dict(os.environ), project_root)

    try:
        result = subprocess.run(
            [sys.executable, str(hook_path)],
            cwd=str(project_root),
            input=payload,
            env=child_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=HOOK_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return f"警告：執行 {hook_path} 逾時（超過 {HOOK_TIMEOUT_SECONDS} 秒），略過 SessionStart 注入。"
    except OSError as exc:
        return f"警告：無法執行 {hook_path}（{exc}），略過 SessionStart 注入。"

    stderr_summary = _summarize_stderr(result.stderr or "")
    if result.returncode != 0:
        detail = f"；stderr：{stderr_summary}" if stderr_summary else ""
        return (
            f"警告：{hook_path} 結束碼非零（exit {result.returncode}）{detail}，"
            "略過 SessionStart 注入。"
        )

    raw_stdout = result.stdout or ""
    if not raw_stdout.strip():
        detail = f"；stderr：{stderr_summary}" if stderr_summary else ""
        return f"警告：{hook_path} 未輸出內容{detail}。"

    try:
        parsed = json.loads(raw_stdout)
    except json.JSONDecodeError:
        return raw_stdout.rstrip("\r\n")

    if isinstance(parsed, dict):
        hook_specific = parsed.get("hookSpecificOutput")
        if isinstance(hook_specific, dict):
            additional = hook_specific.get("additionalContext")
            if isinstance(additional, str) and additional.strip():
                return additional.rstrip("\r\n")
        top_level = parsed.get("additional_context")
        if isinstance(top_level, str) and top_level.strip():
            return top_level.rstrip("\r\n")
        return f"警告：{hook_path} 回傳的 JSON 未包含 additionalContext。"

    return raw_stdout.rstrip("\r\n")


def load_multica_guide(guide_root: Path | None) -> tuple[str | None, str | None]:
    """讀取 multica.md 全文；優先專案內 guide，否則於 Helper template 存在時回退讀取。"""
    candidates: list[Path] = []
    if guide_root is not None:
        candidates.append(guide_root / CONSUMER_GUIDE_RELATIVE_PATH)

    try:
        resolved_self = Path(__file__).resolve()
    except OSError:
        resolved_self = None

    if resolved_self is not None and len(resolved_self.parents) > 2:
        canonical = resolved_self.parents[2] / "spec/plugins/multica.md"
        if canonical not in candidates:
            candidates.append(canonical)

    for candidate in candidates:
        try:
            if not candidate.is_file():
                continue
            content = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if content.strip():
            return content.rstrip("\r\n"), str(candidate)
    return None, None


def _run_git(cwd: Path, args: list[str]) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    if result.returncode != 0:
        return None
    output = result.stdout.rstrip("\r\n")
    return output or None


def detect_git_info(target_dir: Path) -> tuple[str, str]:
    """取得目前 git 分支與是否為 linked worktree。"""
    branch = _run_git(target_dir, ["rev-parse", "--abbrev-ref", "HEAD"]) or "未知"
    git_dir_raw = _run_git(target_dir, ["rev-parse", "--git-dir"])
    common_dir_raw = _run_git(target_dir, ["rev-parse", "--git-common-dir"])
    if not git_dir_raw or not common_dir_raw:
        return branch, "未知"

    git_dir = (target_dir / git_dir_raw).resolve()
    common_dir = (target_dir / common_dir_raw).resolve()
    is_linked = "是" if git_dir != common_dir else "否"
    return branch, is_linked


def format_context_block(
    cwd: Path,
    project_root: Path | None,
    guide_root: Path | None = None,
) -> str:
    """組合 Multica 情境資訊區塊。"""
    agent_name = os.environ.get("MULTICA_AGENT_NAME", "").strip() or "（未設定）"
    agent_id = os.environ.get("MULTICA_AGENT_ID", "").strip()
    trellis_context_id = os.environ.get("TRELLIS_CONTEXT_ID", "").strip()
    if not trellis_context_id:
        trellis_context_id = "未設定：請 export TRELLIS_CONTEXT_ID=<issue 編號> 後重跑"

    display_root = project_root if project_root is not None else guide_root
    git_target = display_root if display_root is not None else cwd
    branch, linked_worktree = detect_git_info(git_target)

    lines = [
        f"MULTICA_AGENT_NAME: {agent_name}",
        f"MULTICA_AGENT_ID: {agent_id}",
        f"目前目錄 (cwd): {cwd}",
        f"專案根目錄: {display_root if display_root is not None else '（未找到）'}",
        f"Git 分支: {branch}",
        f"Linked worktree: {linked_worktree}",
        f"TRELLIS_CONTEXT_ID: {trellis_context_id}",
    ]
    return "\n".join(lines)


def main() -> int:
    if not os.environ.get("MULTICA_AGENT_ID", "").strip():
        return 0

    cwd = Path.cwd()
    project_root = find_project_root(cwd)
    guide_root = find_guide_root(cwd)
    effective_guide_root = guide_root if guide_root is not None else project_root

    if project_root is None:
        session_output = "警告：找不到 .claude/hooks/session-start.py，略過 SessionStart 注入。"
    else:
        session_output = run_session_start_hook(project_root)

    guide_text, _ = load_multica_guide(effective_guide_root)
    if guide_text is None:
        guide_output = "警告：找不到 multica.md，無法載入 Multica 規範。"
    else:
        guide_output = guide_text

    context_output = format_context_block(
        cwd, project_root, guide_root=effective_guide_root
    )

    sections = [
        f"<trellis-session-start>\n{session_output}\n</trellis-session-start>",
        f"<multica-guide>\n{guide_output}\n</multica-guide>",
        f"<multica-context>\n{context_output}\n</multica-context>",
    ]
    print("\n\n".join(sections))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
