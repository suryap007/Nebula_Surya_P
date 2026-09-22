import os
import logging
import httpx
from typing import Optional, Dict, Any
from app.config.settings import settings

logger = logging.getLogger(__name__)

class TelegramClient:
    def __init__(self, bot_token: Optional[str] = None):
        self.bot_token = bot_token or settings.TELEGRAM_BOT_TOKEN
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    async def send_message(
        self,
        chat_id: str,
        text: str,
        parse_mode: str = "Markdown"
    ) -> Dict[str, Any]:
        """Sends a text message to Telegram chat with Markdown fallback."""
        if self.bot_token.startswith("MOCK_"):
            logger.info(f"[MOCK TELEGRAM] Sending message to {chat_id}: {text}")
            return {"ok": True, "result": {"text": text}, "mock": True}

        url = f"{self.base_url}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp = await client.post(url, json=payload)
                data = resp.json()
                if not data.get("ok") and "can't parse entities" in data.get("description", "").lower():
                    # Retry without parse_mode if Markdown parsing failed
                    payload.pop("parse_mode", None)
                    resp_retry = await client.post(url, json=payload)
                    return resp_retry.json()
                return data
            except Exception as e:
                logger.error(f"Failed to send Telegram message: {e}")
                return {"ok": False, "error": str(e)}

    async def send_document(
        self,
        chat_id: str,
        file_path: str,
        caption: Optional[str] = None
    ) -> Dict[str, Any]:
        """Sends a document (PDF / PPTX file) to Telegram chat."""
        if not os.path.exists(file_path):
            logger.error(f"Document file not found: {file_path}")
            return {"ok": False, "error": "File not found"}

        if self.bot_token.startswith("MOCK_"):
            logger.info(f"[MOCK TELEGRAM] Sending document {file_path} to {chat_id}")
            return {"ok": True, "result": {"file_path": file_path}, "mock": True}

        url = f"{self.base_url}/sendDocument"
        filename = os.path.basename(file_path)

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                with open(file_path, "rb") as f:
                    files = {"document": (filename, f)}
                    data = {"chat_id": chat_id}
                    if caption:
                        data["caption"] = caption
                        data["parse_mode"] = "Markdown"

                    resp = await client.post(url, data=data, files=files)
                    return resp.json()
            except Exception as e:
                logger.error(f"Failed to send Telegram document: {e}")
                return {"ok": False, "error": str(e)}

    async def set_webhook(self, webhook_url: str) -> Dict[str, Any]:
        if self.bot_token.startswith("MOCK_"):
            logger.info(f"[MOCK TELEGRAM] Setting webhook to {webhook_url}")
            return {"ok": True, "result": True, "mock": True}

        url = f"{self.base_url}/setWebhook"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json={"url": webhook_url})
            return resp.json()
