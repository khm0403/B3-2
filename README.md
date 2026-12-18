# AI 커밋 메시지 / PR 초안 생성 CLI

## 1. 소개

`git status`와 `git diff` 결과를 읽어 AI(Google Gemini)에게 보내고, 돌아온 글을 규칙에 맞게 다듬어 **커밋 메시지** 또는 **PR 제목/본문 초안**을 터미널에 출력하는 Python 프로그램입니다.

동작 흐름:

```
git status / git diff 수집 → 프롬프트 조립 → Gemini API 1회 호출 → 후처리(길이·형식 보정) → 터미널 출력
```

- 이 도구는 결과를 **출력만** 합니다. `git commit`, `git push`, PR 생성은 하지 않습니다.
- 1회 실행에 AI 호출은 1회입니다(재요청 없음).

## 2. 요구 환경

- Python 3.10 이상
- Git
- 외부 패키지 없음(표준 라이브러리만 사용). `pip install`이 필요 없습니다.

## 3. 설치 및 실행 방법

```bash
git clone https://github.com/khm0403/B3-2.git
cd B3-2

# 커밋 메시지를 만들고 싶은 Git 저장소의 루트(.git이 있는 폴더)로 이동한 뒤 실행
cd /path/to/my-project
python /path/to/B3-2/main.py commit
```

- macOS에서 `python` 명령이 없으면 `python3`을 쓰세요.
- 반드시 **Git 저장소의 루트 폴더**에서 실행해야 합니다. 저장소가 아니거나 하위 폴더이면 오류 메시지를 출력하고 끝납니다.

## 4. 환경변수(API Key) 설정

1. [Google AI Studio](https://aistudio.google.com/)에서 API Key를 발급받습니다.
2. 환경변수 `AI_API_KEY`에 키를 넣습니다. (Google 문서의 기본 이름은 `GEMINI_API_KEY`이지만, 이 프로그램은 `AI_API_KEY`만 읽습니다.)

```bash
# macOS / Linux (현재 터미널에서만 유지)
export AI_API_KEY="YOUR_KEY"

# 매번 입력하기 싫다면 ~/.zshrc 에 위 export 줄을 추가한 뒤
source ~/.zshrc
```

```powershell
# Windows PowerShell
$env:AI_API_KEY="YOUR_KEY"
```

```bat
:: Windows cmd
set AI_API_KEY=YOUR_KEY
```

- **키를 코드나 커밋에 넣지 마세요.** 이 프로그램은 키를 환경변수에서만 읽고, 화면이나 로그에 출력하지 않습니다.
- 키는 요청 주소(URL)가 아니라 요청 헤더(`x-goog-api-key`)로 보냅니다.

## 5. 명령과 옵션

| 명령 | 하는 일 | 비교 대상 |
|---|---|---|
| `commit` | 커밋 메시지 생성 | 아직 커밋하지 않은 변경(스테이징 여부 무관, 새 파일 포함) |
| `pr` | PR 제목/본문 생성 | `git diff main...HEAD` (main 브랜치 대비 현재 브랜치의 커밋된 변경) |

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--model` | `gemini-3.5-flash-lite` | 사용할 Gemini 모델 |
| `--temperature` | `1.0` | 0.0~2.0. 결과의 다양성 |
| `--max-tokens` | `2048` | AI 응답의 최대 토큰 수 |
| `--safe-mode` | 꺼짐 | 민감정보 마스킹 + 최대 10개 파일/200줄만 전송 |

옵션은 명령 뒤에 씁니다. 예) `python main.py commit --temperature 0.2`

**temperature**
- 낮을수록(예: 0.2) 같은 변경에 비슷한 문장이 나오고, 높을수록(예: 1.5) 표현이 다양해집니다.
- 기본값을 1.0으로 둔 이유: Google 공식 문서가 Gemini 3 계열(3.6 미만)에서는 temperature를 기본값(1.0)으로 두라고 권합니다(낮추면 성능이 떨어질 수 있음).
- Gemini 3.6 이상 / Gemini 4 계열 모델은 temperature를 무시합니다. 이런 모델을 `--model`로 고르면 `--temperature`는 효과가 없습니다.

**max_tokens와 '생각(thinking) 토큰' 주의**
- 최근 Gemini 모델은 답을 쓰기 전에 내부적으로 '생각'을 하는데, 이 생각에 쓰인 토큰도 `--max-tokens` 한도와 요금에 포함됩니다.
- 한도를 너무 작게 잡으면 생각만 하다가 한도에 걸려 **답이 비거나 잘릴 수 있습니다.** 이때 프로그램이 원인과 함께 `--max-tokens`를 늘리라고 안내합니다.
- 그래서 기본값을 넉넉한 2048로 두었습니다. 한도는 상한일 뿐이고 실제 사용한 만큼만 요금이 나옵니다.
- 기본 모델 `gemini-3.5-flash-lite`는 생각 수준 기본값이 가장 낮은 `minimal`입니다.

> 모델 이름과 위 내용은 **2026-12-04**에 Google 공식 문서로 확인했습니다. 모델 이름은 바뀔 수 있으니 오류(404)가 나면 AI Studio에서 현재 모델 이름을 확인하세요. 모델별 토큰 한도와 무료 등급 요청 한도는 확인하지 못했으니 AI Studio에서 확인하세요.

## 6. 커밋/PR 생성 명령 사용 예시

아래 예시의 `main.py`는 이 도구가 있는 경로(예: `/path/to/B3-2/main.py`)로 바꿔 쓰세요. 실행 위치는 3절처럼 대상 저장소의 루트입니다.

```bash
# 커밋 메시지 생성
python main.py commit

# PR 초안 생성 (main이 아닌 작업 브랜치에서, 커밋한 뒤 실행)
python main.py pr

# 민감정보를 가리고 전송량을 줄여서 실행
python main.py commit --safe-mode

# 더 일관된 문장을 원할 때
python main.py commit --temperature 0.2

# 다른 모델 사용
python main.py pr --model gemini-3.5-flash-lite --max-tokens 4096
```

## 7. 출력 예시

### 커밋 메시지 (실제 실행 결과)

```
$ python3 main.py commit
[INFO] Git status 수집 완료: 6개 파일 변경 감지
[INFO] 변경 파일: README.md, ai_client.py, git_collector.py 외 3개
[INFO] Git diff 수집 완료: 1136줄
[INFO] AI API 요청 중... (모델: gemini-3.5-flash-lite, temperature: 1.0, max_tokens: 2048)
[INFO] AI API 호출 횟수: 1회
[DONE] 커밋 메시지 생성 완료

--- Commit Message ---
feat: CLI 도구 핵심 모듈 및 문서 추가

- README.md, main.py, ai_client.py 등에 AI 기반 커밋/PR 생성 기능 구현
- git_collector.py, message_rules.py, safe_mode.py 등 수집·규칙·보안 모듈 추가
----------------------
```

### PR 초안 (실제 실행 결과)

```
$ python3 main.py pr
[INFO] 현재 브랜치: feature/commit-pr-generator
[INFO] Git diff 수집 완료 (main...HEAD): 6개 파일, 1136줄
[INFO] 변경 파일: README.md, ai_client.py, git_collector.py 외 3개
[INFO] AI API 요청 중... (모델: gemini-3.5-flash-lite, temperature: 1.0, max_tokens: 2048)
[INFO] AI API 호출 횟수: 1회
[DONE] PR 초안 생성 완료

--- PR Title ---
feat: AI 기반 커밋 메시지 및 PR 초안 생성 CLI 도구 추가

--- PR Body ---
## Why
- `git status`와 `git diff` 결과를 바탕으로 AI(Google Gemini)를 활용해 커밋 메시지와 Pull Request 초안을 자동으로 생성하기 위함입니다.
- 개발자가 커밋과 PR 작성에 소요되는 시간을 줄이고 일관된 형식을 유지하도록 돕기 위해 구현되었습니다.

## What
- README.md 파일에 프로그램 소개, 요구 환경, 설치 및 실행 방법, 환경변수 설정, 명령 및 옵션 등을 작성했습니다.
- ai_client.py 파일에 Google Gemini API를 외부 패키지 없이(urllib 사용) 호출하는 기능과 오류 처리 로직을 구현했습니다.
- git_collector.py 파일에 `git status`와 `git diff`를 실행하고 결과를 수집 및 파싱하는 로직을 추가했습니다.
- main.py 파일에 commit과 pr 명령을 처리하는 CLI 진입점과 옵션 파서 기능을 구현했습니다.
- message_rules.py 파일에 커밋/PR 생성을 위한 프롬프트와 결과 형식을 검사 및 보정하는 후처리 로직을 추가했습니다.
- safe_mode.py 파일에 민감정보 마스킹 및 전송량 제한(최대 10개 파일, 200줄)을 수행하는 안전 모드 기능을 구현했습니다.

## How to Test
- 환경변수 `AI_API_KEY`에 유효한 Google AI Studio API Key를 설정합니다.
- Git 저장소 루트 폴더에서 `python main.py commit` 명령을 실행해 커밋 메시지 생성을 확인합니다.
- 작업 브랜치에서 커밋을 완료한 후 `python main.py pr` 명령을 실행해 PR 제목과 본문 초안 생성을 확인합니다.
- `--safe-mode` 옵션을 추가하여 민감정보 마스킹 및 전송량 제한 기능이 정상 작동하는지 확인합니다.
----------------------
```

### 변경 사항이 없을 때 (실제 실행 결과)

```
$ python3 main.py commit
[INFO] Git status 수집 완료: 0개 파일 변경 감지
[INFO] 변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.
```

### API Key가 없을 때 (실제 실행 결과)

```
$ python3 main.py commit
[INFO] Git status 수집 완료: 1개 파일 변경 감지
[INFO] 변경 파일: hello.py
[INFO] Git diff 수집 완료: 0줄
[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다.
  예) export AI_API_KEY="YOUR_KEY"   (Windows PowerShell: $env:AI_API_KEY="YOUR_KEY")
```

## 8. 형식 규칙과 오류 메시지

AI 결과가 규칙을 어기면 **다시 요청하지 않고** 프로그램이 직접 다듬은 뒤 `[WARN]`으로 알려 줍니다.

| 대상 | 규칙 | 어겼을 때 |
|---|---|---|
| 커밋 제목 | 1줄, 50자 권장 · 최대 72자 | 72자 초과는 잘라냄, 50자 초과는 경고만 |
| 커밋 본문 | 핵심 변경 불릿 1~2개 | 3개 이상이면 앞의 2개만 남김, 없으면 `- 변경 파일: ...` 추가 |
| PR 제목 | 1줄, 최대 80자 | 80자 초과는 잘라냄 |
| PR 본문 | `## Why` / `## What` / `## How to Test`, 각 불릿 1개 이상 | 헤더 철자·순서를 맞춰 다시 조립, 빈 섹션은 기본 문구로 채움, 다른 섹션은 제외 |

오류가 나면 `[ERROR]`와 원인을 출력하고 종료합니다(종료코드 1). 자주 보는 경우:

| 메시지 | 해결 |
|---|---|
| Git 저장소가 아닙니다 / 프로젝트 루트에서 실행 | `.git`이 있는 폴더에서 실행 |
| `'main' 브랜치와 비교할 수 없습니다` | 로컬에 `main` 브랜치가 있는지, 현재 브랜치에 커밋이 있는지 확인 |
| `AI_API_KEY 환경변수가 설정되지 않았습니다` | 4절대로 키 설정 |
| 인증 실패 / 인증·권한 실패 | 키 값과 AI Studio의 키 상태 확인 |
| 모델을 찾을 수 없습니다(404) | `--model` 이름 확인 |
| 요청 한도를 초과했습니다(429) | 잠시 후 다시 실행 |
| 네트워크 오류 / 응답 시간 초과 | 인터넷 연결 확인 |
| `--max-tokens` 한도에 걸려 비어 있습니다 | `--max-tokens` 값을 늘림 |

## 9. 주의사항

**생성 결과는 초안입니다.** 반드시 직접 읽고 고친 뒤 커밋하거나 PR에 붙여 넣으세요. 이 도구는 commit/push를 하지 않습니다.

**민감정보**
- 실행하면 `git status`의 파일 목록과 `git diff` 내용이 **외부(Google Gemini API)로 전송됩니다.** 비밀번호, API Key, 개인정보가 diff에 들어 있지 않은지 먼저 확인하세요.
- 추적 안 된 새 파일(`??`)은 **이름만** 전송됩니다. 내용은 `git add`한 뒤 실행해야 diff에 포함되어 전달됩니다.
- 무료 등급에서 보낸 데이터의 사용 범위는 Google 약관을 확인하는 것을 권장합니다.
- `--safe-mode`를 켜면 다음을 적용합니다. (마스킹을 먼저, 자르기를 나중에 합니다.)
  - (A) 마스킹: 아래 패턴을 가린 뒤 전송합니다.

    | 대상 | 예 | 바뀌는 값 |
    |---|---|---|
    | Google API Key | `AIza...`(39자), `AQ....` | `[MASKED_API_KEY]` |
    | `sk-` 형 API Key | `sk-abc...` | `[MASKED_API_KEY]` |
    | 이름에 api_key/secret/token/password가 들어간 `키=값`, `키: 값` | `AI_API_KEY="abcd1234"`, `"apiKey": "..."`, `DB_PASSWORD=...`, `access_token = '...'` | `AI_API_KEY=[MASKED]` (따옴표까지 값 전체를 바꿈) |
    | 이메일 | `user@example.com` | `[MASKED_EMAIL]` |

  - (B) 전송량 제한: diff를 앞에서부터 최대 **10개 파일, 200줄**까지만 보냅니다. 수치는 고정입니다.
    줄이는 것은 diff뿐이며, 파일 이름 목록(commit의 git status 목록, pr의 변경 파일 목록)은 마스킹만 하고 전부 전송합니다.
  - 마스킹은 완벽하지 않습니다. `token = get_token()` 같은 일반 코드도 가려질 수 있고(오탐), 위 패턴에 없는 형태의 비밀은 가려지지 않습니다(미탐).

**비용과 요청 횟수**
- 1회 실행에 API 호출은 1회입니다. 로그의 `[INFO] AI API 호출 횟수: 1회`로 확인할 수 있습니다.
- 무료 등급에는 요청 횟수 한도가 있고, 유료 등급은 보낸 토큰(diff 크기)과 받은 토큰(생각 토큰 포함)만큼 요금이 나옵니다.
- lock 파일처럼 큰 diff는 토큰과 비용을 크게 늘립니다. 이럴 때는 `--safe-mode`로 전송량을 줄이세요.

**기타**
- macOS에서 python.org 설치판을 쓰는데 네트워크 오류에 `CERTIFICATE_VERIFY_FAILED`가 보이면, Python 폴더의 `Install Certificates.command`를 실행하세요.

## 10. 파일 구조

| 파일 | 역할 |
|---|---|
| `main.py` | 시작 파일. 옵션 해석, commit/pr 흐름 진행, 로그와 결과 출력 |
| `git_collector.py` | `git status` / `git diff` 실행과 결과 정리, 저장소 루트 확인 |
| `safe_mode.py` | `--safe-mode`: 민감정보 마스킹, 10개 파일/200줄 제한 |
| `ai_client.py` | API Key 읽기, Gemini API 호출, 오류를 한국어 메시지로 변환 |
| `message_rules.py` | AI에 주는 규칙(프롬프트)과, 결과를 규칙에 맞게 다듬는 후처리 |
