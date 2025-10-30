#!/bin/bash

# SignalR 고성능 메시지 전송 서버 실행 스크립트

echo "🚀 SignalR 고성능 메시지 전송 서버 시작"
echo "=========================================="

# 가상환경 활성화 확인
if [ ! -d "venv" ]; then
    echo "❌ 가상환경이 없습니다. 생성 중..."
    python3 -m venv venv
fi

# 가상환경 활성화
source venv/bin/activate

# 의존성 설치 확인
echo "📦 의존성 설치 확인 중..."
pip install -r requirements.txt > /dev/null 2>&1

# 환경 파일 확인
if [ ! -f ".env" ]; then
    echo "⚠️  .env 파일이 없습니다. env.example을 복사합니다..."
    cp env.example .env
    echo "📝 .env 파일을 편집하여 SignalR 설정을 확인하세요."
fi

# 포트 사용 확인
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null ; then
    echo "⚠️  포트 8000이 이미 사용 중입니다. 기존 프로세스를 종료합니다..."
    lsof -ti:8000 | xargs kill -9
fi

echo "🎯 서버 시작 중..."
echo "📡 서버 주소: http://localhost:8000"
echo "📚 API 문서: http://localhost:8000/docs"
echo "🔍 헬스 체크: http://localhost:8000/health"
echo ""
echo "⏹️  서버를 중지하려면 Ctrl+C를 누르세요"
echo ""

# 서버 실행
python main.py
