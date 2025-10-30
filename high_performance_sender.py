import asyncio
import time
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import statistics

logger = logging.getLogger(__name__)

@dataclass
class MessageBatch:
    """메시지 배치 정보"""
    messages: List[str]
    batch_id: str
    created_at: float
    priority: int = 0

@dataclass
class PerformanceMetrics:
    """성능 메트릭"""
    messages_per_second: float
    average_latency_ms: float
    success_rate: float
    total_messages: int
    failed_messages: int
    duration_seconds: float

class HighPerformanceMessageSender:
    """고성능 메시지 전송기 - 초당 100개 이상 메시지 처리"""
    
    def __init__(self, signalr_client, max_concurrent: int = 1000, batch_size: int = 100):
        self.signalr_client = signalr_client
        self.max_concurrent = max_concurrent
        self.batch_size = batch_size
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.message_queue = asyncio.Queue()
        self.metrics = {
            "total_sent": 0,
            "successful": 0,
            "failed": 0,
            "latencies": [],
            "start_time": None
        }
        self.is_running = False
        self.workers = []
        
    async def start(self, num_workers: int = 10):
        """메시지 전송 워커 시작"""
        if self.is_running:
            return
            
        self.is_running = True
        self.metrics["start_time"] = time.time()
        
        # 워커 태스크 생성
        for i in range(num_workers):
            worker = asyncio.create_task(self._worker(f"worker-{i}"))
            self.workers.append(worker)
            
        logger.info(f"{num_workers}개의 메시지 전송 워커가 시작되었습니다.")
    
    async def stop(self):
        """메시지 전송 워커 중지"""
        if not self.is_running:
            return
            
        self.is_running = False
        
        # 모든 워커 태스크 취소
        for worker in self.workers:
            worker.cancel()
            
        # 남은 태스크 완료 대기
        await asyncio.gather(*self.workers, return_exceptions=True)
        self.workers.clear()
        
        logger.info("모든 메시지 전송 워커가 중지되었습니다.")
    
    async def send_messages_high_performance(
        self, 
        messages: List[str], 
        target_rate: int = 100,
        duration_seconds: Optional[int] = None
    ) -> PerformanceMetrics:
        """고성능 메시지 전송 - 배치 처리 최적화"""
        
        start_time = time.time()
        end_time = start_time + (duration_seconds or 60)
        
        # 배치 크기 계산 (초당 목표 전송량에 따라 조정)
        if target_rate >= 1000:
            batch_size = min(max(target_rate // 5, 50), 200)  # 고속: 50-200개 사이
        else:
            batch_size = min(max(target_rate // 10, 10), 50)  # 일반: 10-50개 사이
        batch_interval = batch_size / target_rate  # 배치 간격
        
        sent_count = 0
        message_index = 0
        tasks = []
        
        logger.info(f"고성능 배치 전송 시작: 목표 {target_rate} msg/s, 배치 크기: {batch_size}, 배치 간격: {batch_interval:.3f}초")
        
        while time.time() < end_time:
            # 배치 메시지 준비
            batch_messages = []
            for _ in range(batch_size):
                if message_index >= len(messages):
                    message_index = 0
                batch_messages.append(messages[message_index])
                message_index += 1
            
            # 배치 전송 태스크 생성
            task = asyncio.create_task(
                self._send_batch_with_timing(batch_messages, start_time)
            )
            tasks.append(task)
            sent_count += len(batch_messages)
            
            # 배치 간격에 맞춰 대기
            next_batch_time = start_time + (sent_count / target_rate)
            sleep_time = next_batch_time - time.time()
            
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
            else:
                # 지연이 발생한 경우 즉시 다음 배치 전송
                await asyncio.sleep(0.001)  # 최소 대기
        
        # 남은 태스크 완료 대기
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        
        # 성능 메트릭 계산
        duration = time.time() - start_time
        metrics = self._calculate_metrics(duration)
        
        logger.info(f"고성능 메시지 전송 완료: {metrics.total_messages}개 메시지, {metrics.messages_per_second:.2f} msg/s")
        
        return metrics
    
    async def send_messages_with_burst(
        self, 
        messages: List[str], 
        burst_size: int = 1000,
        burst_interval: float = 1.0
    ) -> PerformanceMetrics:
        """버스트 방식 메시지 전송"""
        
        if not self.is_running:
            await self.start()
        
        start_time = time.time()
        total_sent = 0
        
        logger.info(f"버스트 메시지 전송 시작: {burst_size}개씩 {burst_interval}초 간격")
        
        while True:
            burst_start = time.time()
            
            # 버스트 전송
            tasks = []
            for i in range(burst_size):
                message = messages[i % len(messages)]
                task = asyncio.create_task(
                    self._send_single_with_metrics(message)
                )
                tasks.append(task)
            
            # 버스트 완료 대기
            await asyncio.gather(*tasks, return_exceptions=True)
            total_sent += burst_size
            
            burst_duration = time.time() - burst_start
            logger.info(f"버스트 완료: {burst_size}개 메시지, {burst_duration:.3f}초 소요")
            
            # 다음 버스트까지 대기
            if burst_duration < burst_interval:
                await asyncio.sleep(burst_interval - burst_duration)
        
        # 성능 메트릭 계산
        duration = time.time() - start_time
        metrics = self._calculate_metrics(duration)
        
        return metrics
    
    async def _worker(self, worker_name: str):
        """메시지 전송 워커"""
        logger.info(f"{worker_name} 워커 시작")
        
        while self.is_running:
            try:
                # 큐에서 메시지 배치 가져오기
                batch = await asyncio.wait_for(
                    self.message_queue.get(), 
                    timeout=1.0
                )
                
                # 배치 전송
                await self._send_batch_with_metrics(batch.messages)
                
                # 큐 작업 완료 표시
                self.message_queue.task_done()
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"{worker_name} 워커 오류: {e}")
        
        logger.info(f"{worker_name} 워커 종료")
    
    async def _send_batch_with_metrics(self, messages: List[str]):
        """메트릭과 함께 배치 전송"""
        async with self.semaphore:
            for message in messages:
                await self._send_single_with_metrics(message)
    
    async def _send_batch_with_timing(self, messages: List[str], start_time: float):
        """타이밍 메트릭과 함께 배치 전송"""
        batch_start = time.time()
        
        try:
            # SignalR 클라이언트의 배치 전송 사용
            result = await self.signalr_client.send_messages_batch(messages)
            
            batch_latency = (time.time() - batch_start) * 1000  # 밀리초
            
            if result.get("success"):
                # 성공 메트릭 업데이트
                successful = result.get("successful", len(messages))
                failed = result.get("failed", 0)
                
                self.metrics["successful"] += successful
                self.metrics["failed"] += failed
                self.metrics["total_sent"] += len(messages)
                
                # 평균 지연 시간 계산 (배치 전체 시간을 개별 메시지로 분배)
                avg_latency = batch_latency / len(messages)
                for _ in range(len(messages)):
                    self.metrics["latencies"].append(avg_latency)
                    
                logger.debug(f"배치 전송 성공: {len(messages)}개 메시지, {batch_latency:.1f}ms")
            else:
                # 실패 처리
                self.metrics["failed"] += len(messages)
                self.metrics["total_sent"] += len(messages)
                logger.error(f"배치 전송 실패: {result.get('message', 'Unknown error')}")
                
        except Exception as e:
            # 예외 처리
            self.metrics["failed"] += len(messages)
            self.metrics["total_sent"] += len(messages)
            logger.error(f"배치 전송 예외: {e}")
    
    async def _send_with_semaphore(self, semaphore: asyncio.Semaphore, message: str):
        """세마포어를 사용한 병렬 메시지 전송"""
        async with semaphore:
            await self._send_single_with_metrics(message)
    
    async def _send_single_with_metrics(self, message: str):
        """메트릭과 함께 단일 메시지 전송"""
        start_time = time.time()
        
        try:
            await self.signalr_client.send_message(message)
            
            # 성공 메트릭 업데이트
            self.metrics["successful"] += 1
            latency = (time.time() - start_time) * 1000  # 밀리초
            self.metrics["latencies"].append(latency)
            
        except Exception as e:
            # 실패 메트릭 업데이트
            self.metrics["failed"] += 1
            logger.error(f"메시지 전송 실패: {e}")
        
        finally:
            self.metrics["total_sent"] += 1
    
    def _calculate_metrics(self, duration: float) -> PerformanceMetrics:
        """성능 메트릭 계산"""
        total_messages = self.metrics["total_sent"]
        successful = self.metrics["successful"]
        failed = self.metrics["failed"]
        
        messages_per_second = total_messages / duration if duration > 0 else 0
        success_rate = (successful / total_messages * 100) if total_messages > 0 else 0
        
        # 지연시간 통계
        latencies = self.metrics["latencies"]
        average_latency_ms = statistics.mean(latencies) if latencies else 0
        
        return PerformanceMetrics(
            messages_per_second=messages_per_second,
            average_latency_ms=average_latency_ms,
            success_rate=success_rate,
            total_messages=total_messages,
            failed_messages=failed,
            duration_seconds=duration
        )
    
    def get_current_metrics(self) -> Dict[str, Any]:
        """현재 메트릭 조회"""
        current_time = time.time()
        duration = current_time - (self.metrics["start_time"] or current_time)
        
        return {
            "total_sent": self.metrics["total_sent"],
            "successful": self.metrics["successful"],
            "failed": self.metrics["failed"],
            "success_rate": (self.metrics["successful"] / max(self.metrics["total_sent"], 1)) * 100,
            "messages_per_second": self.metrics["total_sent"] / duration if duration > 0 else 0,
            "average_latency_ms": statistics.mean(self.metrics["latencies"]) if self.metrics["latencies"] else 0,
            "duration_seconds": duration,
            "is_running": self.is_running,
            "active_workers": len(self.workers)
        }
    
    def reset_metrics(self):
        """메트릭 초기화"""
        self.metrics = {
            "total_sent": 0,
            "successful": 0,
            "failed": 0,
            "latencies": [],
            "start_time": None
        }
        logger.info("성능 메트릭이 초기화되었습니다.")
