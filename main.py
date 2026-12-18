"""AI 커밋 메시지 / PR 초안 생성 CLI 의 진입점.

사용법:
    python main.py commit [--model M] [--temperature T] [--max-tokens N] [--safe-mode]
    python main.py pr     [--model M] [--temperature T] [--max-tokens N] [--safe-mode]

결과는 터미널에 출력만 한다. git commit / git push / PR 생성은 하지 않는다.
"""

import argparse
import sys

from ai_client import DEFAULT_MODEL, AIError, generate_text, get_api_key
from git_collector import (
    GitError,
    ensure_git_repo,
    get_commit_diff,
    get_pr_diff,
    get_status,
    split_diff_by_file,
    status_paths,
)
from message_rules import (
    COMMIT_SYSTEM_PROMPT,
    PR_SYSTEM_PROMPT,
    SAFE_MODE_NOTE,
    build_commit_prompt,
    build_pr_prompt,
    format_commit,
    format_pr,
    join_paths,
)
from safe_mode import apply_safe_mode, mask_sensitive

DEFAULT_TEMPERATURE = 1.0
DEFAULT_MAX_TOKENS = 2048
CLOSING_LINE = "-" * 22  # 결과 블록 끝 구분선


def info(msg: str) -> None:
    """진행 상황을 [INFO] 로 출력한다."""
    print(f"[INFO] {msg}", flush=True)


def warn(msg: str) -> None:
    """규칙 보정 등 주의할 점을 [WARN] 으로 출력한다."""
    print(f"[WARN] {msg}", flush=True)


def done(msg: str) -> None:
    """작업 완료를 [DONE] 으로 출력한다."""
    print(f"[DONE] {msg}", flush=True)


def error(msg: str) -> None:
    """오류를 [ERROR] 로 표준 오류(stderr)에 출력한다."""
    print(f"[ERROR] {msg}", file=sys.stderr)


def print_block(title: str, text: str) -> None:
    """'--- 제목 ---' 헤더를 붙여 결과 구획을 출력한다."""
    print(f"\n--- {title} ---\n{text}")


def build_parser() -> argparse.ArgumentParser:
    """명령(commit, pr)과 공통 옵션(--model 등)을 정의한다."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--model", default=DEFAULT_MODEL, help=f"사용할 Gemini 모델 (기본값: {DEFAULT_MODEL})")
    common.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=f"0.0~2.0, 높을수록 표현이 다양해짐 (기본값: {DEFAULT_TEMPERATURE})",
    )
    common.add_argument(
        "--max-tokens",
        type=int,
        default=DEFAULT_MAX_TOKENS,
        help=f"AI 응답 최대 토큰 수 (기본값: {DEFAULT_MAX_TOKENS})",
    )
    common.add_argument(
        "--safe-mode",
        action="store_true",
        help="민감정보 마스킹 + 최대 10개 파일/200줄만 전송",
    )

    parser = argparse.ArgumentParser(description="git status/diff 를 바탕으로 커밋 메시지 또는 PR 초안을 AI로 생성합니다.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="{commit,pr}")
    commands.add_parser("commit", parents=[common], help="커밋 메시지 생성")
    commands.add_parser("pr", parents=[common], help="PR 제목/본문 생성")
    return parser


def check_options(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """옵션 값의 범위를 검사하고, 잘못되면 종료코드 2로 끝낸다."""
    if not 0.0 <= args.temperature <= 2.0:
        parser.error("--temperature 는 0.0~2.0 사이여야 합니다.")
    if args.max_tokens < 1:
        parser.error("--max-tokens 는 1 이상이어야 합니다.")


def call_ai(args: argparse.Namespace, system_prompt: str, user_prompt: str) -> str:
    """API Key를 읽고 AI를 1번 호출해 생성된 글을 돌려준다."""
    api_key = get_api_key()
    info(f"AI API 요청 중... (모델: {args.model}, temperature: {args.temperature}, max_tokens: {args.max_tokens})")
    try:
        text, finish_reason = generate_text(
            api_key, args.model, system_prompt, user_prompt, args.temperature, args.max_tokens
        )
    finally:
        # 성공하든 실패하든 이번 실행의 호출 횟수(항상 1회)를 남긴다.
        info("AI API 호출 횟수: 1회")
    if finish_reason == "MAX_TOKENS":
        warn("응답이 --max-tokens 한도에서 잘렸을 수 있습니다.")
    return text


def run_commit(args: argparse.Namespace) -> int:
    """commit 명령: 아직 커밋하지 않은 변경으로 커밋 메시지를 만든다."""
    ensure_git_repo()
    branch, status_lines = get_status()
    info(f"Git status 수집 완료: {len(status_lines)}개 파일 변경 감지")
    if not status_lines:
        info("변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.")
        return 0
    file_paths = status_paths(status_lines)
    info(f"변경 파일: {join_paths(file_paths)}")

    diff = get_commit_diff()
    info(f"Git diff 수집 완료: {len(diff.splitlines())}줄")

    note = ""
    if args.safe_mode:
        diff, diff_masked, size_text, truncated = apply_safe_mode(diff)
        status_text, status_masked = mask_sensitive("\n".join(status_lines))
        status_lines = status_text.splitlines()
        info(f"safe-mode: 민감정보 {diff_masked + status_masked}건 마스킹, {size_text}")
        if truncated:
            note = SAFE_MODE_NOTE

    prompt = build_commit_prompt(branch, status_lines, diff, note)
    text = call_ai(args, COMMIT_SYSTEM_PROMPT, prompt)
    message, warnings = format_commit(text, file_paths)

    for w in warnings:
        warn(w)
    done("커밋 메시지 생성 완료")
    print_block("Commit Message", message)
    print(CLOSING_LINE)
    return 0


def run_pr(args: argparse.Namespace) -> int:
    """pr 명령: main 브랜치 대비 변경(main...HEAD)으로 PR 제목/본문을 만든다."""
    ensure_git_repo()
    branch, _status_lines = get_status()  # pr 에서 status 는 브랜치 이름을 얻는 데만 쓴다
    info(f"현재 브랜치: {branch}")

    diff = get_pr_diff()
    file_paths = [path for path, _text in split_diff_by_file(diff) if path]
    info(f"Git diff 수집 완료 (main...HEAD): {len(file_paths)}개 파일, {len(diff.splitlines())}줄")
    if not diff.strip():
        info("main 브랜치 대비 변경 사항이 없습니다. PR 초안을 생성하지 않고 종료합니다.")
        return 0
    info(f"변경 파일: {join_paths(file_paths)}")

    prompt_paths = file_paths
    note = ""
    if args.safe_mode:
        diff, diff_masked, size_text, truncated = apply_safe_mode(diff)
        paths_text, paths_masked = mask_sensitive("\n".join(file_paths))
        prompt_paths = paths_text.splitlines()
        info(f"safe-mode: 민감정보 {diff_masked + paths_masked}건 마스킹, {size_text}")
        if truncated:
            note = SAFE_MODE_NOTE

    prompt = build_pr_prompt(branch, prompt_paths, diff, note)
    text = call_ai(args, PR_SYSTEM_PROMPT, prompt)
    title, body, warnings = format_pr(text, file_paths, branch)

    for w in warnings:
        warn(w)
    done("PR 초안 생성 완료")
    print_block("PR Title", title)
    print_block("PR Body", body)
    print(CLOSING_LINE)
    return 0


def main(argv: list[str] | None = None) -> int:
    """옵션을 해석해 commit/pr 중 하나를 실행하고 종료코드를 돌려준다."""
    parser = build_parser()
    args = parser.parse_args(argv)
    check_options(parser, args)
    try:
        if args.command == "commit":
            return run_commit(args)
        return run_pr(args)
    except (GitError, AIError) as e:
        error(str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
