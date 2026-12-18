"""Google Gemini API(generateContent)를 REST로 1회 호출하는 모듈.

외부 패키지 없이 Python 표준 라이브러리(urllib)만 사용한다.
API Key는 환경변수 AI_API_KEY 에서만 읽고, 어떤 출력에도 키 값을 넣지 않는다.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 60
DEFAULT_MODEL = "gemini-3.5-flash-lite"


class AIError(Exception):
    """API Key 또는 AI 호출 관련 문제를 사용자에게 알릴 때 쓰는 오류."""


def get_api_key() -> str:
    """환경변수 AI_API_KEY 값을 돌려준다. 없으면 설정 방법을 담아 AIError 를 낸다."""
    key = os.environ.get("AI_API_KEY", "").strip()
    if not key:
        raise AIError(
            "AI_API_KEY 환경변수가 설정되지 않았습니다.\n"
            '  예) export AI_API_KEY="YOUR_KEY"   (Windows PowerShell: $env:AI_API_KEY="YOUR_KEY")'
        )
    # 헤더에 넣을 수 없는 문자가 있으면 요청 전에 막는다(키 값은 메시지에 넣지 않음).
    if not (key.isascii() and key.isprintable()):
        raise AIError(
            "AI_API_KEY 값에 쓸 수 없는 문자(한글, 둥근따옴표 “ ”, 줄바꿈 등)가 있습니다. "
            "키를 다시 복사해 설정해 주세요."
        )
    return key


def build_request_body(system_prompt: str, user_prompt: str, temperature: float, max_tokens: int) -> dict:
    """Gemini 에 보낼 요청 JSON(dict)을 만든다."""
    return {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }


def server_message(body_text: str) -> str:
    """오류 응답 본문에서 서버가 보낸 설명(error.message)을 꺼낸다(최대 200자)."""
    try:
        message = json.loads(body_text)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        message = body_text.strip()
    return str(message)[:200]


def describe_http_error(code: int, body_text: str, model: str) -> str:
    """HTTP 오류 코드를 원인이 담긴 한국어 메시지로 바꾼다."""
    if code == 400 and ("API_KEY_INVALID" in body_text or "API key not valid" in body_text):
        # Gemini 는 잘못된 키에 401 대신 400 을 돌려주기도 한다.
        return "인증 실패: API Key가 올바르지 않습니다. AI_API_KEY 값을 확인해 주세요."
    if code == 400:
        return (
            f"요청 형식 오류(400): {server_message(body_text)}. "
            "--model, --temperature(0~2), --max-tokens 값을 확인해 주세요."
        )
    if code in (401, 403):
        return (
            f"인증/권한 실패({code}): API Key가 잘못되었거나 차단·권한 없음 상태입니다. "
            "Google AI Studio에서 키 상태를 확인해 주세요."
        )
    if code == 404:
        return (
            f"모델 '{model}'을(를) 찾을 수 없습니다(404). "
            f"--model 값을 확인해 주세요. (기본값: {DEFAULT_MODEL})"
        )
    if code == 429:
        return (
            "요청 한도를 초과했습니다(429). "
            "잠시 후 다시 실행하거나 AI Studio에서 사용량 한도를 확인해 주세요."
        )
    if code >= 500:
        return (
            f"AI 서버 오류({code}). 잠시 후 다시 시도해 주세요. "
            "diff가 매우 크면 --safe-mode로 전송량을 줄여 보세요."
        )
    return f"API 호출 실패({code}): {server_message(body_text)}"


def extract_text(data: dict, max_tokens: int) -> tuple[str, str]:
    """응답 JSON 에서 (생성된 글, 끝난 이유 finishReason)를 꺼낸다. 글이 없으면 AIError."""
    candidates = data.get("candidates") or []
    if not candidates:
        block_reason = (data.get("promptFeedback") or {}).get("blockReason")
        if block_reason:
            raise AIError(
                f"AI가 요청을 거부했습니다(사유: {block_reason}). "
                "diff에 민감한 내용이 있다면 --safe-mode를 사용해 보세요."
            )
        raise AIError("AI가 텍스트를 생성하지 않았습니다(finishReason: 없음).")

    first = candidates[0]
    finish_reason = first.get("finishReason", "")
    parts = (first.get("content") or {}).get("parts") or []
    # thought=True 인 조각은 AI의 '생각 요약'이라 결과에서 뺀다.
    text = "".join(part.get("text", "") for part in parts if part.get("thought") is not True)

    if not text.strip():
        if finish_reason == "MAX_TOKENS":
            # 생각(thinking) 토큰도 maxOutputTokens 에 포함되어 글이 비는 경우
            thoughts = (data.get("usageMetadata") or {}).get("thoughtsTokenCount")
            used = f"(생각 토큰 {thoughts}개 사용)" if thoughts else ""
            raise AIError(
                f"응답이 --max-tokens({max_tokens}) 한도에 걸려 비어 있습니다{used}. "
                "--max-tokens 값을 늘려 다시 실행해 주세요. 예) --max-tokens 4096"
            )
        raise AIError(f"AI가 텍스트를 생성하지 않았습니다(finishReason: {finish_reason or '없음'}).")
    return text, finish_reason


def generate_text(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
) -> tuple[str, str]:
    """Gemini 에 POST 요청을 1번 보내고 (생성된 글, finishReason)을 돌려준다."""
    if model.startswith("models/"):
        model = model[len("models/"):]
    url = API_URL.format(model=urllib.parse.quote(model, safe=""))
    body = build_request_body(system_prompt, user_prompt, temperature, max_tokens)
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        # 키는 URL 이 아니라 헤더로 보낸다(주소에 키가 남지 않게).
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )

    # HTTPError 는 URLError 의 하위 클래스라서 먼저 잡아야 한다.
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8", errors="replace")
        raise AIError(describe_http_error(e.code, body_text, model))
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise AIError(timeout_message())
        raise AIError(network_message(e.reason))
    except TimeoutError:
        raise AIError(timeout_message())
    except json.JSONDecodeError:
        raise AIError("AI 응답을 해석할 수 없습니다(JSON 형식 아님).")
    except OSError as e:
        # 연결이 중간에 끊긴 경우 등
        raise AIError(network_message(e))

    try:
        return extract_text(data, max_tokens)
    except (AttributeError, TypeError, IndexError, KeyError):
        # 응답 JSON 구조가 예상(candidates → content → parts)과 다를 때
        raise AIError("AI 응답 형식이 예상과 다릅니다.")


def timeout_message() -> str:
    """응답 시간 초과 메시지를 돌려준다."""
    return (
        f"응답 시간이 초과되었습니다({TIMEOUT_SECONDS}초). "
        "네트워크 상태를 확인하거나 잠시 후 다시 시도해 주세요."
    )


def network_message(reason) -> str:
    """네트워크 오류 메시지를 원인(reason)과 함께 돌려준다."""
    return f"네트워크 오류로 AI API에 연결하지 못했습니다: {reason}. 인터넷 연결을 확인해 주세요."
