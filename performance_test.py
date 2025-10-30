#!/usr/bin/env python3
"""
SignalR 서버 성능 측정 스크립트
초당 n번의 요청을 보내고 응답 시간과 성공률을 측정합니다.
"""

import asyncio
import aiohttp
import time
import json
import argparse
import statistics
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor
import sys
import signal

@dataclass
class RequestResult:
    """개별 요청 결과"""
    success: bool
    response_time: float
    status_code: Optional[int] = None
    error_message: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    server_timing: Optional[Dict[str, float]] = None

@dataclass
class PerformanceStats:
    """성능 통계"""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_time: float = 0.0
    response_times: List[float] = field(default_factory=list)
    errors: Dict[str, int] = field(default_factory=dict)
    
    @property
    def success_rate(self) -> float:
        """성공률 계산"""
        if self.total_requests == 0:
            return 0.0
        return (self.successful_requests / self.total_requests) * 100
    
    @property
    def requests_per_second(self) -> float:
        """초당 요청 수 계산"""
        if self.total_time == 0:
            return 0.0
        return self.total_requests / self.total_time
    
    @property
    def avg_response_time(self) -> float:
        """평균 응답 시간"""
        if not self.response_times:
            return 0.0
        return statistics.mean(self.response_times)
    
    @property
    def median_response_time(self) -> float:
        """중간값 응답 시간"""
        if not self.response_times:
            return 0.0
        return statistics.median(self.response_times)
    
    @property
    def p95_response_time(self) -> float:
        """95 퍼센타일 응답 시간"""
        if not self.response_times:
            return 0.0
        sorted_times = sorted(self.response_times)
        index = int(len(sorted_times) * 0.95)
        return sorted_times[min(index, len(sorted_times) - 1)]

class PerformanceTester:
    """성능 테스터 클래스"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None
        self.stats = PerformanceStats()
        self.running = False
        self._results = []  # 결과 저장용
        
    async def __aenter__(self):
        """비동기 컨텍스트 매니저 진입"""
        connector = aiohttp.TCPConnector(
            limit=1000,  # 최대 연결 수
            limit_per_host=100,  # 호스트당 최대 연결 수
            ttl_dns_cache=300,  # DNS 캐시 TTL
            use_dns_cache=True,
        )
        
        timeout = aiohttp.ClientTimeout(
            total=30,  # 전체 타임아웃
            connect=10,  # 연결 타임아웃
            sock_read=10  # 소켓 읽기 타임아웃
        )
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={'Content-Type': 'application/json'}
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """비동기 컨텍스트 매니저 종료"""
        if self.session:
            await self.session.close()
    
    async def send_single_request(self, group: str, message: str) -> RequestResult:
        """단일 요청 전송"""
        if not self.session:
            return RequestResult(
                success=False,
                response_time=0.0,
                error_message="Session not initialized"
            )
        
        payload = {
            "group": group,
            "message": message
        }
        
        start_time = time.time()
        
        try:
            async with self.session.post(
                f"{self.base_url}/send-to-group",
                json=payload
            ) as response:
                response_time = time.time() - start_time
                
                if response.status == 200:
                    try:
                        response_data = await response.json()
                        # 서버에서 제공하는 타이밍 정보 활용
                        server_timing = response_data.get('result', {}).get('timing', {})
                        if not server_timing:
                            server_timing = response_data.get('api_timing', {})
                        
                        return RequestResult(
                            success=True,
                            response_time=response_time,
                            status_code=response.status,
                            server_timing=server_timing
                        )
                    except:
                        # JSON 파싱 실패 시 기본 결과 반환
                        return RequestResult(
                            success=True,
                            response_time=response_time,
                            status_code=response.status
                        )
                else:
                    error_text = await response.text()
                    return RequestResult(
                        success=False,
                        response_time=response_time,
                        status_code=response.status,
                        error_message=f"HTTP {response.status}: {error_text}"
                    )
                    
        except asyncio.TimeoutError:
            response_time = time.time() - start_time
            return RequestResult(
                success=False,
                response_time=response_time,
                error_message="Request timeout"
            )
        except Exception as e:
            response_time = time.time() - start_time
            return RequestResult(
                success=False,
                response_time=response_time,
                error_message=str(e)
            )
    
    async def run_load_test(
        self,
        requests_per_second: int,
        duration_seconds: int,
        group: str,
        message: str = "Performance test message"
    ):
        """부하 테스트 실행"""
        print(f"🚀 성능 테스트 시작")
        print(f"   - 목표 RPS: {requests_per_second}")
        print(f"   - 테스트 시간: {duration_seconds}초")
        print(f"   - 그룹: {group}")
        print(f"   - 서버: {self.base_url}")
        print("-" * 50)
        
        self.running = True
        self.stats = PerformanceStats()
        self._results = []  # 결과 초기화
        
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        # 요청 간격 계산 (초)
        interval = 1.0 / requests_per_second
        
        tasks = []
        request_count = 0
        
        while time.time() < end_time and self.running:
            # 현재 시간 기준으로 다음 요청 시간 계산
            next_request_time = start_time + (request_count * interval)
            current_time = time.time()
            
            # 다음 요청까지 대기
            if next_request_time > current_time:
                await asyncio.sleep(next_request_time - current_time)
            
            # 요청 생성
            task = asyncio.create_task(
                self.send_single_request(group, f"{message} #{request_count}")
            )
            tasks.append(task)
            request_count += 1
            
            # 완료된 작업들 처리 (메모리 절약을 위해)
            if len(tasks) >= 100:
                done_tasks = [task for task in tasks if task.done()]
                for task in done_tasks:
                    result = await task
                    self.update_stats(result)
                    tasks.remove(task)
        
        # 남은 작업들 완료 대기
        print("\n⏳ 남은 요청들 완료 대기 중...")
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, RequestResult):
                    self.update_stats(result)
                elif isinstance(result, Exception):
                    self.update_stats(RequestResult(
                        success=False,
                        response_time=0.0,
                        error_message=str(result)
                    ))
        
        self.stats.total_time = time.time() - start_time
        
    def update_stats(self, result: RequestResult):
        """통계 업데이트"""
        self.stats.total_requests += 1
        self._results.append(result)  # 결과 저장
        
        if result.success:
            self.stats.successful_requests += 1
            self.stats.response_times.append(result.response_time)
        else:
            self.stats.failed_requests += 1
            error_key = result.error_message or "Unknown error"
            self.stats.errors[error_key] = self.stats.errors.get(error_key, 0) + 1
    
    def print_results(self):
        """결과 출력"""
        print("\n" + "=" * 60)
        print("성능 테스트 결과")
        print("=" * 60)
        
        print(f"총 요청 수: {self.stats.total_requests:,}")
        print(f"성공한 요청: {self.stats.successful_requests:,}")
        print(f"실패한 요청: {self.stats.failed_requests:,}")
        print(f"성공률: {self.stats.success_rate:.2f}%")
        print(f"실제 RPS: {self.stats.requests_per_second:.2f}")
        print(f"총 소요 시간: {self.stats.total_time:.2f}초")
        
        if self.stats.response_times:
            print(f"\n클라이언트 응답 시간 통계:")
            print(f"   - 평균: {self.stats.avg_response_time*1000:.2f}ms")
            print(f"   - 중간값: {self.stats.median_response_time*1000:.2f}ms")
            print(f"   - 95%ile: {self.stats.p95_response_time*1000:.2f}ms")
            print(f"   - 최소: {min(self.stats.response_times)*1000:.2f}ms")
            print(f"   - 최대: {max(self.stats.response_times)*1000:.2f}ms")
        
        # 서버 타이밍 통계 출력
        server_timings = []
        for result in getattr(self, '_results', []):
            if hasattr(result, 'server_timing') and result.server_timing:
                server_timings.append(result.server_timing)
        
        if server_timings:
            print(f"\n서버 처리 시간 통계:")
            
            # API 처리 시간 통계
            api_times = [t.get('total_api_time_ms', 0) for t in server_timings if 'total_api_time_ms' in t]
            if api_times:
                print(f"   API 처리 시간:")
                print(f"     - 평균: {statistics.mean(api_times):.2f}ms")
                print(f"     - 중간값: {statistics.median(api_times):.2f}ms")
                print(f"     - 최소: {min(api_times):.2f}ms")
                print(f"     - 최대: {max(api_times):.2f}ms")
            
            # SignalR 처리 시간 통계
            signalr_times = [t.get('signalr_processing_ms', 0) for t in server_timings if 'signalr_processing_ms' in t]
            if signalr_times:
                print(f"   SignalR 처리 시간:")
                print(f"     - 평균: {statistics.mean(signalr_times):.2f}ms")
                print(f"     - 중간값: {statistics.median(signalr_times):.2f}ms")
                print(f"     - 최소: {min(signalr_times):.2f}ms")
                print(f"     - 최대: {max(signalr_times):.2f}ms")
            
            # 토큰 생성 시간 통계
            token_times = [t.get('token_generation_ms', 0) for t in server_timings if 'token_generation_ms' in t]
            if token_times:
                print(f"   JWT 토큰 생성 시간:")
                print(f"     - 평균: {statistics.mean(token_times):.2f}ms")
                print(f"     - 중간값: {statistics.median(token_times):.2f}ms")
                print(f"     - 최소: {min(token_times):.2f}ms")
                print(f"     - 최대: {max(token_times):.2f}ms")
            
            # API 호출 시간 통계
            api_request_times = [t.get('api_request_ms', 0) for t in server_timings if 'api_request_ms' in t]
            if api_request_times:
                print(f"   Azure SignalR API 호출 시간:")
                print(f"     - 평균: {statistics.mean(api_request_times):.2f}ms")
                print(f"     - 중간값: {statistics.median(api_request_times):.2f}ms")
                print(f"     - 최소: {min(api_request_times):.2f}ms")
                print(f"     - 최대: {max(api_request_times):.2f}ms")
        
        if self.stats.errors:
            print(f"\n오류 통계:")
            for error, count in sorted(self.stats.errors.items(), key=lambda x: x[1], reverse=True):
                print(f"   - {error}: {count}회")
        
        print("=" * 60)
    
    def stop(self):
        """테스트 중단"""
        self.running = False
        print("\n🛑 테스트 중단 요청됨...")

async def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description="SignalR 서버 성능 테스트")
    parser.add_argument("--rps", type=int, default=10, help="초당 요청 수 (기본값: 10)")
    parser.add_argument("--duration", type=int, default=30, help="테스트 시간(초) (기본값: 30)")
    parser.add_argument("--url", type=str, default="http://localhost:8000", help="서버 URL")
    parser.add_argument("--group", type=str, 
                       default="Session_meeting_YTc3YjBiMDItNDBlOS00MWViLTk2MTItMzkxODQ2YTgwOWE4",
                       help="SignalR 그룹명")
    parser.add_argument("--message", type=str, default="Performance test message", help="전송할 메시지")
    
    args = parser.parse_args()
    
    # Ctrl+C 핸들러 설정
    tester = None
    
    def signal_handler(signum, frame):
        if tester:
            tester.stop()
        else:
            sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        async with PerformanceTester(args.url) as tester:
            await tester.run_load_test(
                requests_per_second=args.rps,
                duration_seconds=args.duration,
                group=args.group,
                message=args.message
            )
            
            tester.print_results()
            
    except KeyboardInterrupt:
        print("\n🛑 사용자에 의해 테스트가 중단되었습니다.")
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
