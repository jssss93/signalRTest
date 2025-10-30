from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import asyncio
import uvicorn
from typing import List, Optional
import time
import logging
from datetime import datetime
import os
from dotenv import load_dotenv

from signalr_client import SignalRClient
from config import Settings
from high_performance_sender import HighPerformanceMessageSender

# 환경 변수 로드
load_dotenv()

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# FastAPI 앱 생성
app = FastAPI(
    title="SignalR High Performance Server",
    description="초당 100번 이상의 메시지를 SignalR로 전송하는 고성능 서버",
    version="1.0.0"
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 정적 파일 제공
app.mount("/static", StaticFiles(directory="static"), name="static")

# 설정 로드
settings = Settings()

# SignalR 클라이언트 인스턴스
signalr_client: Optional[SignalRClient] = None

# 고성능 메시지 전송기
performance_sender: Optional[HighPerformanceMessageSender] = None

# 메시지 전송 통계
message_stats = {
    "total_sent": 0,
    "successful": 0,
    "failed": 0,
    "start_time": None,
    "current_rate": 0
}

class MessageRequest(BaseModel):
    message: str
    count: int = 1
    delay_ms: int = 10  # 메시지 간 지연 시간 (밀리초)

class BulkMessageRequest(BaseModel):
    messages: List[str]
    delay_ms: int = 10

class PerformanceRequest(BaseModel):
    target_rate: int = 100  # 초당 목표 메시지 수
    duration_seconds: int = 60  # 테스트 지속 시간

class GroupMessageRequest(BaseModel):
    group: str
    message: str

class UserMessageRequest(BaseModel):
    user_id: str
    message: str

class AddUserToGroupRequest(BaseModel):
    user_id: str
    group: str

@app.on_event("startup")
async def startup_event():
    """서버 시작 시 SignalR 클라이언트 초기화"""
    global signalr_client, performance_sender
    try:
        signalr_client = SignalRClient(
            hub_url=settings.signalr_hub_url,
            connection_string=settings.signalr_connection_string,
            connection_timeout=settings.connection_timeout
        )
        await signalr_client.connect()
        
        # 고성능 메시지 전송기 초기화
        performance_sender = HighPerformanceMessageSender(
            signalr_client=signalr_client,
            max_concurrent=settings.max_concurrent_messages,
            batch_size=settings.message_batch_size
        )
        
        logger.info("SignalR 클라이언트와 고성능 메시지 전송기가 성공적으로 초기화되었습니다.")
    except Exception as e:
        logger.error(f"SignalR 클라이언트 연결 실패: {e}")
        signalr_client = None
        performance_sender = None

@app.on_event("shutdown")
async def shutdown_event():
    """서버 종료 시 SignalR 클라이언트 정리"""
    global signalr_client, performance_sender
    
    if performance_sender:
        await performance_sender.stop()
        logger.info("고성능 메시지 전송기가 중지되었습니다.")
    
    if signalr_client:
        await signalr_client.disconnect()
        logger.info("SignalR 클라이언트 연결이 종료되었습니다.")

@app.get("/")
async def root():
    """루트 엔드포인트 - 간단한 SignalR 클라이언트 페이지 제공"""
    return FileResponse("static/simple-client.html")

@app.get("/advanced")
async def advanced_client():
    """고급 SignalR 클라이언트 페이지 제공"""
    return FileResponse("static/index.html")

@app.get("/api")
async def api_status():
    """API 상태 확인"""
    return {
        "message": "SignalR 고성능 메시지 전송 서버",
        "status": "running",
        "signalr_connected": signalr_client is not None and signalr_client.is_connected(),
        "timestamp": datetime.now().isoformat()
    }

@app.get("/health")
async def health_check():
    """헬스 체크 엔드포인트"""
    return {
        "status": "healthy",
        "signalr_status": "connected" if signalr_client and signalr_client.is_connected() else "disconnected",
        "uptime": time.time() - (message_stats["start_time"] or time.time())
    }

@app.post("/negotiate")
async def negotiate():
    """SignalR 연결을 위한 negotiate 엔드포인트"""
    if not signalr_client:
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 초기화되지 않았습니다.")
    
    try:
        # Azure SignalR Service 연결 정보 생성
        hub_url = f"{signalr_client.endpoint}/client/?hub={signalr_client.hub_name}"
        
        # 클라이언트용 액세스 토큰 생성 (1시간 유효)
        access_token = signalr_client._generate_access_token(
            audience=signalr_client.endpoint,
            ttl_minutes=60  # 1시간
        )
        
        return {
            "url": hub_url,
            "accessToken": access_token
        }
    except Exception as e:
        logger.error(f"Negotiate 실패: {e}")
        raise HTTPException(status_code=500, detail=f"연결 정보 생성 실패: {str(e)}")

@app.post("/send-message")
async def send_message(request: MessageRequest):
    """단일 메시지 전송 (브로드캐스트)"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    try:
        result = await signalr_client.send_message(request.message)
        message_stats["total_sent"] += 1
        message_stats["successful"] += 1
        
        return {
            "success": True,
            "message": "메시지가 성공적으로 전송되었습니다.",
            "result": result
        }
    except Exception as e:
        message_stats["failed"] += 1
        raise HTTPException(status_code=500, detail=f"메시지 전송 실패: {str(e)}")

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
        raise HTTPException(status_code=500, detail=f"그룹 메시지 전송 실패: {str(e)}")

@app.post("/send-to-group-receive")
async def send_to_group_receive(request: GroupMessageRequest):
    """특정 그룹에 ReceiveMessage 메서드로 메시지 전송"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    try:
        result = await signalr_client.send_to_group(request.group, request.message, method="ReceiveMessage")
        message_stats["total_sent"] += 1
        message_stats["successful"] += 1
        
        return {
            "success": True,
            "message": f"그룹 '{request.group}'에 ReceiveMessage로 메시지가 성공적으로 전송되었습니다.",
            "group": request.group,
            "result": result
        }
    except Exception as e:
        message_stats["failed"] += 1
        raise HTTPException(status_code=500, detail=f"그룹 메시지 전송 실패: {str(e)}")

@app.post("/send-to-user")
async def send_to_user(request: UserMessageRequest):
    """특정 사용자에게 메시지 전송"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    try:
        result = await signalr_client.send_to_user(request.user_id, request.message)
        message_stats["total_sent"] += 1
        message_stats["successful"] += 1
        
        return {
            "success": True,
            "message": f"사용자 '{request.user_id}'에게 메시지가 성공적으로 전송되었습니다.",
            "user_id": request.user_id,
            "result": result
        }
    except Exception as e:
        message_stats["failed"] += 1
        raise HTTPException(status_code=500, detail=f"사용자 메시지 전송 실패: {str(e)}")

@app.post("/add-user-to-group")
async def add_user_to_group(request: AddUserToGroupRequest):
    """사용자를 그룹에 추가"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    try:
        result = await signalr_client.add_user_to_group(request.user_id, request.group)
        
        return {
            "success": True,
            "message": f"사용자 '{request.user_id}'를 그룹 '{request.group}'에 추가했습니다.",
            "user_id": request.user_id,
            "group": request.group,
            "result": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"그룹 추가 실패: {str(e)}")

@app.post("/remove-user-from-group")
async def remove_user_from_group(request: AddUserToGroupRequest):
    """사용자를 그룹에서 제거"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    try:
        result = await signalr_client.remove_user_from_group(request.user_id, request.group)
        
        return {
            "success": True,
            "message": f"사용자 '{request.user_id}'를 그룹 '{request.group}'에서 제거했습니다.",
            "user_id": request.user_id,
            "group": request.group,
            "result": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"그룹 제거 실패: {str(e)}")

@app.post("/send-bulk-messages")
async def send_bulk_messages(request: BulkMessageRequest, background_tasks: BackgroundTasks):
    """대량 메시지 전송 (백그라운드 작업)"""
    if not signalr_client or not signalr_client.is_connected():
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 연결되지 않았습니다.")
    
    # 백그라운드에서 메시지 전송
    background_tasks.add_task(
        send_messages_background, 
        request.messages, 
        request.delay_ms
    )
    
    return {
        "success": True,
        "message": f"{len(request.messages)}개의 메시지 전송이 시작되었습니다.",
        "queued_count": len(request.messages)
    }

@app.post("/performance-test")
async def performance_test(request: PerformanceRequest, background_tasks: BackgroundTasks):
    """성능 테스트 - 초당 목표 메시지 수로 전송 (백그라운드)"""
    if not performance_sender:
        raise HTTPException(status_code=503, detail="고성능 메시지 전송기가 초기화되지 않았습니다.")
    
    # 통계 초기화
    performance_sender.reset_metrics()
    
    # 테스트 메시지 생성
    test_messages = [
        f"Performance test message #{i} at {datetime.now().isoformat()}"
        for i in range(1000)  # 1000개의 테스트 메시지 준비
    ]
    
    # 백그라운드에서 고성능 테스트 실행
    background_tasks.add_task(
        run_high_performance_test,
        test_messages,
        request.target_rate,
        request.duration_seconds
    )
    
    return {
        "success": True,
        "message": f"고성능 테스트가 시작되었습니다. 목표: 초당 {request.target_rate}개 메시지, 지속시간: {request.duration_seconds}초",
        "target_rate": request.target_rate,
        "duration": request.duration_seconds,
        "test_messages_count": len(test_messages)
    }

@app.post("/performance-test-sync")
async def performance_test_sync(request: PerformanceRequest):
    """성능 테스트 - 초당 목표 메시지 수로 전송 (동기, 결과 즉시 반환)"""
    if not performance_sender:
        raise HTTPException(status_code=503, detail="고성능 메시지 전송기가 초기화되지 않았습니다.")
    
    # 통계 초기화
    performance_sender.reset_metrics()
    
    # 테스트 메시지 생성
    test_messages = [
        f"Performance test message #{i} at {datetime.now().isoformat()}"
        for i in range(1000)  # 1000개의 테스트 메시지 준비
    ]
    
    logger.info(f"동기 고성능 테스트 시작: 초당 {request.target_rate}개 메시지, {request.duration_seconds}초간")
    
    try:
        # 직접 실행하고 결과를 기다림
        metrics = await performance_sender.send_messages_high_performance(
            messages=test_messages,
            target_rate=request.target_rate,
            duration_seconds=request.duration_seconds
        )
        
        logger.info(f"동기 고성능 테스트 완료: {metrics.total_messages}개 메시지, {metrics.messages_per_second:.2f} msg/s")
        
        return {
            "success": True,
            "message": "고성능 테스트 완료",
            "target_rate": request.target_rate,
            "duration": request.duration_seconds,
            "metrics": {
                "total_messages": metrics.total_messages,
                "successful": metrics.total_messages - metrics.failed_messages,
                "failed": metrics.failed_messages,
                "success_rate": metrics.success_rate,
                "messages_per_second": metrics.messages_per_second,
                "average_latency_ms": metrics.average_latency_ms,
                "duration_seconds": metrics.duration_seconds,
                "is_running": False  # 동기 실행이므로 항상 완료 상태
            }
        }
        
    except Exception as e:
        logger.error(f"동기 고성능 테스트 실행 중 오류: {e}")
        raise HTTPException(status_code=500, detail=f"테스트 실행 중 오류: {str(e)}")

@app.post("/burst-test")
async def burst_test(request: BulkMessageRequest, background_tasks: BackgroundTasks):
    """버스트 테스트 - 대량 메시지를 짧은 시간에 전송 (백그라운드)"""
    if not performance_sender:
        raise HTTPException(status_code=503, detail="고성능 메시지 전송기가 초기화되지 않았습니다.")
    
    # 통계 초기화
    performance_sender.reset_metrics()
    
    # 백그라운드에서 버스트 테스트 실행
    background_tasks.add_task(
        run_burst_test,
        request.messages,
        len(request.messages),  # 버스트 크기
        1.0  # 1초 간격
    )
    
    return {
        "success": True,
        "message": f"버스트 테스트가 시작되었습니다. {len(request.messages)}개 메시지를 버스트로 전송",
        "burst_size": len(request.messages),
        "messages": request.messages[:5]  # 처음 5개만 표시
    }

@app.post("/burst-test-sync")
async def burst_test_sync(request: BulkMessageRequest):
    """버스트 테스트 - 대량 메시지를 짧은 시간에 전송 (동기, 결과 즉시 반환)"""
    if not performance_sender:
        raise HTTPException(status_code=503, detail="고성능 메시지 전송기가 초기화되지 않았습니다.")
    
    # 통계 초기화
    performance_sender.reset_metrics()
    
    logger.info(f"동기 버스트 테스트 시작: {len(request.messages)}개 메시지")
    
    try:
        # 직접 실행하고 결과를 기다림
        metrics = await performance_sender.send_messages_with_burst(
            messages=request.messages,
            burst_size=len(request.messages),
            burst_interval=1.0
        )
        
        logger.info(f"동기 버스트 테스트 완료: {metrics.total_messages}개 메시지, {metrics.messages_per_second:.2f} msg/s")
        
        return {
            "success": True,
            "message": "버스트 테스트 완료",
            "burst_size": len(request.messages),
            "metrics": {
                "total_messages": metrics.total_messages,
                "successful": metrics.total_messages - metrics.failed_messages,
                "failed": metrics.failed_messages,
                "success_rate": metrics.success_rate,
                "messages_per_second": metrics.messages_per_second,
                "average_latency_ms": metrics.average_latency_ms,
                "duration_seconds": metrics.duration_seconds,
                "is_running": False  # 동기 실행이므로 항상 완료 상태
            }
        }
        
    except Exception as e:
        logger.error(f"동기 버스트 테스트 실행 중 오류: {e}")
        raise HTTPException(status_code=500, detail=f"테스트 실행 중 오류: {str(e)}")

@app.get("/performance-metrics")
async def get_performance_metrics():
    """고성능 메시지 전송 메트릭 조회"""
    if not performance_sender:
        raise HTTPException(status_code=503, detail="고성능 메시지 전송기가 초기화되지 않았습니다.")
    
    metrics = performance_sender.get_current_metrics()
    
    return {
        "success": True,
        "metrics": metrics,
        "timestamp": datetime.now().isoformat()
    }

@app.post("/stop-performance-test")
async def stop_performance_test():
    """고성능 테스트 중지"""
    if not performance_sender:
        raise HTTPException(status_code=503, detail="고성능 메시지 전송기가 초기화되지 않았습니다.")
    
    await performance_sender.stop()
    
    return {
        "success": True,
        "message": "고성능 테스트가 중지되었습니다."
    }

@app.post("/connect-signalr")
async def connect_signalr():
    """SignalR 연결 시도"""
    if not signalr_client:
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 초기화되지 않았습니다.")
    
    try:
        success = await signalr_client.connect()
        if success:
            return {
                "success": True,
                "message": "SignalR 연결이 성공했습니다.",
                "connected": signalr_client.is_connected()
            }
        else:
            return {
                "success": False,
                "message": "SignalR 연결에 실패했습니다.",
                "connected": signalr_client.is_connected()
            }
    except Exception as e:
        logger.error(f"SignalR 연결 중 오류: {e}")
        return {
            "success": False,
            "message": f"SignalR 연결 중 오류가 발생했습니다: {str(e)}",
            "connected": signalr_client.is_connected()
        }

@app.post("/disconnect-signalr")
async def disconnect_signalr():
    """SignalR 연결 해제"""
    if not signalr_client:
        raise HTTPException(status_code=503, detail="SignalR 클라이언트가 초기화되지 않았습니다.")
    
    try:
        await signalr_client.disconnect()
        return {
            "success": True,
            "message": "SignalR 연결이 해제되었습니다.",
            "connected": signalr_client.is_connected()
        }
    except Exception as e:
        logger.error(f"SignalR 연결 해제 중 오류: {e}")
        return {
            "success": False,
            "message": f"SignalR 연결 해제 중 오류가 발생했습니다: {str(e)}",
            "connected": signalr_client.is_connected()
        }

@app.get("/stats")
async def get_stats():
    """메시지 전송 통계 조회"""
    current_time = time.time()
    uptime = current_time - (message_stats["start_time"] or current_time)
    
    if uptime > 0:
        message_stats["current_rate"] = message_stats["total_sent"] / uptime
    
    return {
        "total_sent": message_stats["total_sent"],
        "successful": message_stats["successful"],
        "failed": message_stats["failed"],
        "success_rate": (message_stats["successful"] / max(message_stats["total_sent"], 1)) * 100,
        "current_rate_per_second": message_stats["current_rate"],
        "uptime_seconds": uptime,
        "signalr_connected": signalr_client is not None and signalr_client.is_connected()
    }

@app.post("/reset-stats")
async def reset_stats():
    """통계 초기화"""
    message_stats["total_sent"] = 0
    message_stats["successful"] = 0
    message_stats["failed"] = 0
    message_stats["start_time"] = None
    message_stats["current_rate"] = 0
    
    return {"message": "통계가 초기화되었습니다."}

async def send_messages_background(messages: List[str], delay_ms: int):
    """백그라운드에서 메시지 전송"""
    for i, message in enumerate(messages):
        try:
            await signalr_client.send_message(message)
            message_stats["total_sent"] += 1
            message_stats["successful"] += 1
            
            if i % 100 == 0:  # 100개마다 로그 출력
                logger.info(f"전송된 메시지 수: {i + 1}/{len(messages)}")
                
        except Exception as e:
            message_stats["failed"] += 1
            logger.error(f"메시지 {i} 전송 실패: {e}")
        
        # 지연 시간 적용
        if delay_ms > 0:
            await asyncio.sleep(delay_ms / 1000.0)

async def run_high_performance_test(messages: List[str], target_rate: int, duration_seconds: int):
    """고성능 테스트 실행"""
    logger.info(f"고성능 테스트 시작: 초당 {target_rate}개 메시지, {duration_seconds}초간")
    
    try:
        metrics = await performance_sender.send_messages_high_performance(
            messages=messages,
            target_rate=target_rate,
            duration_seconds=duration_seconds
        )
        
        logger.info(f"고성능 테스트 완료: {metrics.total_messages}개 메시지, {metrics.messages_per_second:.2f} msg/s")
        
    except Exception as e:
        logger.error(f"고성능 테스트 실행 중 오류: {e}")

async def run_burst_test(messages: List[str], burst_size: int, burst_interval: float):
    """버스트 테스트 실행"""
    logger.info(f"버스트 테스트 시작: {burst_size}개씩 {burst_interval}초 간격")
    
    try:
        metrics = await performance_sender.send_messages_with_burst(
            messages=messages,
            burst_size=burst_size,
            burst_interval=burst_interval
        )
        
        logger.info(f"버스트 테스트 완료: {metrics.total_messages}개 메시지, {metrics.messages_per_second:.2f} msg/s")
        
    except Exception as e:
        logger.error(f"버스트 테스트 실행 중 오류: {e}")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        workers=1,  # SignalR 연결은 단일 워커에서만 유지
        log_level="info"
    )
