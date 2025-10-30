# Azure SignalR Service 인증 가이드

## 개요

이 프로젝트는 Azure SignalR Service의 표준 JWT (JSON Web Token) 인증 방식을 사용합니다.

## JWT 토큰 생성 과정

### 1. 연결 문자열 파싱

Azure SignalR Service 연결 문자열에서 필요한 정보를 추출합니다:

```
Endpoint=https://your-service.service.signalr.net;AccessKey=your-access-key;Version=1.0;
```

- **Endpoint**: Azure SignalR Service의 엔드포인트 URL
- **AccessKey**: JWT 토큰 서명에 사용되는 비밀 키
- **Version**: SignalR Service 버전 (일반적으로 1.0)

### 2. JWT 토큰 구조

생성되는 JWT 토큰은 다음 구조를 가집니다:

```json
{
  "aud": "https://your-service.service.signalr.net/api/v1/hubs/hub",
  "iat": 1234567890,
  "exp": 1234571490
}
```

- **aud** (audience): 토큰의 대상 URL (**중요: API URL 전체를 사용**)
  - 브로드캐스트: `{endpoint}/api/v1/hubs/{hub_name}`
  - 사용자 타겟: `{endpoint}/api/v1/hubs/{hub_name}/users/{userId}`
  - 그룹 타겟: `{endpoint}/api/v1/hubs/{hub_name}/groups/{group}`
- **iat** (issued at): 토큰 발급 시간 (Unix timestamp)
- **exp** (expiration): 토큰 만료 시간 (Unix timestamp)

### 3. 토큰 서명

JWT 토큰은 HS256 (HMAC-SHA256) 알고리즘으로 서명됩니다:

```python
import jwt
from datetime import datetime, timezone, timedelta

# API URL 구성
api_url = f"{endpoint}/api/v1/hubs/{hub_name}"

# 페이로드 생성
now = datetime.now(timezone.utc)
exp = now + timedelta(minutes=60)

payload = {
    "aud": api_url,  # 중요: API URL 전체를 audience로 사용
    "iat": int(now.timestamp()),
    "exp": int(exp.timestamp())
}

# JWT 토큰 생성
token = jwt.encode(payload, access_key, algorithm="HS256")
```

## Azure SignalR Service REST API

### 인증 헤더

모든 REST API 요청에는 JWT 토큰이 포함된 인증 헤더가 필요합니다:

```http
Authorization: Bearer {JWT_TOKEN}
Content-Type: application/json
```

### API 엔드포인트

#### 1. 브로드캐스트 (모든 클라이언트)

```http
POST {endpoint}/api/v1/hubs/{hub}
Authorization: Bearer {JWT_TOKEN}
Content-Type: application/json

{
  "target": "ReceiveMessage",
  "arguments": ["메시지 내용"]
}
```

#### 2. 특정 사용자에게 전송

```http
POST {endpoint}/api/v1/hubs/{hub}/users/{userId}
Authorization: Bearer {JWT_TOKEN}
Content-Type: application/json

{
  "target": "ReceiveMessage",
  "arguments": ["메시지 내용"]
}
```

#### 3. 특정 그룹에 전송

```http
POST {endpoint}/api/v1/hubs/{hub}/groups/{groupName}
Authorization: Bearer {JWT_TOKEN}
Content-Type: application/json

{
  "target": "ReceiveMessage",
  "arguments": ["메시지 내용"]
}
```

#### 4. 사용자를 그룹에 추가

```http
PUT {endpoint}/api/v1/hubs/{hub}/groups/{groupName}/users/{userId}
Authorization: Bearer {JWT_TOKEN}
```

#### 5. 사용자를 그룹에서 제거

```http
DELETE {endpoint}/api/v1/hubs/{hub}/groups/{groupName}/users/{userId}
Authorization: Bearer {JWT_TOKEN}
```

## 보안 고려사항

### 1. AccessKey 보호

- AccessKey는 절대 클라이언트에 노출하면 안 됩니다
- 환경 변수 또는 보안 저장소에 저장
- 코드 저장소에 커밋하지 않음

### 2. 토큰 유효기간

- 기본 유효기간: 60분
- 필요에 따라 조정 가능 (최대 24시간 권장)
- 토큰 만료 전 갱신 로직 구현 권장

### 3. HTTPS 사용

- 모든 통신은 HTTPS를 통해 이루어져야 함
- Azure SignalR Service는 기본적으로 HTTPS 사용

### 4. 토큰 캐싱

- 매 요청마다 새 토큰을 생성하지 않고 유효한 토큰 재사용
- 현재 구현은 매 요청마다 생성 (성능 최적화 여지 있음)

## 구현 예시

### Python에서 JWT 토큰 생성

```python
import jwt
from datetime import datetime, timezone, timedelta

def generate_access_token(endpoint, hub_name, access_key, ttl_minutes=60):
    """Azure SignalR Service용 JWT 토큰 생성"""
    # API URL 구성 (audience로 사용)
    api_url = f"{endpoint}/api/v1/hubs/{hub_name}"
    
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    
    payload = {
        "aud": api_url,  # 중요: API URL 전체를 audience로 사용
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp())
    }
    
    token = jwt.encode(payload, access_key, algorithm="HS256")
    return token
```

### REST API 호출

```python
import requests

def send_message(endpoint, hub_name, message, token):
    """Azure SignalR Service로 메시지 전송"""
    api_url = f"{endpoint}/api/v1/hubs/{hub_name}"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "target": "ReceiveMessage",
        "arguments": [message]
    }
    
    response = requests.post(api_url, headers=headers, json=payload)
    return response.status_code in [200, 202, 204]
```

## 문제 해결

### 401 Unauthorized

- JWT 토큰이 유효하지 않음
- AccessKey가 올바르지 않음
- 토큰이 만료됨
- audience가 올바르지 않음

### 403 Forbidden

- 권한이 없음
- Hub 이름이 올바르지 않음
- Azure SignalR Service 설정 문제

### 404 Not Found

- 엔드포인트 URL이 올바르지 않음
- Hub 이름이 잘못됨
- API 버전이 올바르지 않음

## 참고 자료

- [Azure SignalR Service 공식 문서](https://docs.microsoft.com/azure/azure-signalr/)
- [JWT 표준 (RFC 7519)](https://tools.ietf.org/html/rfc7519)
- [Azure SignalR Service REST API](https://docs.microsoft.com/azure/azure-signalr/signalr-reference-data-plane-rest-api)

