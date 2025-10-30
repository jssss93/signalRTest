# SignalR 성능 테스트 도구

초당 n번의 요청을 SignalR 서버로 보내고 성능을 측정하는 도구입니다.

## 기능

- ⚡ **고성능 비동기 요청**: aiohttp를 사용한 비동기 HTTP 요청
- 📊 **상세한 성능 통계**: 응답 시간, 성공률, RPS 등 측정
- 🎯 **정확한 속도 제어**: 정확히 초당 n번의 요청 전송
- 🛑 **안전한 중단**: Ctrl+C로 언제든 테스트 중단 가능
- 📈 **실시간 모니터링**: 테스트 진행 상황 실시간 표시

## 설치

필요한 패키지를 설치합니다:

```bash
pip install aiohttp
```

## 사용법

### 1. Python 스크립트 직접 실행

```bash
# 기본 사용법 (초당 10회, 30초간)
python3 performance_test.py

# 초당 50회, 60초간 테스트
python3 performance_test.py --rps 50 --duration 60

# 모든 옵션 지정
python3 performance_test.py \
    --rps 100 \
    --duration 120 \
    --url "http://localhost:8000" \
    --group "Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4" \
    --message "Custom test message"
```

### 2. 쉘 스크립트 사용

```bash
# 기본 실행 (초당 10회, 30초)
./run_performance_test.sh

# 초당 50회, 60초간 테스트
./run_performance_test.sh 50 60

# 모든 매개변수 지정
./run_performance_test.sh 100 120 "http://localhost:8000" "your_group_name"
```

## 매개변수

| 매개변수 | 설명 | 기본값 |
|---------|------|--------|
| `--rps` | 초당 요청 수 | 10 |
| `--duration` | 테스트 시간(초) | 30 |
| `--url` | 서버 URL | http://localhost:8000 |
| `--group` | SignalR 그룹명 | Session_meeting_... |
| `--message` | 전송할 메시지 | Performance test message |

## 출력 예시

```
🚀 성능 테스트 시작
   - 목표 RPS: 50
   - 테스트 시간: 60초
   - 그룹: Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4
   - 서버: http://localhost:8000
--------------------------------------------------

⏳ 남은 요청들 완료 대기 중...

============================================================
📊 성능 테스트 결과
============================================================
🔢 총 요청 수: 3,000
✅ 성공한 요청: 2,985
❌ 실패한 요청: 15
📈 성공률: 99.50%
⚡ 실제 RPS: 49.75
⏱️  총 소요 시간: 60.30초

⏱️  응답 시간 통계:
   - 평균: 45.23ms
   - 중간값: 42.10ms
   - 95%ile: 78.45ms
   - 최소: 12.34ms
   - 최대: 156.78ms

❌ 오류 통계:
   - Request timeout: 10회
   - HTTP 500: Internal Server Error: 5회
============================================================
```

## 성능 최적화 팁

### 1. 시스템 리소스 확인
```bash
# 동시 연결 수 제한 확인
ulimit -n

# 필요시 증가
ulimit -n 65536
```

### 2. 서버 설정 최적화
- `config.py`에서 `max_concurrent_messages` 값 조정
- 서버 워커 수 증가 (`server_workers`)
- 연결 타임아웃 설정 조정

### 3. 네트워크 최적화
- 로컬 테스트 시 localhost 사용
- 네트워크 지연 최소화
- 방화벽/보안 소프트웨어 확인

## 주의사항

1. **서버 부하**: 높은 RPS로 테스트할 때 서버에 과부하가 걸릴 수 있습니다.
2. **네트워크 제한**: 네트워크 대역폭과 연결 수 제한을 고려하세요.
3. **시스템 리소스**: 높은 동시 연결 수는 시스템 리소스를 많이 사용합니다.
4. **테스트 환경**: 프로덕션 환경에서는 신중하게 사용하세요.

## 문제 해결

### 연결 오류가 많이 발생하는 경우
- 서버가 실행 중인지 확인
- URL이 올바른지 확인
- 방화벽 설정 확인

### 타임아웃 오류가 발생하는 경우
- 서버 성능 확인
- RPS를 낮춰서 테스트
- 타임아웃 설정 조정

### 메모리 사용량이 높은 경우
- 테스트 시간을 줄이거나
- RPS를 낮춰서 실행
- 시스템 리소스 모니터링

## 라이센스

이 도구는 MIT 라이센스 하에 제공됩니다.
