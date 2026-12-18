"""git status / git diff 를 실행해 변경 정보를 모으는 모듈.

이 프로그램은 git status 와 git diff 외의 git 명령은 쓰지 않는다.
"""

import os
import subprocess


class GitError(Exception):
    """Git 관련 문제를 사용자에게 알릴 때 쓰는 오류."""


def first_line(text: str) -> str:
    """여러 줄 문자열에서 비어 있지 않은 첫 줄만 돌려준다."""
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def run_git(args: list[str]) -> subprocess.CompletedProcess:
    """git 명령을 실행하고 결과(종료코드, 출력, 오류 출력)를 돌려준다."""
    # core.quotepath=false: 한글 파일명이 "\355\225..." 처럼 깨지지 않게 한다.
    command = ["git", "-c", "core.quotepath=false", *args]
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError:
        raise GitError("git이 설치되어 있지 않거나 PATH에 없습니다.")


def ensure_git_repo() -> None:
    """현재 폴더가 Git 저장소의 루트인지 확인하고, 아니면 GitError 를 낸다."""
    result = run_git(["status", "--porcelain"])
    if result.returncode != 0:
        raise GitError(
            "현재 폴더는 Git 저장소가 아닙니다. "
            "'git init'으로 초기화한 프로젝트 루트에서 실행해 주세요. "
            f"(git: {first_line(result.stderr)})"
        )
    # .git 은 폴더일 수도, 파일일 수도 있어서(worktree 등) exists 로 확인한다.
    if not os.path.exists(".git"):
        raise GitError("프로젝트 루트(.git이 있는 폴더)에서 실행해 주세요.")


def parse_branch(header: str) -> str:
    """git status -b 의 첫 줄('## ...')에서 현재 브랜치 이름을 꺼낸다."""
    text = header[3:] if header.startswith("## ") else header
    for prefix in ("No commits yet on ", "Initial commit on "):
        if text.startswith(prefix):
            return text[len(prefix):].strip()
    if text.startswith("HEAD (no branch)"):
        return "(detached HEAD)"
    # 예: "feat/x...origin/feat/x [ahead 1]" -> "feat/x"
    return text.split("...")[0].split(" ")[0]


def get_status() -> tuple[str, list[str]]:
    """git status 를 실행해 (브랜치 이름, 변경 파일 줄 목록)을 돌려준다."""
    result = run_git(["status", "--porcelain=v1", "-b"])
    if result.returncode != 0:
        raise GitError(f"git status 실행에 실패했습니다. (git: {first_line(result.stderr)})")
    lines = result.stdout.splitlines()
    branch = ""
    if lines and lines[0].startswith("## "):
        branch = parse_branch(lines[0])
        lines = lines[1:]
    status_lines = [line for line in lines if line.strip()]
    return branch, status_lines


def status_paths(status_lines: list[str]) -> list[str]:
    """status 줄 목록에서 파일 경로만 뽑아 돌려준다."""
    paths = []
    for line in status_lines:
        path = line[3:]
        # 이름 변경(R  옛이름 -> 새이름)은 새 이름을 쓴다.
        if " -> " in path:
            path = path.split(" -> ")[-1]
        # 공백이 든 경로는 git 이 "..." 로 감싸므로 따옴표를 뗀다.
        paths.append(path.strip('"'))
    return paths


def get_commit_diff() -> str:
    """아직 커밋하지 않은 변경(스테이징된 것 + 안 된 것)의 diff 를 돌려준다."""
    # --cached 는 첫 커밋 전(HEAD 없음)에도 동작한다.
    staged = run_git(["diff", "--cached", "--no-color", "--no-ext-diff"])
    unstaged = run_git(["diff", "--no-color", "--no-ext-diff"])
    for result in (staged, unstaged):
        if result.returncode != 0:
            raise GitError(f"git diff 실행에 실패했습니다. (git: {first_line(result.stderr)})")
    return staged.stdout + unstaged.stdout


def get_pr_diff() -> str:
    """main 브랜치 대비 현재 브랜치의 변경(git diff main...HEAD)을 돌려준다."""
    result = run_git(["diff", "--no-color", "--no-ext-diff", "main...HEAD"])
    if result.returncode != 0:
        raise GitError(
            "'main' 브랜치와 비교할 수 없습니다. "
            "로컬에 main 브랜치가 있는지, 현재 브랜치에 커밋이 1개 이상 있는지 확인해 주세요. "
            f"(git: {first_line(result.stderr)})"
        )
    return result.stdout


def split_diff_by_file(diff: str) -> list[tuple[str, str]]:
    """diff 텍스트를 파일별 조각 [(경로, 조각 텍스트), ...] 으로 나눈다."""
    chunks = []
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            # 예: "diff --git a/main.py b/main.py" -> "main.py"
            path = line.rstrip("\n").rsplit(" b/", 1)[-1].strip('"')
            chunks.append([path, line])
        elif chunks:
            chunks[-1][1] += line
        else:
            # 첫 "diff --git" 줄보다 앞에 글이 있으면(보통은 없음) 경로 없이 둔다.
            chunks.append(["", line])
    return [(path, text) for path, text in chunks]
