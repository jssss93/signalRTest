# 동기 부하 테스트 API 가이드

## 개요

이제 SignalR 부하 테스트를 **동기(Foreground)** 또는 **비동기(Background)** 방식으로 실행할 수 있습니다.

## API 비교

### 비동기 방식 (Background)

- **즉시 응답 반환** - 테스트가 백그라운드에서 실행됨
- **비블로킹** - 다른 요청을 즉시 처리 가능
- **진행 상황 조회** - `/performance-metrics` 엔드포인트로 확인

### 동기 방식 (Foreground) ⭐ **새로 추가됨**

- **완료 후 응답 반환** - 테스트가 완료될 때까지 대기
- **상세한 결과 제공** - 응답에 전체 메트릭 포함
- **블로킹** - 요청이 완료될 때까지 연결 유지

## 새로 추가된 API 엔드포인트

### 1. 동기 성능 테스트

**엔드포인트:** `POST /performance-test-sync`

**설명:** 초당 목표 메시지 수로 전송하고, 완료 후 상세 결과 반환

**요청:**
```json
{
  "target_rate": 100,
  "duration_seconds": 60
}
```

**응답:**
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
    "duration_seconds": 59.8,
    "is_running": false
  }
}
```

### 2. 동기 버스트 테스트

**엔드포인트:** `POST /burst-test-sync`

**설명:** 대량 메시지를 짧은 시간에 전송하고, 완료 후 상세 결과 반환

**요청:**
```json
{
  "messages": [
    "Message 1",
    "Message 2",
    "Message 3"
  ],
  "delay_ms": 0
}
```

**응답:**
```json
{
  "success": true,
  "message": "버스트 테스트 완료",
  "burst_size": 3,
  "metrics": {
    "total_messages": 3,
    "successful": 3,
    "failed": 0,
    "success_rate": 100.0,
    "messages_per_second": 150.5,
    "average_latency_ms": 6.5,
    "duration_seconds": 0.02,
    "is_running": false
  }
}
```

## 사용 예시

### cURL을 사용한 테스트

```bash
# 1. 동기 성능 테스트 (10초간 초당 50개)
curl -X POST "http://localhost:8000/performance-test-sync" \
     -H "Content-Type: application/json" \
     -d '{"target_rate": 50, "duration_seconds": 10}'

# 2. 동기 버스트 테스트 (100개 메시지)
curl -X POST "http://localhost:8000/burst-test-sync" \
     -H "Content-Type: application/json" \
     -d '{"messages": ["msg1", "msg2", "msg3"], "delay_ms": 0}'
```

### Python을 사용한 테스트

```python
import requests

# 동기 성능 테스트
response = requests.post(
    "http://localhost:8000/performance-test-sync",
    json={
        "target_rate": 100,
        "duration_seconds": 30
    },
    timeout=120  # 충분한 타임아웃 설정
)

result = response.json()
print(f"총 메시지: {result['metrics']['total_messages']}")
print(f"성공률: {result['metrics']['success_rate']:.2f}%")
print(f"초당 메시지: {result['metrics']['messages_per_second']:.2f}")
```

### 테스트 스크립트 실행

프로젝트에 포함된 테스트 스크립트를 사용하세요:

```bash
# 서버가 실행 중인지 확인
curl http://localhost:8000/health

# 테스트 스크립트 실행
python test_sync_api.py
```

## 언제 어떤 방식을 사용해야 할까?

### 동기 방식 (Sync)을 사용하는 경우

✅ **자동화된 테스트 스크립트**에서 결과를 바로 확인하고 싶을 때
✅ **CI/CD 파이프라인**에서 성능 검증이 필요할 때
✅ **즉각적인 피드백**이 필요한 개발/디버깅 중일 때
✅ **비교적 짧은 테스트** (1분 이하) 실행 시

### 비동기 방식 (Async)을 사용하는 경우

✅ **장시간 테스트** (5분 이상) 실행 시
✅ **여러 테스트를 병렬**로 실행하고 싶을 때
✅ **실시간 모니터링**이 중요할 때 (`/performance-metrics`로 조회)
✅ **서버 리소스**를 절약하고 싶을 때

## 메트릭 상세 설명

응답의 `metrics` 객체에는 다음 정보가 포함됩니다:

| 필드 | 설명 |
|------|------|
| `total_messages` | 전송 시도한 총 메시지 수 |
| `successful` | 성공적으로 전송된 메시지 수 |
| `failed` | 전송 실패한 메시지 수 |
| `success_rate` | 성공률 (%) |
| `messages_per_second` | 초당 메시지 전송 수 (실제 처리량) |
| `average_latency_ms` | 평균 응답 지연 시간 (밀리초) |
| `duration_seconds` | 실제 테스트 실행 시간 (초) |
| `is_running` | 테스트 실행 여부 (동기의 경우 항상 false) |

## 주의사항

### 타임아웃 설정

동기 API는 테스트가 완료될 때까지 연결을 유지합니다. 클라이언트에서 충분한 타임아웃을 설정하세요:

```python
# Python requests
response = requests.post(url, json=payload, timeout=120)  # 120초

# cURL
curl --max-time 120 ...
```

### 동시 실행 제한

동기 API를 여러 번 동시에 호출하면 서버 리소스를 많이 사용할 수 있습니다. 한 번에 하나씩 실행하는 것을 권장합니다.

### 서버 부하

긴 시간 동안 높은 메시지 전송률로 테스트하면 서버와 Azure SignalR Service에 부하가 걸릴 수 있습니다. 적절한 값으로 시작하세요:

- **권장 시작값**: `target_rate: 50`, `duration_seconds: 10`
- **점진적 증가**: 성공 후 점차 값을 늘려가며 테스트

## 트러블슈팅

### 타임아웃 오류

```
requests.exceptions.ReadTimeout: HTTPConnectionPool(host='localhost', port=8000): 
Read timed out. (read timeout=30)
```

**해결방법:** 더 긴 타임아웃 설정
```python
response = requests.post(url, json=payload, timeout=120)
```

### 503 Service Unavailable

```json
{
  "detail": "고성능 메시지 전송기가 초기화되지 않았습니다."
}
```

**해결방법:** 서버를 재시작하고 SignalR 연결이 정상인지 확인
```bash
curl http://localhost:8000/health
```

### 메트릭이 표시되지 않음

**원인:** 이전 버전의 API를 호출했을 가능성
**해결방법:** 올바른 엔드포인트 사용 (`-sync` 접미사 확인)

## API 전체 목록

| 엔드포인트 | 방식 | 설명 |
|-----------|------|------|
| `/performance-test` | 비동기 | 성능 테스트 (백그라운드) |
| `/performance-test-sync` | 동기 | 성능 테스트 (결과 즉시 반환) ⭐ |
| `/burst-test` | 비동기 | 버스트 테스트 (백그라운드) |
| `/burst-test-sync` | 동기 | 버스트 테스트 (결과 즉시 반환) ⭐ |
| `/performance-metrics` | 조회 | 현재 실행 중인 테스트 메트릭 |
| `/stop-performance-test` | 제어 | 실행 중인 테스트 중지 |

## 참고

- 동기 API는 FastAPI의 비동기 핸들러에서 `await`로 직접 실행됩니다
- 백그라운드 작업(`BackgroundTasks`)을 사용하지 않습니다
- 응답에는 전체 테스트 메트릭이 포함됩니다

