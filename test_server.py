#!/usr/bin/env python3
"""
SignalR 고성능 메시지 전송 서버 테스트 스크립트
"""

import asyncio
import httpx
import json
import time
from typing import Dict, Any

class SignalRServerTester:
    """SignalR 서버 테스트 클래스"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def check_server_status(self) -> Dict[str, Any]:
        """서버 상태 확인"""
        print("🔍 서버 상태 확인 중...")
        try:
            response = await self.client.get(f"{self.base_url}/")
            result = response.json()
            print(f"✅ 서버 상태: {result['status']}")
            print(f"📡 SignalR 연결: {'연결됨' if result['signalr_connected'] else '연결 안됨'}")
            return result
        except Exception as e:
            print(f"❌ 서버 상태 확인 실패: {e}")
            return {}
    
    async def send_single_message(self, message: str) -> Dict[str, Any]:
        """단일 메시지 전송 테스트"""
        print(f"📤 단일 메시지 전송: '{message}'")
        try:
            response = await self.client.post(
                f"{self.base_url}/send-message",
                json={"message": message, "count": 1, "delay_ms": 10}
            )
            result = response.json()
            print(f"✅ 전송 결과: {result['message']}")
            return result
        except Exception as e:
            print(f"❌ 메시지 전송 실패: {e}")
            return {}
    
    async def send_bulk_messages(self, messages: list) -> Dict[str, Any]:
        """대량 메시지 전송 테스트"""
        print(f"📦 대량 메시지 전송: {len(messages)}개")
        try:
            response = await self.client.post(
                f"{self.base_url}/send-bulk-messages",
                json={"messages": messages, "delay_ms": 5}
            )
            result = response.json()
            print(f"✅ 전송 결과: {result['message']}")
            return result
        except Exception as e:
            print(f"❌ 대량 메시지 전송 실패: {e}")
            return {}
    
    async def run_performance_test(self, target_rate: int = 100, duration: int = 30) -> Dict[str, Any]:
        """성능 테스트 실행"""
        print(f"🚀 성능 테스트 시작: 초당 {target_rate}개 메시지, {duration}초간")
        try:
            response = await self.client.post(
                f"{self.base_url}/performance-test",
                json={"target_rate": target_rate, "duration_seconds": duration}
            )
            result = response.json()
            print(f"✅ 테스트 시작: {result['message']}")
            return result
        except Exception as e:
            print(f"❌ 성능 테스트 시작 실패: {e}")
            return {}
    
    async def run_burst_test(self, messages: list) -> Dict[str, Any]:
        """버스트 테스트 실행"""
        print(f"💥 버스트 테스트 시작: {len(messages)}개 메시지")
        try:
            response = await self.client.post(
                f"{self.base_url}/burst-test",
                json={"messages": messages, "delay_ms": 0}
            )
            result = response.json()
            print(f"✅ 버스트 테스트 시작: {result['message']}")
            return result
        except Exception as e:
            print(f"❌ 버스트 테스트 시작 실패: {e}")
            return {}
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """성능 메트릭 조회"""
        print("📊 성능 메트릭 조회 중...")
        try:
            response = await self.client.get(f"{self.base_url}/performance-metrics")
            result = response.json()
            
            if result.get("success"):
                metrics = result["metrics"]
                print(f"📈 총 전송: {metrics['total_sent']}개")
                print(f"✅ 성공: {metrics['successful']}개")
                print(f"❌ 실패: {metrics['failed']}개")
                print(f"📊 성공률: {metrics['success_rate']:.2f}%")
                print(f"⚡ 초당 메시지: {metrics['messages_per_second']:.2f}개")
                print(f"⏱️ 평균 지연시간: {metrics['average_latency_ms']:.2f}ms")
                print(f"🔄 실행 중: {'예' if metrics['is_running'] else '아니오'}")
            
            return result
        except Exception as e:
            print(f"❌ 메트릭 조회 실패: {e}")
            return {}
    
    async def stop_performance_test(self) -> Dict[str, Any]:
        """성능 테스트 중지"""
        print("⏹️ 성능 테스트 중지 중...")
        try:
            response = await self.client.post(f"{self.base_url}/stop-performance-test")
            result = response.json()
            print(f"✅ {result['message']}")
            return result
        except Exception as e:
            print(f"❌ 테스트 중지 실패: {e}")
            return {}
    
    async def reset_stats(self) -> Dict[str, Any]:
        """통계 초기화"""
        print("🔄 통계 초기화 중...")
        try:
            response = await self.client.post(f"{self.base_url}/reset-stats")
            result = response.json()
            print(f"✅ {result['message']}")
            return result
        except Exception as e:
            print(f"❌ 통계 초기화 실패: {e}")
            return {}

async def run_comprehensive_test():
    """종합 테스트 실행"""
    print("🧪 SignalR 고성능 서버 종합 테스트 시작\n")
    
    async with SignalRServerTester() as tester:
        # 1. 서버 상태 확인
        await tester.check_server_status()
        print()
        
        # 2. 단일 메시지 전송 테스트
        await tester.send_single_message("Hello SignalR!")
        print()
        
        # 3. 대량 메시지 전송 테스트
        test_messages = [f"Bulk message {i}" for i in range(10)]
        await tester.send_bulk_messages(test_messages)
        print()
        
        # 4. 성능 테스트 (초당 50개 메시지, 10초간)
        await tester.run_performance_test(target_rate=50, duration=10)
        print()
        
        # 5. 테스트 진행 상황 모니터링
        print("📊 테스트 진행 상황 모니터링 (5초마다)...")
        for i in range(3):
            await asyncio.sleep(5)
            await tester.get_performance_metrics()
            print()
        
        # 6. 테스트 중지
        await tester.stop_performance_test()
        print()
        
        # 7. 최종 메트릭 조회
        print("📈 최종 성능 메트릭:")
        await tester.get_performance_metrics()
        print()
        
        # 8. 버스트 테스트
        burst_messages = [f"Burst message {i}" for i in range(20)]
        await tester.run_burst_test(burst_messages)
        print()
        
        # 9. 버스트 테스트 메트릭 조회
        await asyncio.sleep(2)
        await tester.get_performance_metrics()
        print()
        
        # 10. 통계 초기화
        await tester.reset_stats()
        print()
    
    print("🎉 종합 테스트 완료!")

async def run_high_performance_test():
    """고성능 테스트 실행"""
    print("🚀 고성능 테스트 시작 (초당 100개 메시지, 30초간)\n")
    
    async with SignalRServerTester() as tester:
        # 서버 상태 확인
        await tester.check_server_status()
        print()
        
        # 고성능 테스트 시작
        await tester.run_performance_test(target_rate=100, duration=30)
        print()
        
        # 실시간 모니터링
        print("📊 실시간 성능 모니터링...")
        for i in range(6):  # 30초를 5초씩 6번 모니터링
            await asyncio.sleep(5)
            print(f"--- {i+1}번째 체크 ({(i+1)*5}초 경과) ---")
            await tester.get_performance_metrics()
            print()
        
        # 테스트 중지
        await tester.stop_performance_test()
        print()
        
        # 최종 결과
        print("📈 최종 성능 결과:")
        await tester.get_performance_metrics()
    
    print("🎉 고성능 테스트 완료!")

async def main():
    """메인 함수"""
    print("SignalR 고성능 메시지 전송 서버 테스트")
    print("=" * 50)
    
    while True:
        print("\n테스트 옵션을 선택하세요:")
        print("1. 종합 테스트 (기본 기능 테스트)")
        print("2. 고성능 테스트 (초당 100개 메시지)")
        print("3. 서버 상태만 확인")
        print("4. 종료")
        
        choice = input("\n선택 (1-4): ").strip()
        
        if choice == "1":
            await run_comprehensive_test()
        elif choice == "2":
            await run_high_performance_test()
        elif choice == "3":
            async with SignalRServerTester() as tester:
                await tester.check_server_status()
        elif choice == "4":
            print("👋 테스트를 종료합니다.")
            break
        else:
            print("❌ 잘못된 선택입니다. 1-4 중에서 선택하세요.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 테스트가 중단되었습니다.")
    except Exception as e:
        print(f"❌ 테스트 실행 중 오류 발생: {e}")
