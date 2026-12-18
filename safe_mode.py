"""--safe-mode 기능: (A) 민감정보 마스킹 + (B) 전송량 제한.

수치(10개 파일, 200줄)와 마스킹 규칙은 고정값이며 옵션으로 바꿀 수 없다.
"""

import re

from git_collector import split_diff_by_file

MAX_FILES = 10   # AI에 보낼 최대 파일 수
MAX_LINES = 200  # AI에 보낼 최대 diff 줄 수

# (이름, 정규식, 바꿀 문자열). 위에서부터 차례로 적용한다.
MASK_RULES = [
    # Google 키는 AIza... 형식과 AQ.... 형식이 있다.
    (
        "Google API Key",
        re.compile(r"AIza[0-9A-Za-z_\-]{35}|\bAQ\.[0-9A-Za-z_\-]{20,}"),
        "[MASKED_API_KEY]",
    ),
    ("sk- 형 API Key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"), "[MASKED_API_KEY]"),
    (
        "키=값 비밀",
        # 이름에 api_key/secret/token/password 가 들어 있고 = 또는 : 뒤에 값이 오는 경우
        # 예: AI_API_KEY="abcd1234" -> AI_API_KEY=[MASKED], "apiKey": "x..." -> "apiKey": [MASKED]
        # (?!['\"]?\[MASKED) : 위 규칙으로 이미 가린 값은 다시 세지 않는다.
        re.compile(
            r"(?i)([\w-]*(?:api[_-]?key|secret(?:[_-]?key)?|token|password)['\"]?\s*[:=]\s*)"
            r"(?!['\"]?\[MASKED)(\"[^\"\n]+\"|'[^'\n]+'|[^\s'\",;]{4,})"
        ),
        r"\1[MASKED]",
    ),
    ("이메일", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "[MASKED_EMAIL]"),
]


def mask_sensitive(text: str) -> tuple[str, int]:
    """규칙에 맞는 민감정보를 가리고 (가린 글, 가린 건수)를 돌려준다."""
    total = 0
    for _name, pattern, replacement in MASK_RULES:
        text, count = pattern.subn(replacement, text)
        total += count
    return text, total


def limit_diff(diff: str) -> tuple[str, int, int, int, int]:
    """diff 를 앞에서부터 최대 10개 파일, 200줄까지만 남긴다.

    돌려주는 값: (남긴 diff, 남긴 파일 수, 전체 파일 수, 남긴 줄 수, 전체 줄 수)
    """
    chunks = split_diff_by_file(diff)
    total_files = sum(1 for path, _text in chunks if path)
    total_lines = len(diff.splitlines())

    kept_text = "".join(text for _path, text in chunks[:MAX_FILES])
    kept = kept_text.splitlines()[:MAX_LINES]
    kept_files = sum(1 for line in kept if line.startswith("diff --git "))
    kept_lines = len(kept)

    limited = "\n".join(kept)
    if kept_lines < total_lines:
        limited += (
            f"\n... (safe-mode: 전체 {total_files}개 파일/{total_lines}줄 중 "
            f"{kept_files}개 파일/{kept_lines}줄만 전송)"
        )
    elif diff.endswith("\n"):
        limited += "\n"
    return limited, kept_files, total_files, kept_lines, total_lines


def apply_safe_mode(diff: str) -> tuple[str, int, str, bool]:
    """마스킹을 먼저 하고, 그다음 전송량을 제한한다.

    돌려주는 값: (처리한 diff, 마스킹 건수, 크기 요약 문구, 잘렸는지 여부)
    """
    # 먼저 자르면 비밀값이 잘린 채로 남아 규칙에 안 걸릴 수 있으므로 마스킹이 먼저다.
    masked, count = mask_sensitive(diff)
    limited, kept_files, total_files, kept_lines, total_lines = limit_diff(masked)
    size_text = (
        f"diff {total_files}개 파일/{total_lines}줄 → {kept_files}개 파일/{kept_lines}줄 전송"
    )
    return limited, count, size_text, kept_lines < total_lines
