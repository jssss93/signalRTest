# SignalR 고성능 메시지 전송 서버

FastAPI와 Azure SignalR Service를 사용하여 초당 100개 이상의 메시지를 전송할 수 있는 고성능 서버입니다.

## 주요 기능

- **Azure SignalR Service 표준 연결**: JWT 토큰 기반 인증으로 안전한 연결
- **고성능 메시지 전송**: 초당 100개 이상의 메시지 전송 지원
- **비동기 처리**: asyncio를 활용한 비동기 메시지 처리
- **배치 전송**: 메시지를 배치 단위로 효율적으로 전송
- **버스트 전송**: 대량 메시지를 짧은 시간에 전송
- **실시간 메트릭**: 전송 성능 및 통계 실시간 모니터링
- **그룹 및 사용자 타겟팅**: 특정 그룹/사용자에게 메시지 전송

## 설치 및 실행

### 1. 의존성 설치

```bash
source venv/bin/activate 
pip install -r requirements.txt
```

### 2. 환경 설정

`env.example` 파일을 참고하여 `.env` 파일을 생성하고 SignalR Hub URL을 설정하세요:

```bash
cp env.example .env
```

`.env` 파일에서 다음 설정을 수정하세요:

#### Azure SignalR Service 설정
```env
SIGNALR_HUB_URL=https://your-signalr-service.service.signalr.net/hub
SIGNALR_CONNECTION_STRING=Endpoint=https://your-signalr-service.service.signalr.net;AccessKey=your-access-key;Version=1.0;
SIGNALR_SECRET_KEY=your-access-key
```

### 3. 서버 실행

```bash
python main.py
```

또는

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

서버가 실행되면 `http://localhost:8000`에서 접근할 수 있습니다.

## API 엔드포인트

### 기본 엔드포인트

- `GET /` - 서버 상태 확인
- `GET /health` - 헬스 체크
- `GET /docs` - API 문서 (Swagger UI)

### 메시지 전송

#### 단일 메시지 전송
```http
POST /send-message
Content-Type: application/json

{
    "message": "Hello SignalR!",
    "count": 1,
    "delay_ms": 10
}
```

#### 대량 메시지 전송
```http
POST /send-bulk-messages
Content-Type: application/json

{
    "messages": ["Message 1", "Message 2", "Message 3"],
    "delay_ms": 10
}
```

### 고성능 테스트

#### 성능 테스트 (초당 목표 메시지 수) - 백그라운드
```http
POST /performance-test
Content-Type: application/json

{
    "target_rate": 100,
    "duration_seconds": 60
}
```

응답: 즉시 반환 (백그라운드에서 실행)
```json
{
    "success": true,
    "message": "고성능 테스트가 시작되었습니다...",
    "target_rate": 100,
    "duration": 60
}
```

#### 성능 테스트 (초당 목표 메시지 수) - 동기 (결과 즉시 반환)
```http
POST /performance-test-sync
Content-Type: application/json

{
    "target_rate": 100,
    "duration_seconds": 60
}
```

응답: 테스트 완료 후 결과 반환
```json
{
    "success": true,
    "message": "고성능 테스트 완료",
    "target_rate": 100,
    "duration": 60,
    "metrics": {
        "total_messages": 6000,
        "successful": 5950,
        "failed": 50,
        "success_rate": 99.17,
        "messages_per_second": 102.5,
        "average_latency_ms": 8.3,
        "duration_seconds": 59.8
    }
}
```

#### 버스트 테스트 (대량 메시지 짧은 시간 전송) - 백그라운드
```http
POST /burst-test
Content-Type: application/json

{
    "messages": ["Burst message 1", "Burst message 2", "..."],
    "delay_ms": 0
}
```

#### 버스트 테스트 (대량 메시지 짧은 시간 전송) - 동기 (결과 즉시 반환)
```http
POST /burst-test-sync
Content-Type: application/json

{
    "messages": ["Burst message 1", "Burst message 2", "..."],
    "delay_ms": 0
}
```

응답: 테스트 완료 후 결과 반환
```json
{
    "success": true,
    "message": "버스트 테스트 완료",
    "burst_size": 100,
    "metrics": {
        "total_messages": 100,
        "successful": 98,
        "failed": 2,
        "success_rate": 98.0,
        "messages_per_second": 125.5,
        "average_latency_ms": 7.8,
        "duration_seconds": 0.8
    }
}
```

### 모니터링

#### 실시간 메트릭 조회
```http
GET /performance-metrics
```

응답 예시:
```json
{
    "success": true,
    "metrics": {
        "total_sent": 5000,
        "successful": 4950,
        "failed": 50,
        "success_rate": 99.0,
        "messages_per_second": 125.5,
        "average_latency_ms": 8.2,
        "duration_seconds": 40.0,
        "is_running": true,
        "active_workers": 10
    },
    "timestamp": "2024-01-01T12:00:00"
}
```

#### 테스트 중지
```http
POST /stop-performance-test
```

#### 통계 초기화
```http
POST /reset-stats
```

## 성능 최적화

### 설정 조정

`config.py`에서 다음 설정을 조정하여 성능을 최적화할 수 있습니다:

```python
# 동시 처리 메시지 수
max_concurrent_messages = 1000

# 배치 크기
message_batch_size = 100

# 기본 지연 시간 (밀리초)
default_delay_ms = 10

# 연결 타임아웃
connection_timeout = 30
```

### 워커 수 조정

고성능 메시지 전송기의 워커 수를 조정할 수 있습니다:

```python
# HighPerformanceMessageSender 초기화 시
performance_sender = HighPerformanceMessageSender(
    signalr_client=signalr_client,
    max_concurrent=1000,  # 동시 처리 수
    batch_size=100        # 배치 크기
)

# 워커 시작 시
await performance_sender.start(num_workers=20)  # 워커 수
```

## Azure SignalR Service 사용법

### Azure SignalR Service 설정

1. **Azure Portal에서 SignalR Service 생성**
   - Azure Portal에서 "SignalR Service" 리소스 생성
   - 서비스 모드: "Serverless" 또는 "Default" 선택
   - 리소스 그룹과 위치 설정

2. **연결 문자열 복사**
   - 생성된 SignalR Service의 "Keys" 섹션에서 연결 문자열 복사
   - 연결 문자열 형식: `Endpoint=https://...;AccessKey=...;Version=1.0;`

3. **환경 변수 설정**
   ```env
   SIGNALR_HUB_URL=https://your-service.service.signalr.net/hub
   SIGNALR_CONNECTION_STRING=Endpoint=https://your-service.service.signalr.net;AccessKey=your-key;Version=1.0;
   ```

### 인증 메커니즘

이 서버는 Azure SignalR Service의 표준 JWT 인증 방식을 사용합니다:

1. **JWT 토큰 생성**
   - AccessKey를 사용하여 HS256 알고리즘으로 JWT 토큰 생성
   - 토큰 페이로드에 `aud` (audience), `iat` (issued at), `exp` (expiration) 포함
   - 기본 유효기간: 60분

2. **REST API 인증**
   - 모든 REST API 요청에 `Authorization: Bearer {JWT_TOKEN}` 헤더 포함
   - Azure SignalR Service가 JWT 토큰을 검증하여 요청 인증

3. **지원하는 엔드포인트**
   - 브로드캐스트: `POST /api/v1/hubs/{hub}/`
   - 사용자 타겟: `POST /api/v1/hubs/{hub}/users/{userId}`
   - 그룹 타겟: `POST /api/v1/hubs/{hub}/groups/{group}`
   - 그룹 관리: `PUT/DELETE /api/v1/hubs/{hub}/groups/{group}/users/{userId}`

### 연결 테스트

#### 빠른 테스트 스크립트 실행

```bash
# 연결 테스트 스크립트 실행 (모든 기능 테스트)
python test_connection.py
```

이 스크립트는 다음을 테스트합니다:
- Azure SignalR Service 연결
- 브로드캐스트 메시지 전송
- 특정 사용자에게 메시지 전송
- 특정 그룹에 메시지 전송
- 그룹 관리 (추가/제거)

#### REST API를 통한 테스트

```bash
# 서버 상태 확인
curl http://localhost:8000/

# SignalR 연결 테스트
curl -X POST http://localhost:8000/connect-signalr

# 브로드캐스트 메시지 전송
curl -X POST http://localhost:8000/send-message \
     -H "Content-Type: application/json" \
     -d '{"message": "Hello Azure SignalR!", "count": 1}'

# 성능 테스트 (초당 100개 메시지, 30초간)
curl -X POST http://localhost:8000/performance-test \
     -H "Content-Type: application/json" \
     -d '{"target_rate": 100, "duration_seconds": 30}'
```

## 사용 예시

### Python 클라이언트 예시

```python
import httpx
import asyncio

async def test_performance():
    async with httpx.AsyncClient() as client:
        # 성능 테스트 시작
        response = await client.post(
            "http://localhost:8000/performance-test",
            json={
                "target_rate": 150,  # 초당 150개 메시지
                "duration_seconds": 30  # 30초간
            }
        )
        print(response.json())
        
        # 메트릭 조회
        await asyncio.sleep(5)
        metrics = await client.get("http://localhost:8000/performance-metrics")
        print(metrics.json())

# 테스트 실행
asyncio.run(test_performance())
```

### cURL 예시

```bash
# 성능 테스트 시작 (백그라운드)
curl -X POST "http://localhost:8000/performance-test" \
     -H "Content-Type: application/json" \
     -d '{"target_rate": 100, "duration_seconds": 60}'

# 성능 테스트 시작 (동기 - 결과 즉시 반환)
curl -X POST "http://localhost:8000/performance-test-sync" \
     -H "Content-Type: application/json" \
     -d '{"target_rate": 100, "duration_seconds": 10}'

# 버스트 테스트 (동기 - 결과 즉시 반환)
curl -X POST "http://localhost:8000/burst-test-sync" \
     -H "Content-Type: application/json" \
     -d '{"messages": ["msg1", "msg2", "msg3"], "delay_ms": 0}'

# 메트릭 조회
curl "http://localhost:8000/performance-metrics"

# 테스트 중지
curl -X POST "http://localhost:8000/stop-performance-test"
```

## 아키텍처

### 주요 컴포넌트

1. **FastAPI 서버** (`main.py`)
   - REST API 엔드포인트 제공
   - 백그라운드 태스크 관리
   - 통계 및 모니터링

2. **SignalR 클라이언트** (`signalr_client.py`)
   - Azure SignalR Service REST API 기반 연결
   - JWT 토큰 기반 인증
   - 브로드캐스트, 사용자/그룹 타겟 메시지 전송
   - 그룹 관리 (사용자 추가/제거)

3. **고성능 메시지 전송기** (`high_performance_sender.py`)
   - 비동기 배치 처리
   - 워커 풀 관리
   - 성능 메트릭 수집

4. **설정 관리** (`config.py`)
   - 환경 변수 기반 설정
   - 성능 파라미터 조정

### 성능 특징

- **비동기 처리**: asyncio를 활용한 논블로킹 I/O
- **배치 처리**: 메시지를 배치 단위로 효율적 전송
- **워커 풀**: 여러 워커가 병렬로 메시지 처리
- **세마포어**: 동시 처리 수 제한으로 리소스 보호
- **메트릭 수집**: 실시간 성능 모니터링

## 문제 해결

### 연결 문제

1. SignalR Hub URL이 올바른지 확인
2. 네트워크 연결 상태 확인
3. 방화벽 설정 확인

### 성능 문제

1. 워커 수 조정
2. 배치 크기 조정
3. 동시 처리 수 조정
4. 네트워크 대역폭 확인

### 로그 확인

```bash
# 로그 레벨 조정
export LOG_LEVEL=DEBUG

# 서버 재시작
python main.py
```

## 라이선스

MIT License
