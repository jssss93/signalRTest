from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    """애플리케이션 설정"""
    
    # SignalR Hub 설정
    signalr_hub_url: str = "https://ict-dev-kttranslator-signalr-kc.service.signalr.net/hub"
    signalr_connection_string: str = "Endpoint=https://ict-dev-kttranslator-signalr-kc.service.signalr.net;AccessKey=DifgDL0HL8clVEiGe6heRZzXOcVvanatR6f2s0Kex27cv9e4H5nAJQQJ99BIACNns7RXJ3w3AAAAASRSgU3o;Version=1.0;"
    signalr_secret_key: str = "DifgDL0HL8clVEiGe6heRZzXOcVvanatR6f2s0Kex27cv9e4H5nAJQQJ99BIACNns7RXJ3w3AAAAASRSgU3o"
    
    # 서버 설정
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    server_workers: int = 1
    
    # 연결 설정
    connection_timeout: int = 30
    max_retry_attempts: int = 3
    retry_delay: int = 5
    
    # 성능 설정
    max_concurrent_messages: int = 2000  # 동시 처리 증가
    message_batch_size: int = 200        # 배치 크기 증가
    default_delay_ms: int = 10
    
    # 로깅 설정
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # 환경 변수에서 설정 로드
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        
        # 환경 변수 매핑
        fields = {
            "signalr_hub_url": {"env": "SIGNALR_HUB_URL"},
            "signalr_secret_key": {"env": "SIGNALR_SECRET_KEY"},
            "server_host": {"env": "SERVER_HOST"},
            "server_port": {"env": "SERVER_PORT"},
            "connection_timeout": {"env": "CONNECTION_TIMEOUT"},
            "log_level": {"env": "LOG_LEVEL"}
        }
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        # 기본값 설정
        if not self.signalr_hub_url:
            self.signalr_hub_url = "http://localhost:5000/hub"
        
        if not self.signalr_secret_key:
            self.signalr_secret_key = "default-secret-key"
    
    def get_websocket_url(self) -> str:
        """WebSocket URL 생성"""
        if self.signalr_hub_url.startswith("https"):
            return self.signalr_hub_url.replace("https://", "wss://")
        elif self.signalr_hub_url.startswith("http"):
            return self.signalr_hub_url.replace("http://", "ws://")
        else:
            return f"ws://{self.signalr_hub_url}"
    
    def is_production(self) -> bool:
        """프로덕션 환경 여부 확인"""
        return os.getenv("ENVIRONMENT", "development").lower() == "production"
    
    def get_cors_origins(self) -> list:
        """CORS 허용 오리진 목록"""
        if self.is_production():
            return ["https://yourdomain.com"]  # 프로덕션 도메인
        else:
            return ["*"]  # 개발 환경에서는 모든 오리진 허용
