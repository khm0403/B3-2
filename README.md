# AI 커밋 메시지 / PR 초안 생성 CLI

`git status`와 `git diff` 결과를 Google Gemini API로 보내 **커밋 메시지**와 **Pull Request 초안**을 생성하는 Python CLI 도구입니다.

## 목차

- [주요 기능](#주요-기능)
- [동작 흐름](#동작-흐름)
- [요구 환경](#요구-환경)
- [설치 및 실행](#설치-및-실행)
- [환경변수 설정](#환경변수-설정)
- [사용법](#사용법)
- [출력 예시](#출력-예시)
- [프로젝트 구조](#프로젝트-구조)
- [구현 상세](#구현-상세)
- [오류 메시지](#오류-메시지)
- [주의사항](#주의사항)
- [향후 개선 방향](#향후-개선-방향)

## 주요 기능

- **커밋 메시지 생성**: 커밋하지 않은 변경을 바탕으로 제목 1줄과 본문 불릿 1~2개를 작성
- **PR 초안 생성**: `main` 브랜치 대비 변경을 바탕으로 제목과 Why / What / How to Test 본문을 작성
- **형식 검증**: 제목 길이, 필수 섹션, 불릿 수를 검사하고 규칙에 맞게 보정
- **안전 모드**: API Key, 비밀번호, 이메일을 가리고 전송량을 제한 (`--safe-mode`)

결과는 터미널에 출력만 합니다. `git commit`, `git push`, PR 생성은 실행하지 않습니다.

## 동작 흐름

```mermaid
flowchart TD
    A["명령 실행<br/>commit 또는 pr"] --> B["① Git 변경 사항 수집"]
    B --> C{"변경 사항 있음?"}
    C -- "아니요" --> X["안내 메시지 출력 후 종료"]
    C -- "예" --> D["② 마스킹, 전송량 제한<br/>(--safe-mode일 때만)"]
    D --> E["③ 프롬프트 생성"]
    E --> F["④ Gemini API 호출 (1회)"]
    F -- "실패" --> Y["오류 원인 출력 후 종료"]
    F -- "성공" --> G["⑤ 길이와 형식 검증, 보정"]
    G --> H["⑥ 결과 출력"]
```

## 요구 환경

- Python 3.10 이상
- Git
- Google Gemini API Key
- 외부 패키지 없음 (Python 표준 라이브러리만 사용)

## 설치 및 실행

```bash
git clone https://github.com/khm0403/B3-2.git

# 대상 프로젝트의 루트 폴더(.git이 있는 폴더)에서 실행
cd /path/to/my-project
python /path/to/B3-2/main.py commit
```

- macOS에서 `python` 명령이 없으면 `python3`을 사용합니다.
- Git 저장소의 루트 폴더가 아니면 오류 메시지를 출력하고 종료합니다.

## 환경변수 설정

[Google AI Studio](https://aistudio.google.com/)에서 API Key를 발급받아 환경변수 `AI_API_KEY`에 설정합니다.

```bash
# macOS / Linux
export AI_API_KEY="YOUR_KEY"
```

```powershell
# Windows PowerShell
$env:AI_API_KEY="YOUR_KEY"
```

```bat
:: Windows cmd
set AI_API_KEY=YOUR_KEY
```

설정은 현재 터미널 창에서만 유지됩니다. API Key를 코드나 커밋에 포함하지 마세요.

## 사용법

```bash
# 커밋 메시지 생성
python main.py commit

# PR 초안 생성 (작업 브랜치에서 커밋한 뒤 실행)
python main.py pr

# 안전 모드
python main.py commit --safe-mode

# 모델과 파라미터 지정
python main.py pr --model gemini-3.1-flash-lite --temperature 0.2 --max-tokens 4096
```

`main.py`는 이 도구가 있는 경로(예: `/path/to/B3-2/main.py`)로 바꿔 입력합니다.

### 명령

| 명령 | 생성 결과 | 비교 대상 |
|---|---|---|
| `commit` | 커밋 제목, 본문 | 커밋하지 않은 변경 (`git diff --cached` + `git diff`) |
| `pr` | PR 제목, 본문 | `main`에서 갈라진 뒤 커밋한 변경 (`git diff main...HEAD`) |

```mermaid
flowchart LR
    M["main에서<br/>갈라진 지점"] --> C1
    subgraph PR["pr의 비교 범위"]
        C1["작업 브랜치<br/>커밋 1"] --> C2["작업 브랜치<br/>커밋 2 (최신)"]
    end
    C2 -.-> W1
    subgraph CM["commit의 비교 범위"]
        W1["커밋하지<br/>않은 변경"]
    end
```

### 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--model` | `gemini-3.5-flash-lite` | 사용할 Gemini 모델 |
| `--temperature` | `1.0` | 표현의 다양성 (0.0~2.0). 낮을수록 일관된 문장, 높을수록 다양한 문장. 기본 모델은 이 값을 무시함 ([설명](#temperature의-영향)) |
| `--max-tokens` | `2048` | 응답의 최대 토큰 수. 작으면 응답이 잘리거나 비어 있을 수 있음 |
| `--safe-mode` | 꺼짐 | 민감정보 마스킹, 최대 10개 파일/200줄만 전송 |

옵션은 명령 뒤에 입력합니다.

## 출력 예시

아래는 실제 실행 결과입니다.

### 커밋 메시지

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

### PR 초안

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

### `--temperature` 값에 따른 차이

할 일 목록 예제 프로젝트의 같은 변경(3개 파일, diff 69줄)으로 `--temperature`만 바꿔 세 번씩 실행한 결과입니다. 기본 모델은 이 값을 무시하므로([설명](#temperature의-영향)) `gemini-3.1-flash-lite`로 비교했습니다.

```bash
python main.py pr --model gemini-3.1-flash-lite --temperature 0.0
python main.py pr --model gemini-3.1-flash-lite --temperature 2.0
```

PR 제목:

| 실행 | temperature 0.0 | temperature 2.0 |
|---|---|---|
| 1번째 | feat: 할 일 완료 기능 추가 및 데이터 저장 기능 구현 | feat: 할 일 완료 및 저장 기능 추가 |
| 2번째 | feat: 할 일 완료 기능 추가 및 데이터 저장 기능 구현 | feat: 할 일 완료 기능 추가 및 저장 로직 구현 |
| 3번째 | feat: 할 일 완료 기능 추가 및 데이터 저장 기능 구현 | feat: 할 일 완료 및 저장 기능 구현 |

Why 섹션의 첫 불릿:

| 실행 | temperature 0.0 | temperature 2.0 |
|---|---|---|
| 1번째 | 할 일 목록의 상태 관리와 데이터 영속성 확보가 필요함 | 할 일 목록을 단순히 보여주는 것을 넘어, 완료 상태 표시와 데이터 저장을 지원할 필요가 있음 |
| 2번째 | 할 일 목록의 상태 관리와 데이터 영속성 확보가 필요함 | 기존 단순 리스트 형태의 할 일 목록에서 완료 상태 표시 및 파일 저장 기능이 필요함 |
| 3번째 | 할 일 목록의 상태 관리와 데이터 영속성 확보가 필요함 | 기존 할 일 추가 기능에서 완료 처리와 파일 저장 기능을 추가하여 기능을 확장함 |

- **0.0**: 세 번 모두 제목과 본문 전체가 글자까지 같았습니다.
- **2.0**: 실행할 때마다 제목, 이유, 불릿 구성이 달라졌습니다. 세 결과의 글자 유사도는 0.54~0.57이었습니다(완전히 같으면 1, Python `difflib`로 계산).
- 두 값 모두 Why/What/How to Test 형식과 제목 길이 규칙을 지켰습니다.

### `--max-tokens` 값에 따른 차이

할 일 목록 예제 프로젝트의 같은 변경(3개 파일, diff 69줄)으로 `--max-tokens`만 바꿔 한 번씩 실행한 결과입니다.

| `--max-tokens` | 결과 | How to Test 섹션 |
|---|---|---|
| 100 | 한도에서 잘림 | AI가 쓰지 못해 기본 문구로 채움 |
| 300 | 끝까지 작성됨 | 작성됨 |
| 2048 (기본값) | 끝까지 작성됨 | 작성됨 |

100일 때(일부):

```
$ python3 main.py pr --max-tokens 100
[WARN] 응답이 --max-tokens 한도에서 잘렸을 수 있습니다.
[WARN] '## How to Test' 섹션이 비어 있어 기본 문구를 넣었습니다.

## How to Test
- (AI가 작성하지 못함) 테스트 방법을 직접 작성해 주세요.
```

2048일 때(일부):

```
$ python3 main.py pr --max-tokens 2048

## How to Test
- `python3 -m unittest` 명령을 실행하여 테스트를 수행합니다.
```

`--max-tokens`는 목표 길이가 아니라 상한입니다. 300과 2048은 둘 다 잘리지 않았고, 값을 늘려도 글이 그만큼 길어지지는 않았습니다.

### 변경 사항이 없을 때

```
$ python3 main.py commit
[INFO] Git status 수집 완료: 0개 파일 변경 감지
[INFO] 변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.
```

### API Key가 없을 때

```
$ python3 main.py commit
[INFO] Git status 수집 완료: 1개 파일 변경 감지
[INFO] 변경 파일: hello.py
[INFO] Git diff 수집 완료: 0줄
[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다.
  예) export AI_API_KEY="YOUR_KEY"   (Windows PowerShell: $env:AI_API_KEY="YOUR_KEY")
```

## 프로젝트 구조

```mermaid
flowchart TD
    M["main.py<br/>옵션 해석, 순서 진행, 출력"]
    M --> G["git_collector.py<br/>Git 변경 사항 수집"]
    M --> S["safe_mode.py<br/>마스킹, 전송량 제한"]
    M --> R["message_rules.py<br/>프롬프트, 후처리"]
    M --> A["ai_client.py<br/>Gemini API 호출"]
    G <--> GIT[("로컬<br/>Git 저장소")]
    A <--> AI(["Gemini 서버"])
```

| 파일 | 주요 함수 | 역할 |
|---|---|---|
| `main.py` | `run_commit`, `run_pr`, `call_ai` | 명령과 옵션 해석, 전체 흐름 진행, 결과 출력 |
| `git_collector.py` | `get_status`, `get_commit_diff`, `get_pr_diff` | `git status`, `git diff` 실행과 결과 정리 |
| `safe_mode.py` | `mask_sensitive`, `limit_diff` | 민감정보 마스킹, 전송량 제한 |
| `message_rules.py` | `build_commit_prompt`, `build_pr_prompt`, `format_commit`, `format_pr` | 프롬프트 생성, 결과 검증과 보정 |
| `ai_client.py` | `get_api_key`, `generate_text`, `describe_http_error` | API Key 확인, REST API 호출, 오류 변환 |

## 구현 상세

### Git 변경 사항 수집

`subprocess`로 Git 명령을 실행하고 출력을 문자열로 받습니다. 사용하는 명령은 `git status`와 `git diff`뿐입니다.

- 추적되지 않은 새 파일은 `git diff`에 나오지 않으므로, `commit`은 `git status`의 파일 목록도 함께 전송합니다. 이 경우 파일 내용은 전송되지 않으며, 내용까지 반영하려면 먼저 `git add`를 실행합니다.
- 변경 사항이 없으면 API를 호출하지 않고 종료합니다.

### 프롬프트

| 구분 | 내용 |
|---|---|
| 시스템 지시문 (고정) | 역할, 출력 형식, 길이 제한, diff에 없는 내용 작성 금지 |
| 사용자 프롬프트 (매번 생성) | 현재 브랜치, 변경 파일 목록, diff |

### Gemini API 호출

`urllib`으로 REST API를 직접 호출합니다.

```mermaid
sequenceDiagram
    participant P as main.py
    participant C as ai_client.py
    participant G as Gemini 서버
    P->>C: 프롬프트와 옵션 전달
    C->>G: POST generateContent (키는 헤더, 프롬프트는 JSON 본문)
    alt 성공
        G-->>C: 200 응답 JSON
        C-->>P: 생성된 텍스트
    else 실패
        G-->>C: 오류 코드 (400, 401, 429 등)
        C-->>P: 원인을 담은 한국어 메시지
    end
```

- 엔드포인트: `https://generativelanguage.googleapis.com/v1beta/models/{모델 이름}:generateContent`
- 인증: API Key를 URL이 아닌 `x-goog-api-key` 헤더로 전송
- 응답 위치: `candidates[0].content.parts[].text`
- 제한 시간: 60초, 재시도 없음

요청 본문:

```json
{
  "systemInstruction": { "parts": [{ "text": "시스템 지시문" }] },
  "contents": [{ "role": "user", "parts": [{ "text": "사용자 프롬프트" }] }],
  "generationConfig": { "temperature": 1.0, "maxOutputTokens": 2048 }
}
```

기본값 선택 근거 (2026-12-18 Google 공식 문서 기준):

- `temperature` 1.0: API 기본값을 그대로 사용합니다. 기본 모델은 이 값을 무시합니다([temperature의 영향](#temperature의-영향)).
- `max_tokens` 2048: 모델이 내부 추론에 쓰는 토큰도 한도에 포함되므로 여유 있게 설정했습니다.

### temperature의 영향

AI는 다음에 올 토큰의 후보마다 확률을 매기고 그중 하나를 뽑아 글을 이어 씁니다. `temperature`는 이 확률의 차이를 얼마나 뚜렷하게 볼지 정합니다.

| 관점 | 낮은 값 (0에 가까움) | 높은 값 (2에 가까움) |
|---|---|---|
| 무작위성 | 확률이 가장 높은 토큰을 주로 골라 실행할 때마다 결과가 비슷함 | 확률이 낮은 토큰도 뽑혀 실행할 때마다 결과가 달라짐 |
| 창의성 | 흔하고 무난한 표현 | 새롭고 다양한 표현 |
| 결합도 (문장과 내용의 일관성) | 앞뒤 흐름과 diff의 내용에서 벗어날 가능성이 낮음 | 흐름이 어색해지거나 diff에 없는 내용이 섞일 가능성이 커짐 |

- 영향을 주는 것은 단어 선택입니다. 답변의 최대 길이는 `max_tokens`가, 제목 길이와 섹션 구조는 후처리가 정합니다.
- 커밋 메시지와 PR은 사실을 정확히 전달하는 글이라 높은 값이 유리하지 않습니다. 결과를 비슷하게 유지하려면 값을 낮추고, 다른 표현의 초안을 보고 싶으면 높입니다.
- 값을 0으로 해도 매번 완전히 같은 결과가 나온다고 보장되지는 않습니다.
- **모델에 따라 효과가 없습니다.** Google 공식 문서(2026-12-18 확인)에 따르면 Gemini 3.5 Flash-Lite(이 도구의 기본 모델), 3.5 Flash, 3.6 Flash 이후 모델과 Gemini 4 계열은 `temperature`를 오류 없이 무시합니다. 효과를 비교하려면 `--model`로 이 목록에 없는 모델을 지정해야 합니다. 실제 비교 결과는 [출력 예시](#--temperature-값에-따른-차이)에 있습니다.

### 형식 검증과 보정

규칙을 어긴 결과는 API를 다시 호출하지 않고 후처리로 보정하며, 보정한 내용은 `[WARN]`으로 출력합니다.

| 대상 | 규칙 | 보정 방법 |
|---|---|---|
| 커밋 제목 | 1줄, 50자 권장, 최대 72자 | 72자 초과 시 자름, 50자 초과 시 경고 |
| 커밋 본문 | 불릿 1~2개 | 3개 이상이면 앞의 2개만 사용, 없으면 변경 파일 목록으로 대체 |
| PR 제목 | 1줄, 최대 80자 | 80자 초과 시 자름 |
| PR 본문 | `## Why`, `## What`, `## How to Test`에 각각 불릿 1개 이상 | 정해진 순서로 재조립, 빈 섹션은 기본 문구로 대체 |

규칙을 어겼을 때 AI에 다시 요청하는 재생성 대신 후처리를 선택한 이유:

| 관점 | 재생성 | 후처리 (선택) |
|---|---|---|
| 정확도 | 다시 생성해도 규칙을 또 어길 수 있고, 이미 맞게 쓴 내용까지 바뀔 수 있음 | 길이와 섹션 규칙을 코드로 검사하므로 항상 지켜지고, 문제없는 부분은 그대로 유지됨 |
| 제어성 | 무엇이 어떻게 바뀔지 예측하기 어려움 | 같은 입력에는 항상 같은 보정이 적용되고, 보정한 내용을 `[WARN]`으로 확인할 수 있음 |
| 효율성 | 호출할 때마다 시간과 토큰 비용이 늘어남 | 추가 호출이 없어 1회 실행에 API 호출 1회로 끝남 |

후처리는 형식만 고칩니다. 제목을 자르면 뜻이 어색해질 수 있고 빈 섹션의 실제 내용은 채우지 못하므로, `[WARN]`이 나온 부분은 직접 확인해야 합니다.

### 안전 모드

마스킹을 먼저 적용한 뒤 diff를 최대 10개 파일, 200줄로 줄입니다. 파일 이름 목록은 마스킹만 적용하고 모두 전송합니다.

| 마스킹 대상 | 예 | 결과 |
|---|---|---|
| Google API Key | `AIza...`(39자), `AQ....` | `[MASKED_API_KEY]` |
| `sk-` 형 API Key | `sk-abc...` | `[MASKED_API_KEY]` |
| 이름에 api_key, secret, token, password가 포함된 값 | `DB_PASSWORD=supersecret1` | `DB_PASSWORD=[MASKED]` |
| 이메일 | `user@example.com` | `[MASKED_EMAIL]` |

`token = get_token()` 같은 일반 코드도 가려질 수 있으며, 위 패턴에 없는 민감정보는 가려지지 않습니다.

## 오류 메시지

| 상황 | 메시지 | 해결 방법 |
|---|---|---|
| Git 저장소가 아님 | 현재 폴더는 Git 저장소가 아닙니다 | `.git`이 있는 폴더에서 실행 |
| `main` 브랜치 없음 | 'main' 브랜치와 비교할 수 없습니다 | 로컬 `main` 브랜치 확인 |
| API Key 없음 | AI_API_KEY 환경변수가 설정되지 않았습니다 | [환경변수 설정](#환경변수-설정) 참고 |
| API Key 오류 (400, 401, 403) | 인증 실패, 인증/권한 실패 | 키 값과 AI Studio의 키 상태 확인 |
| 모델 없음 (404) | 모델을 찾을 수 없습니다 | `--model` 값 확인 |
| 요청 한도 초과 (429) | 요청 한도를 초과했습니다 | 잠시 후 다시 실행 |
| 서버 오류 (500 이상) | AI 서버 오류 | 잠시 후 다시 실행 |
| 네트워크 오류 | 네트워크 오류, 응답 시간이 초과되었습니다 | 인터넷 연결 확인 |
| 빈 응답 | --max-tokens 한도에 걸려 비어 있습니다 | `--max-tokens` 값 증가 |

macOS에서 `CERTIFICATE_VERIFY_FAILED` 오류가 나면 Python 설치 폴더의 `Install Certificates.command`를 실행합니다.

종료 코드: 성공 또는 변경 없음 `0`, 실행 오류 `1`, 옵션 오류 `2`

## 주의사항

- **생성 결과는 초안입니다.** 이 도구는 길이와 형식만 검사하고 내용이 사실인지는 확인하지 못합니다. 아래 이유로 사람이 검토하고 수정한 뒤 적용해야 합니다.

  | 검토가 필요한 이유 | 나타날 수 있는 문제 | 확인할 것 |
  |---|---|---|
  | 오류 | AI는 그럴듯한 문장을 만들 뿐 사실을 검증하지 않아, 하지 않은 변경이나 틀린 함수 이름을 쓸 수 있음 | What의 파일과 함수가 실제 diff와 맞는지 |
  | 편향 | 학습한 글에 흔한 표현으로 치우쳐 "가독성 개선" 같은 상투적인 이유를 붙이거나, 양이 많은 변경만 강조하고 작지만 중요한 변경을 빠뜨릴 수 있음 | 중요한 변경이 빠지지 않았는지 |
  | 맥락 부족 | diff만 보므로 변경한 실제 이유나 팀의 결정을 알지 못함 | Why가 실제 이유와 맞는지 |

  커밋과 PR은 팀이 계속 참고하는 기록이므로, 잘못된 내용이 남으면 리뷰와 이후 작업에 혼란을 줍니다.
- **변경 내용이 외부로 전송됩니다.** 파일 목록과 diff가 Google Gemini API로 전송되므로 민감정보가 포함되지 않았는지 확인하고, 필요하면 `--safe-mode`를 사용하세요.
- **비용과 요청 한도를 확인하세요.** 1회 실행당 API를 최대 1회 호출합니다. 무료 등급에는 요청 한도가 있고, 유료 등급은 입력과 출력 토큰만큼 요금이 부과됩니다. 변경을 작은 단위로 나누면 비용을 줄일 수 있습니다.

## 향후 개선 방향

실제 팀 프로젝트에 적용한다면 아래 순서로 개선하려고 합니다. 아직 구현하지 않은 계획입니다.

| 순위 | 개선할 점 | 현재의 문제 | 우선순위 근거 |
|---|---|---|---|
| 1 | 안전 모드를 기본으로 켜기 | `--safe-mode`를 직접 붙여야 해서, 한 명이 한 번만 잊어도 민감정보가 외부로 전송될 수 있음 | 전송된 정보는 되돌릴 수 없고, 사용하는 사람이 많을수록 실수할 가능성이 커짐 |
| 2 | 변경 이유를 직접 입력받기 | AI는 diff만 보므로 Why를 짐작해서 씀 | 잘못된 이유가 기록에 남으면 팀이 오해하지만, 검토 단계에서 고칠 수 있음 |
| 3 | 팀의 커밋 규칙 반영하기 | 팀마다 형식이 다르면 결과를 손으로 고쳐야 함 | 불편하지만 피해가 생기지는 않음 |

우선순위는 **되돌릴 수 없는 피해를 막는 것, 내용의 정확성, 편의** 순으로 정했습니다.

1순위를 적용할 때는 마스킹만 기본으로 켜고 전송량 제한(10개 파일, 200줄)은 선택으로 남기는 방식을 고려합니다. 전송량까지 항상 제한하면 큰 변경에서 일부 내용이 빠져 결과가 부정확해질 수 있기 때문입니다. 마스킹 규칙에 없는 민감정보는 여전히 가려지지 않으므로, 기본으로 켜더라도 전송 전 확인은 필요합니다.
