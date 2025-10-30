#!/bin/bash

# SignalR 성능 테스트 실행 스크립트

echo "🚀 SignalR 성능 테스트 도구"
echo "================================"

# 기본값 설정
RPS=${1:-10}
DURATION=${2:-30}
URL=${3:-"http://localhost:8000"}
GROUP=${4:-"Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4"}

echo "설정:"
echo "  - 초당 요청 수: $RPS"
echo "  - 테스트 시간: ${DURATION}초"
echo "  - 서버 URL: $URL"
echo "  - 그룹: $GROUP"
echo ""

# 가상환경 활성화 (있는 경우)
if [ -d "venv" ]; then
    echo "🔧 가상환경 활성화 중..."
    source venv/bin/activate
fi

# 필요한 패키지 설치 확인
echo "📦 의존성 확인 중..."
python3 -c "import aiohttp" 2>/dev/null || {
    echo "❌ aiohttp가 설치되지 않았습니다. 설치 중..."
    pip install aiohttp
}

# 성능 테스트 실행
echo "🏃 성능 테스트 시작..."
python3 performance_test.py \
    --rps $RPS \
    --duration $DURATION \
    --url "$URL" \
    --group "$GROUP" \
    --message "Load test from script"

echo ""
echo "✅ 테스트 완료!"
