# SignalR 클라이언트 수정 사항

## 수정 날짜
2025-10-29

## 주요 변경 사항

### 1. Azure SignalR Service 표준 인증 방식 구현

#### 변경 전
- AccessKey를 Bearer 토큰으로 직접 사용 (잘못된 방식)
- JWT 토큰 없이 인증 시도
- 여러 엔드포인트를 시도하는 비효율적인 방식

#### 변경 후
- **JWT (JSON Web Token) 기반 인증 구현**
- HS256 알고리즘을 사용한 토큰 서명
- 올바른 audience 형식 사용

### 2. JWT 토큰 생성 로직

#### 핵심 발견사항
Azure SignalR Service REST API를 사용할 때 JWT 토큰의 **audience는 API URL 전체**여야 합니다.

```python
# 올바른 방식
audience = f"{endpoint}/api/v1/hubs/{hub_name}"

# 잘못된 방식들
audience = endpoint  # ❌
audience = f"{endpoint}/client/"  # ❌
```

#### 토큰 페이로드 구조
```json
{
  "aud": "https://endpoint/api/v1/hubs/hub_name",
  "iat": 1234567890,
  "exp": 1234571490
}
```

### 3. REST API 엔드포인트 표준화

#### 지원하는 엔드포인트

1. **브로드캐스트 (모든 클라이언트)**
   ```
   POST {endpoint}/api/v1/hubs/{hub}
   ```

2. **특정 사용자에게 전송**
   ```
   POST {endpoint}/api/v1/hubs/{hub}/users/{userId}
   ```

3. **특정 그룹에 전송**
   ```
   POST {endpoint}/api/v1/hubs/{hub}/groups/{group}
   ```

4. **사용자를 그룹에 추가**
   ```
   PUT {endpoint}/api/v1/hubs/{hub}/groups/{group}/users/{userId}
   ```

5. **사용자를 그룹에서 제거**
   ```
   DELETE {endpoint}/api/v1/hubs/{hub}/groups/{group}/users/{userId}
   ```

### 4. 새로 추가된 기능

#### 그룹 및 사용자 타겟팅
```python
# 특정 사용자에게 메시지 전송
await client.send_to_user("user-123", "메시지")

# 특정 그룹에 메시지 전송
await client.send_to_group("group-name", "메시지")

# 사용자를 그룹에 추가
await client.add_user_to_group("user-123", "group-name")

# 사용자를 그룹에서 제거
await client.remove_user_from_group("user-123", "group-name")
```

### 5. 의존성 추가

`requirements.txt`에 PyJWT 추가:
```
PyJWT==2.8.0
```

### 6. 코드 구조 개선

#### signalr_client.py
- `_parse_connection_string()`: 연결 문자열 파싱 개선
- `_extract_hub_name_from_url()`: Hub 이름 추출 로직 추가
- `_generate_access_token()`: JWT 토큰 생성 로직 구현
- `send_to_user()`: 특정 사용자 타겟 메시지 전송
- `send_to_group()`: 특정 그룹 타겟 메시지 전송
- `add_user_to_group()`: 그룹 관리 기능
- `remove_user_from_group()`: 그룹 관리 기능

### 7. 테스트 스크립트 추가

#### test_connection.py
모든 SignalR 기능을 테스트하는 포괄적인 스크립트:
- 연결 테스트
- 브로드캐스트 메시지 전송
- 사용자 타겟 메시지 전송
- 그룹 타겟 메시지 전송
- 그룹 관리 기능

### 8. 문서화

#### AUTHENTICATION.md
Azure SignalR Service의 JWT 인증 메커니즘을 상세히 설명:
- JWT 토큰 구조
- audience 형식의 중요성
- 보안 고려사항
- 구현 예시

#### README.md 업데이트
- Azure SignalR Service 표준 연결 방식 설명
- 인증 메커니즘 설명
- 새로운 기능 소개

## 테스트 결과

모든 기능이 정상적으로 작동합니다:

```
✅ 연결 성공
✅ 브로드캐스트 메시지 전송 성공
✅ 특정 사용자에게 메시지 전송 성공
✅ 특정 그룹에 메시지 전송 성공
✅ 사용자를 그룹에 추가 성공
✅ 사용자를 그룹에서 제거 성공
```

## 핵심 학습 포인트

### 🔑 가장 중요한 발견
Azure SignalR Service REST API를 사용할 때 JWT 토큰의 **audience는 API URL 전체**를 사용해야 합니다.

```python
# 각 API 호출마다 해당 API URL을 audience로 사용
audience = f"{endpoint}/api/v1/hubs/{hub_name}"  # 브로드캐스트
audience = f"{endpoint}/api/v1/hubs/{hub_name}/users/{user_id}"  # 사용자 타겟
audience = f"{endpoint}/api/v1/hubs/{hub_name}/groups/{group}"  # 그룹 타겟
```

이것이 **401 Unauthorized 에러를 해결한 핵심**이었습니다.

## 사용 방법

### 1. 의존성 설치
```bash
pip install -r requirements.txt
```

### 2. 연결 테스트
```bash
python test_connection.py
```

### 3. 서버 실행
```bash
python main.py
```

## 추후 개선 가능 사항

1. **토큰 캐싱**: 현재는 매 요청마다 JWT 토큰을 생성하지만, 유효한 토큰을 캐싱하여 성능 개선 가능

2. **토큰 자동 갱신**: 토큰 만료 전 자동으로 갱신하는 로직 추가

3. **에러 재시도 로직**: 일시적인 네트워크 오류 시 자동 재시도

4. **연결 풀링**: requests 세션을 재사용하여 성능 개선

5. **비동기 HTTP 요청**: `httpx` 라이브러리를 사용하여 완전한 비동기 처리

## 참고 자료

- [Azure SignalR Service 공식 문서](https://docs.microsoft.com/azure/azure-signalr/)
- [JWT 표준 (RFC 7519)](https://tools.ietf.org/html/rfc7519)
- [Azure SignalR Service REST API](https://docs.microsoft.com/azure/azure-signalr/signalr-reference-data-plane-rest-api)

