#!/usr/bin/env python3
"""
Azure SignalR Service 연결 테스트 스크립트
"""
import asyncio
import logging
from signalr_client import SignalRClient
from config import Settings

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_connection():
    """Azure SignalR Service 연결 테스트"""
    
    # 설정 로드
    settings = Settings()
    
    logger.info("=" * 60)
    logger.info("Azure SignalR Service 연결 테스트")
    logger.info("=" * 60)
    
    # SignalR 클라이언트 생성
    client = SignalRClient(
        hub_url=settings.signalr_hub_url,
        connection_string=settings.signalr_connection_string,
        connection_timeout=settings.connection_timeout
    )
    
    logger.info(f"Hub URL: {settings.signalr_hub_url}")
    logger.info(f"Endpoint: {client.endpoint}")
    logger.info(f"Hub Name: {client.hub_name}")
    
    # 연결 테스트
    logger.info("\n[1단계] 연결 테스트 시작...")
    connected = await client.connect()
    
    if connected:
        logger.info("✅ 연결 성공!")
    else:
        logger.error("❌ 연결 실패!")
        return
    
    # 메시지 전송 테스트 (브로드캐스트)
    logger.info("\n[2단계] 메시지 전송 테스트 (브로드캐스트)...")
    result = await client.send_message("테스트 메시지입니다!", method="ReceiveMessage")
    
    if result.get("success"):
        logger.info(f"✅ 메시지 전송 성공! 상태 코드: {result.get('status_code')}")
    else:
        logger.error(f"❌ 메시지 전송 실패: {result.get('message')}")
    
    # 특정 사용자에게 메시지 전송 테스트
    logger.info("\n[3단계] 특정 사용자에게 메시지 전송 테스트...")
    test_user_id = "test-user-123"
    result = await client.send_to_user(
        user_id=test_user_id,
        message="사용자 전용 메시지입니다!",
        method="ReceiveMessage"
    )
    
    if result.get("success"):
        logger.info(f"✅ 사용자({test_user_id}) 메시지 전송 성공!")
    else:
        logger.error(f"❌ 사용자 메시지 전송 실패: {result.get('message')}")
    
    # 그룹에 메시지 전송 테스트
    logger.info("\n[4단계] 그룹에 메시지 전송 테스트...")
    test_group = "test-group"
    result = await client.send_to_group(
        group=test_group,
        message="그룹 전용 메시지입니다!",
        method="ReceiveMessage"
    )
    
    if result.get("success"):
        logger.info(f"✅ 그룹({test_group}) 메시지 전송 성공!")
    else:
        logger.error(f"❌ 그룹 메시지 전송 실패: {result.get('message')}")
    
    # 그룹 관리 테스트
    logger.info("\n[5단계] 그룹 관리 테스트...")
    
    # 사용자를 그룹에 추가
    result = await client.add_user_to_group(test_user_id, test_group)
    if result.get("success"):
        logger.info(f"✅ 사용자를 그룹에 추가 성공!")
    else:
        logger.error(f"❌ 사용자를 그룹에 추가 실패: {result.get('message')}")
    
    # 사용자를 그룹에서 제거
    result = await client.remove_user_from_group(test_user_id, test_group)
    if result.get("success"):
        logger.info(f"✅ 사용자를 그룹에서 제거 성공!")
    else:
        logger.error(f"❌ 사용자를 그룹에서 제거 실패: {result.get('message')}")
    
    # 연결 해제
    logger.info("\n[6단계] 연결 해제...")
    await client.disconnect()
    logger.info("✅ 연결 해제 완료!")
    
    logger.info("\n" + "=" * 60)
    logger.info("테스트 완료!")
    logger.info("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_connection())

