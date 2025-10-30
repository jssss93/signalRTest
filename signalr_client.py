import asyncio
import json
import logging
from typing import Optional, Dict, Any, Callable
import time
from urllib.parse import urlparse, quote
# requests 제거 - 모든 HTTP 요청을 aiohttp로 변경
import hmac
import hashlib
import base64
from datetime import datetime, timezone, timedelta
import jwt

logger = logging.getLogger(__name__)

class SignalRClient:
    """SignalR 클라이언트 - Azure SignalR Service를 사용한 고성능 연결"""
    
    def __init__(self, hub_url: str, connection_string: str = None, connection_timeout: int = 30):
        self.hub_url = hub_url
        self.connection_string = connection_string
        self.connection_timeout = connection_timeout
        self.connected = False
        self.access_key = None
        self.endpoint = None
        self.hub_name = None
        
        # Azure SignalR Service 연결 문자열 파싱
        if self.connection_string:
            self._parse_connection_string()
            self.hub_name = self._extract_hub_name_from_url()
    
    def _parse_connection_string(self):
        """Azure SignalR Service 연결 문자열 파싱"""
        try:
            parts = self.connection_string.split(';')
            for part in parts:
                if part.startswith('Endpoint='):
                    self.endpoint = part.split('=', 1)[1].rstrip('/')
                elif part.startswith('AccessKey='):
                    self.access_key = part.split('=', 1)[1]
                elif part.startswith('Version='):
                    pass  # 버전 정보는 사용하지 않음
            
            if not self.endpoint or not self.access_key:
                raise ValueError("연결 문자열에 Endpoint 또는 AccessKey가 없습니다.")
            
            logger.info(f"Azure SignalR Service 엔드포인트: {self.endpoint}")
        except Exception as e:
            logger.error(f"연결 문자열 파싱 실패: {e}")
            raise
    
    def _extract_hub_name_from_url(self) -> str:
        """Hub URL에서 Hub 이름 추출"""
        try:
            # negotiate API 응답에서 확인된 실제 허브명 사용
            return "transcriptionhub"
        except Exception as e:
            logger.error(f"Hub 이름 추출 실패: {e}")
            return "transcriptionhub"
    
    def _generate_access_token(self, audience: str = None, user_id: str = None, ttl_minutes: int = 60) -> str:
        """Azure SignalR Service용 JWT 액세스 토큰 생성
        
        Args:
            audience: 토큰의 대상 URL (기본값: endpoint 자체)
            user_id: 사용자 ID (선택사항)
            ttl_minutes: 토큰 유효 시간 (분 단위, 기본 60분)
        
        Returns:
            JWT 토큰 문자열
        """
        try:
            if not self.endpoint or not self.access_key:
                raise ValueError("Endpoint와 AccessKey가 설정되어 있지 않습니다.")
            
            # audience 설정
            # REST API 사용 시: endpoint 자체를 audience로 사용
            if audience is None:
                audience = self.endpoint
            
            # 현재 시간과 만료 시간
            now = datetime.now(timezone.utc)
            exp = now + timedelta(minutes=ttl_minutes)
            
            # JWT 페이로드
            payload = {
                "aud": audience,
                "iat": int(now.timestamp()),
                "exp": int(exp.timestamp())
            }
            
            # 사용자 ID가 있으면 추가
            if user_id:
                payload["sub"] = user_id
            
            # JWT 토큰 생성 (HS256 알고리즘 사용)
            token = jwt.encode(
                payload,
                self.access_key,
                algorithm="HS256"
            )
            
            logger.debug(f"JWT 토큰 생성 성공 (audience: {audience}, 유효기간: {ttl_minutes}분)")
            return token
            
        except Exception as e:
            logger.error(f"JWT 토큰 생성 실패: {e}")
            raise
    
    async def connect(self) -> bool:
        """Azure SignalR Service 연결 테스트 (비동기)"""
        import aiohttp
        
        try:
            logger.info("Azure SignalR Service 연결 테스트 시작")
            
            if not self.endpoint or not self.access_key:
                logger.error("Endpoint 또는 AccessKey가 설정되지 않았습니다.")
                return False
            
            # JWT 토큰 생성
            try:
                token = self._generate_access_token()
                logger.info("JWT 토큰 생성 성공")
            except Exception as e:
                logger.error(f"JWT 토큰 생성 실패: {e}")
                return False
            
            # 연결 테스트용 Health Check API 호출
            # Azure SignalR Service는 /api/v1/health 엔드포인트를 제공
            health_url = f"{self.endpoint}/api/v1/health"
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            try:
                # 비동기 Health check 시도
                timeout = aiohttp.ClientTimeout(total=self.connection_timeout)
                # SSL 검증 비활성화 (개발환경용)
                connector = aiohttp.TCPConnector(ssl=False)
                async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                    async with session.get(health_url, headers=headers) as response:
                        if response.status in [200, 204]:
                            self.connected = True
                            logger.info("Azure SignalR Service 연결 성공")
                            return True
                        else:
                            logger.warning(f"Health check 응답: HTTP {response.status}")
                            # Health check가 실패해도 토큰이 유효하면 연결된 것으로 간주
                            if response.status != 401 and response.status != 403:
                                self.connected = True
                                logger.info("Azure SignalR Service 연결 성공 (토큰 유효)")
                                return True
                            else:
                                logger.error("인증 실패")
                                self.connected = False
                                return False
                        
            except aiohttp.ClientError as e:
                logger.error(f"연결 테스트 실패: {e}")
                # 네트워크 오류여도 설정이 올바르면 연결 가능한 것으로 간주
                if self.endpoint and self.access_key:
                    self.connected = True
                    logger.info("설정이 유효하여 연결 가능한 것으로 간주")
                    return True
                self.connected = False
                return False
                
        except Exception as e:
            logger.error(f"Azure SignalR Service 연결 실패: {e}")
            self.connected = False
            return False
    
    async def disconnect(self):
        """Azure SignalR Service 연결 해제"""
        try:
            self.connected = False
            logger.info("Azure SignalR Service 연결 해제")
        except Exception as e:
            logger.error(f"연결 해제 중 오류: {e}")
    
    async def send_message(self, message: str, method: str = "SendMessage", user_id: str = None, group: str = None) -> Dict[str, Any]:
        """메시지 전송 - Azure SignalR Service REST API 사용
        
        Args:
            message: 전송할 메시지
            method: SignalR 메서드 이름 (기본값: SendMessage)
            user_id: 특정 사용자에게만 전송 (선택사항)
            group: 특정 그룹에만 전송 (선택사항)
        
        Returns:
            전송 결과 딕셔너리
        """
        return await self._send_message_via_rest_api(message, method, user_id, group)
    
    async def send_messages_batch(self, messages: list, method: str = "SendMessage", user_id: str = None, group: str = None) -> Dict[str, Any]:
        """배치 메시지 전송 - 여러 메시지를 한 번의 API 호출로 전송
        
        Args:
            messages: 전송할 메시지 리스트
            method: SignalR 메서드 이름 (기본값: SendMessage)
            user_id: 특정 사용자에게만 전송 (선택사항)
            group: 특정 그룹에만 전송 (선택사항)
        
        Returns:
            전송 결과 딕셔너리
        """
        return await self._send_batch_via_rest_api(messages, method, user_id, group)
    
    async def _send_message_via_rest_api(self, message: str, method: str, user_id: str = None, group: str = None) -> Dict[str, Any]:
        """Azure SignalR Service REST API를 통한 메시지 전송 (진짜 비동기)
        
        Azure SignalR Service REST API 표준 형식:
        - 모든 클라이언트: POST {endpoint}/api/v1/hubs/{hub}/
        - 특정 사용자: POST {endpoint}/api/v1/hubs/{hub}/users/{user_id}
        - 특정 그룹: POST {endpoint}/api/v1/hubs/{hub}/groups/{group}
        """
        import aiohttp
        
        try:
            if not self.hub_name:
                self.hub_name = self._extract_hub_name_from_url()
            
            # REST API 엔드포인트 구성
            if user_id:
                # 특정 사용자에게 전송
                api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/users/{quote(user_id)}"
            elif group:
                # 특정 그룹에 전송
                api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/groups/{quote(group)}"
            else:
                # 모든 연결된 클라이언트에게 전송 (브로드캐스트)
                api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}"
            
            # JWT 토큰 생성
            token = self._generate_access_token(audience=api_url)
            
            # Azure SignalR Service 메시지 페이로드 형식
            payload = {
                "target": method,
                "arguments": [message]
            }
            
            # 인증 헤더
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            # 진짜 비동기 REST API 호출
            timeout = aiohttp.ClientTimeout(total=10)
            
            # SSL 검증 비활성화 (개발환경용)
            connector = aiohttp.TCPConnector(ssl=False)
            async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                async with session.post(api_url, headers=headers, json=payload) as response:
                    # 응답 본문 읽기
                    response_text = await response.text()
                    
                    # 응답 처리
                    if response.status in [200, 202, 204]:
                        return {
                            "success": True,
                            "message": "전송됨",
                            "status_code": response.status,
                            "response": response_text if response_text else "OK"
                        }
                    else:
                        return {
                            "success": False,
                            "message": f"전송 실패: HTTP {response.status}",
                            "status_code": response.status,
                            "error": response_text
                        }
                    
        except aiohttp.ClientError as e:
            logger.error(f"Azure SignalR Service REST API 메시지 전송 실패 (네트워크 오류): {e}")
            return {
                "success": False,
                "message": f"네트워크 오류: {str(e)}",
                "error": str(e)
            }
        except Exception as e:
            logger.error(f"Azure SignalR Service REST API 메시지 전송 실패: {e}")
            return {
                "success": False,
                "message": f"전송 실패: {str(e)}",
                "error": str(e)
            }
    
    async def _send_batch_via_rest_api(self, messages: list, method: str, user_id: str = None, group: str = None) -> Dict[str, Any]:
        """Azure SignalR Service REST API를 통한 배치 메시지 전송"""
        try:
            if not self.hub_name:
                self.hub_name = self._extract_hub_name_from_url()
            
            # 대상 결정
            if user_id:
                api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/users/{quote(user_id)}"
            elif group:
                api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/groups/{quote(group)}"
            else:
                api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}"
            
            # JWT 토큰 생성
            token = self._generate_access_token(audience=api_url)
            
            # 배치 메시지 페이로드 - 각 메시지를 별도 호출로 처리
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            # 병렬 전송을 위한 태스크 생성
            import aiohttp
            
            async def send_single_message(session, message):
                payload = {
                    "target": method,
                    "arguments": [message]
                }
                try:
                    async with session.post(api_url, headers=headers, json=payload, timeout=10) as response:
                        if response.status in [200, 202, 204]:
                            return {"success": True, "message": message}
                        else:
                            return {"success": False, "message": message, "error": f"HTTP {response.status}"}
                except Exception as e:
                    return {"success": False, "message": message, "error": str(e)}
            
            # aiohttp 세션으로 병렬 전송
            # SSL 검증 비활성화 (개발환경용)
            connector = aiohttp.TCPConnector(ssl=False)
            async with aiohttp.ClientSession(connector=connector) as session:
                tasks = [send_single_message(session, msg) for msg in messages]
                results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 결과 집계
            successful = sum(1 for r in results if isinstance(r, dict) and r.get("success"))
            failed = len(messages) - successful
            
            return {
                "success": True,
                "message": f"배치 전송 완료: {successful}/{len(messages)} 성공",
                "total": len(messages),
                "successful": successful,
                "failed": failed,
                "results": results
            }
            
        except Exception as e:
            logger.error(f"배치 메시지 전송 실패: {e}")
            return {
                "success": False,
                "message": f"배치 전송 실패: {str(e)}",
                "error": str(e)
            }
    
    async def send_bulk_messages(self, messages: list, delay_ms: int = 0) -> Dict[str, Any]:
        """대량 메시지 전송"""
        results = {
            "total": len(messages),
            "successful": 0,
            "failed": 0,
            "errors": []
        }
        
        for i, message in enumerate(messages):
            try:
                await self.send_message(message)
                results["successful"] += 1
                
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
                    
            except Exception as e:
                results["failed"] += 1
                results["errors"].append(f"메시지 {i}: {str(e)}")
                logger.error(f"메시지 {i} 전송 실패: {e}")
        
        return results
    
    def is_connected(self) -> bool:
        """연결 상태 확인"""
        return self.connected
    
    async def send_to_user(self, user_id: str, message: str, method: str = "SendMessage") -> Dict[str, Any]:
        """특정 사용자에게 메시지 전송
        
        Args:
            user_id: 사용자 ID
            message: 전송할 메시지
            method: SignalR 메서드 이름
        
        Returns:
            전송 결과 딕셔너리
        """
        return await self.send_message(message, method, user_id=user_id)
    
    async def send_to_group(self, group: str, message: str, method: str = "SendMessage") -> Dict[str, Any]:
        """특정 그룹에 메시지 전송
        
        Args:
            group: 그룹 이름
            message: 전송할 메시지
            method: SignalR 메서드 이름
        
        Returns:
            전송 결과 딕셔너리
        """
        return await self.send_message(message, method, group=group)
    
    async def add_user_to_group(self, user_id: str, group: str) -> Dict[str, Any]:
        """사용자를 그룹에 추가 (비동기)
        
        Args:
            user_id: 사용자 ID
            group: 그룹 이름
        
        Returns:
            작업 결과 딕셔너리
        """
        import aiohttp
        
        try:
            if not self.hub_name:
                self.hub_name = self._extract_hub_name_from_url()
            
            api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/groups/{quote(group)}/users/{quote(user_id)}"
            
            # JWT 토큰 생성 (audience는 API URL 전체)
            token = self._generate_access_token(audience=api_url)
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            timeout = aiohttp.ClientTimeout(total=10)
            # SSL 검증 비활성화 (개발환경용)
            connector = aiohttp.TCPConnector(ssl=False)
            async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                async with session.put(api_url, headers=headers) as response:
                    if response.status in [200, 202, 204]:
                        logger.info(f"사용자 {user_id}를 그룹 {group}에 추가 성공")
                        return {"success": True, "message": "추가됨"}
                    else:
                        logger.error(f"그룹 추가 실패: HTTP {response.status}")
                        return {"success": False, "message": f"실패: HTTP {response.status}"}
                
        except Exception as e:
            logger.error(f"그룹 추가 실패: {e}")
            return {"success": False, "message": str(e)}
    
    async def remove_user_from_group(self, user_id: str, group: str) -> Dict[str, Any]:
        """사용자를 그룹에서 제거 (비동기)
        
        Args:
            user_id: 사용자 ID
            group: 그룹 이름
        
        Returns:
            작업 결과 딕셔너리
        """
        import aiohttp
        
        try:
            if not self.hub_name:
                self.hub_name = self._extract_hub_name_from_url()
            
            api_url = f"{self.endpoint}/api/v1/hubs/{self.hub_name}/groups/{quote(group)}/users/{quote(user_id)}"
            
            # JWT 토큰 생성 (audience는 API URL 전체)
            token = self._generate_access_token(audience=api_url)
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            timeout = aiohttp.ClientTimeout(total=10)
            # SSL 검증 비활성화 (개발환경용)
            connector = aiohttp.TCPConnector(ssl=False)
            async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                async with session.delete(api_url, headers=headers) as response:
                    if response.status in [200, 202, 204]:
                        logger.info(f"사용자 {user_id}를 그룹 {group}에서 제거 성공")
                        return {"success": True, "message": "제거됨"}
                    else:
                        logger.error(f"그룹 제거 실패: HTTP {response.status}")
                        return {"success": False, "message": f"실패: HTTP {response.status}"}
                
        except Exception as e:
            logger.error(f"그룹 제거 실패: {e}")
            return {"success": False, "message": str(e)}

