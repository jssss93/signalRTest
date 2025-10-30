#!/usr/bin/env python3
"""
동기 부하 테스트 API 테스트 스크립트
"""
import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"

def test_sync_performance():
    """동기 성능 테스트"""
    print("=" * 80)
    print("동기 성능 테스트 (결과 즉시 반환)")
    print("=" * 80)
    
    url = f"{BASE_URL}/performance-test-sync"
    payload = {
        "target_rate": 50,  # 초당 50개
        "duration_seconds": 5  # 5초간
    }
    
    print(f"\n요청 시작: {datetime.now().isoformat()}")
    print(f"목표: 초당 {payload['target_rate']}개 메시지, {payload['duration_seconds']}초간")
    print("\n테스트 실행 중... (완료까지 기다리는 중)")
    
    try:
        response = requests.post(url, json=payload, timeout=120)
        
        print(f"\n응답 수신: {datetime.now().isoformat()}")
        print(f"상태 코드: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ 테스트 완료!")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            if "metrics" in result:
                metrics = result["metrics"]
                print("\n" + "=" * 80)
                print("📊 테스트 결과 요약")
                print("=" * 80)
                print(f"총 메시지 수:      {metrics.get('total_messages', 0):,}개")
                print(f"성공:             {metrics.get('successful', 0):,}개")
                print(f"실패:             {metrics.get('failed', 0):,}개")
                print(f"성공률:           {metrics.get('success_rate', 0):.2f}%")
                print(f"초당 메시지 수:    {metrics.get('messages_per_second', 0):.2f} msg/s")
                print(f"평균 지연시간:     {metrics.get('average_latency_ms', 0):.2f} ms")
                print(f"실행 시간:         {metrics.get('duration_seconds', 0):.2f}초")
                print("=" * 80)
        else:
            print(f"\n❌ 테스트 실패: {response.status_code}")
            print(response.text)
            
    except requests.exceptions.Timeout:
        print("\n❌ 타임아웃: 120초 초과")
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")

def test_sync_burst():
    """동기 버스트 테스트"""
    print("\n\n" + "=" * 80)
    print("동기 버스트 테스트 (결과 즉시 반환)")
    print("=" * 80)
    
    url = f"{BASE_URL}/burst-test-sync"
    
    # 테스트 메시지 생성
    messages = [f"Burst message #{i}" for i in range(1, 51)]  # 50개 메시지
    
    payload = {
        "messages": messages,
        "delay_ms": 0
    }
    
    print(f"\n요청 시작: {datetime.now().isoformat()}")
    print(f"메시지 수: {len(messages)}개")
    print("\n테스트 실행 중... (완료까지 기다리는 중)")
    
    try:
        response = requests.post(url, json=payload, timeout=120)
        
        print(f"\n응답 수신: {datetime.now().isoformat()}")
        print(f"상태 코드: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ 테스트 완료!")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            if "metrics" in result:
                metrics = result["metrics"]
                print("\n" + "=" * 80)
                print("📊 테스트 결과 요약")
                print("=" * 80)
                print(f"총 메시지 수:      {metrics.get('total_messages', 0):,}개")
                print(f"성공:             {metrics.get('successful', 0):,}개")
                print(f"실패:             {metrics.get('failed', 0):,}개")
                print(f"성공률:           {metrics.get('success_rate', 0):.2f}%")
                print(f"초당 메시지 수:    {metrics.get('messages_per_second', 0):.2f} msg/s")
                print(f"평균 지연시간:     {metrics.get('average_latency_ms', 0):.2f} ms")
                print(f"실행 시간:         {metrics.get('duration_seconds', 0):.2f}초")
                print("=" * 80)
        else:
            print(f"\n❌ 테스트 실패: {response.status_code}")
            print(response.text)
            
    except requests.exceptions.Timeout:
        print("\n❌ 타임아웃: 120초 초과")
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")

def test_async_performance():
    """비동기 성능 테스트 (백그라운드)"""
    print("\n\n" + "=" * 80)
    print("비동기 성능 테스트 (백그라운드 실행)")
    print("=" * 80)
    
    url = f"{BASE_URL}/performance-test"
    payload = {
        "target_rate": 50,
        "duration_seconds": 10
    }
    
    print(f"\n요청 시작: {datetime.now().isoformat()}")
    print(f"목표: 초당 {payload['target_rate']}개 메시지, {payload['duration_seconds']}초간")
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        
        print(f"응답 수신: {datetime.now().isoformat()}")
        print(f"상태 코드: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ 테스트 시작됨 (백그라운드에서 실행 중)")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            print("\n💡 /performance-metrics 엔드포인트에서 진행 상황을 확인할 수 있습니다.")
        else:
            print(f"\n❌ 테스트 실패: {response.status_code}")
            print(response.text)
            
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")

if __name__ == "__main__":
    print("\n🚀 SignalR 동기/비동기 부하 테스트 API 테스트\n")
    print("⚠️  주의: 서버가 http://localhost:8000 에서 실행 중이어야 합니다.\n")
    
    # 1. 동기 성능 테스트
    test_sync_performance()
    
    # 2. 동기 버스트 테스트
    test_sync_burst()
    
    # 3. 비동기 성능 테스트 (비교용)
    test_async_performance()
    
    print("\n\n✅ 모든 테스트 완료!\n")

