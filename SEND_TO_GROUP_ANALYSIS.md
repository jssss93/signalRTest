# SignalR Send-to-Group API 분석

## 개요

이 문서는 SignalR의 `send-to-group` API를 기반으로 한 메시지 전송 과정을 상세히 분석합니다.

## API 엔드포인트 구조

### FastAPI 엔드포인트

```python
@app.post("/send-to-group")
async def send_to_group(request: GroupMessageRequest):
    """특정 그룹에 메시지 전송"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    try:
        result = await signalr_client.send_to_group(request.group, request.message)
        message_stats["total_sent"] += 1
        message_stats["successful"] += 1
        
        return {
            "success": True,
            "message": f"그룹 '{request.group}'에 메시지가 성공적으로 전송되었습니다.",
            "group": request.group,
            "result": result
        }
    except Exception as e:
        message_stats["failed"] += 1
        logger.error(f"그룹 메시지 전송 실패: {e}")
        raise HTTPException(status_code=500, detail=f"그룹 메시지 전송 실패: {str(e)}")
```

### 요청 모델

```python
class GroupMessageRequest(BaseModel):
    group: str
    message: str
```

## 메시지 전송 플로우

### 1. HTTP 요청 수신

클라이언트에서 다음과 같은 HTTP POST 요청을 보냅니다:

```http
POST /send-to-group
Content-Type: application/json

{
  "group": "Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4",
  "message": "string"
}
```

### 2. SignalR 클라이언트 호출

FastAPI 엔드포인트에서 SignalR 클라이언트의 `send_to_group` 메서드를 호출합니다:

```python
result = await signalr_client.send_to_group(request.group, request.message)
```

### 3. SignalR 클라이언트 내부 처리

#### A. send_to_group 메서드

```python
async def send_to_group(self, group: str, message: str, method: str = "SendMessage") -> Dict[str, Any]:
    """특정 그룹에 메시지 전송
    
    Args:
        group: 그룹 이름
        message: 전송할 메시지
        method: SignalR 메서드 이름
    
    Returns:
        전송 결과 딕셔너리
    """
    return await self.send_message(message, method, group=group)
```

#### B. 내부 REST API 호출

```python
async def _send_message_via_rest_api(self, message: str, method: str, user_id: str = None, group: str = None) -> Dict[str, Any]:
    """Azure SignalR Service REST API를 통한 메시지 전송"""
    try:
        if not self.hub_name:
            self.hub_name = self._extract_hub_name_from_url()
        
        # REST API 엔드포인트 구성
        if user_id:
            # 특정 사용자에게 전송
            api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/users/{quote(user_id)}"
        elif group:
            # 특정 그룹에 전송
            api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/groups/{quote(group)}"
        else:
            # 모든 연결된 클라이언트에게 전송 (브로드캐스트)
            api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}"
        
        # JWT 토큰 생성 (audience는 API URL 전체)
        token = self._generate_access_token(audience=api_url)
        
        # Azure SignalR Service 메시지 페이로드 형식
        payload = {
            "target": method,
            "arguments": [message]
        }
        
        # 인증 헤더
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # REST API 호출
        response = requests.post(api_url, headers=headers, json=payload, timeout=10)
        
        # 응답 처리
        if response.status_code in [200, 202, 204]:
            logger.debug(f"메시지 전송 성공: {message[:50]}...")
            return {
                "success": True,
                "message": "전송됨",
                "status_code": response.status_code,
                "response": response.text if response.text else "OK"
            }
        else:
            logger.error(f"메시지 전송 실패: HTTP {response.status_code}, {response.text}")
            return {
                "success": False,
                "message": f"전송 실패: HTTP {response.status_code}",
                "status_code": response.status_code,
                "error": response.text
            }
```

## JWT 토큰 생성 과정

### 토큰 생성 메서드

```python
def _generate_access_token(self, audience: str = None, user_id: str = None, ttl_minutes: int = 60) -> str:
    """Azure SignalR Service용 JWT 액세스 토큰 생성"""
    try:
        if not self.endpoint or not self.access_key:
            raise ValueError("Endpoint와 AccessKey가 설정되어 있지 않습니다.")
        
        # audience 설정
        # REST API 사용 시: endpoint 자체를 audience로 사용
        if audience is None:
            audience = self.endpoint
        
        # 현재 시간과 만료 시간
        now = datetime.now(timezone.utc)
        exp = now + timedelta(minutes=ttl_minutes)
        
        # JWT 페이로드
        payload = {
            "aud": audience,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp())
        }
        
        # 사용자 ID가 있으면 추가
        if user_id:
            payload["sub"] = user_id
        
        # JWT 토큰 생성 (HS256 알고리즘 사용)
        token = jwt.encode(
            payload,
            self.access_key,
            algorithm="HS256"
        )
        
        logger.debug(f"JWT 토큰 생성 성공 (audience: {audience}, 유효기간: {ttl_minutes}분)")
        return token
        
    except Exception as e:
        logger.error(f"JWT 토큰 생성 실패: {e}")
        raise
```

### 토큰 구조

그룹 메시지 전송 시 생성되는 JWT 토큰의 구조:

```json
{
  "aud": "https://ict-dev-kttranslator-signalr-kc.service.signalr.net/api/v1/hubs/transcriptionhub/groups/Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4",
  "iat": 1698765432,
  "exp": 1698769032
}
```

## Azure SignalR Service REST API

### 그룹 메시지 전송 엔드포인트

```
POST {endpoint}/api/v1/hubs/{hub_name}/groups/{group_name}
```

### 실제 API 호출 예시

```http
POST https://ict-dev-kttranslator-signalr-kc.service.signalr.net/api/v1/hubs/transcriptionhub/groups/Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "target": "SendMessage",
  "arguments": ["Hello Group!"]
}
```

### 응답 처리

성공적인 응답:
- HTTP 상태 코드: 200, 202, 또는 204
- 응답 본문: 일반적으로 비어있음

실패 응답:
- HTTP 상태 코드: 401 (인증 실패), 403 (권한 없음), 404 (리소스 없음), 500 (서버 오류)
- 응답 본문: 오류 메시지

## 클라이언트 측 구현

### JavaScript 클라이언트 예시

```javascript
// 그룹 메시지 전송 (로컬 서버를 통해)
async function sendGroupMessage() {
    const messageContent = document.getElementById('testMessage').value;
    
    if (!messageContent.trim()) {
        alert('메시지 내용을 입력해주세요.');
        return;
    }

    try {
        const response = await fetch('http://localhost:8000/send-to-group', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                group: 'Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4',
                message: messageContent
            })
        });

        if (response.ok) {
            const result = await response.json();
            console.log('그룹 메시지 전송 성공:', result);
            addMessage(`그룹 메시지 전송: ${messageContent}`);
        } else {
            throw new Error(`HTTP ${response.status}`);
        }
    } catch (error) {
        console.error('그룹 메시지 전송 실패:', error);
        addMessage(`그룹 메시지 전송 실패: ${error.message}`);
    }
}
```

## 전체 메시지 전송 플로우

```
1. 클라이언트 HTTP 요청
   ↓
2. FastAPI 엔드포인트 처리
   ↓
3. SignalR 클라이언트 호출
   ↓
4. JWT 토큰 생성
   ↓
5. Azure SignalR Service REST API 호출
   ↓
6. Azure SignalR Service 처리
   ↓
7. 그룹 내 모든 연결된 클라이언트에게 WebSocket으로 메시지 전달
   ↓
8. 클라이언트에서 메시지 수신
```

## 성능 특성

### 비동기 처리

- FastAPI의 비동기 엔드포인트 사용
- SignalR 클라이언트의 비동기 메서드 호출
- 논블로킹 I/O로 높은 동시성 지원

### 오류 처리

- 연결 상태 확인
- JWT 토큰 생성 실패 처리
- HTTP 요청 타임아웃 처리
- 상세한 오류 로깅

### 통계 수집

```python
message_stats = {
    "total_sent": 0,
    "successful": 0,
    "failed": 0,
    "start_time": None,
    "current_rate": 0
}
```

## 보안 고려사항

### JWT 토큰 보안

- HS256 알고리즘 사용
- 토큰 만료 시간 설정 (기본 60분)
- AccessKey를 사용한 서명

### API 엔드포인트 보안

- CORS 설정
- 연결 상태 검증
- 입력 데이터 검증 (Pydantic 모델)

## 확장성

### 배치 처리

그룹 메시지도 배치 처리가 가능합니다:

```python
async def send_messages_batch(self, messages: list, method: str = "SendMessage", user_id: str = None, group: str = None) -> Dict[str, Any]:
    """배치 메시지 전송 - 여러 메시지를 한 번의 API 호출로 전송"""
    return await self._send_batch_via_rest_api(messages, method, user_id, group)
```

### 고성능 전송

HighPerformanceMessageSender를 통한 대량 메시지 처리도 지원됩니다.

## 모니터링 및 디버깅

### 로깅

- 메시지 전송 성공/실패 로그
- JWT 토큰 생성 로그
- API 호출 응답 로그

### 메트릭

- 전송된 메시지 수
- 성공률
- 실패 원인별 통계
