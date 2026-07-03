"""
Angel One SmartAPI Client
=========================
Handles session creation, TOTP generation, and exposes the
SmartConnect object for router usage.
"""

from SmartApi import SmartConnect
import pyotp
from loguru import logger

from app.config import settings

class AngelClient:
    def __init__(self):
        self.smart_conn = SmartConnect(api_key=settings.angel_api_key)
        self.session = None

    def connect(self):
        try:
            totp = pyotp.TOTP(settings.angel_totp_secret).now()
            self.session = self.smart_conn.generateSession(
                settings.angel_client_id,
                settings.angel_password,
                totp
            )
            if self.session and self.session.get('status'):
                logger.info("Successfully connected to Angel One SmartAPI")
            else:
                logger.error(f"Failed to connect to Angel One: {self.session.get('message') if self.session else 'Unknown error'}")
        except Exception as e:
            logger.error(f"Exception during Angel One connection: {e}")

    def get_ltp(self, exchange: str, tradingsymbol: str, symboltoken: str):
        return self.smart_conn.ltpData(exchange, tradingsymbol, symboltoken)

    def get_historical(self, params: dict):
        return self.smart_conn.getCandleData(params)

# Singleton instance
angel_client = AngelClient()
