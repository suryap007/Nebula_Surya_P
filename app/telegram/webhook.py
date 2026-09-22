import logging
from typing import Dict, Any
from fastapi import APIRouter, Request, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.session import get_db
from app.agent.agent import SupermarketOpsAgent
from app.telegram.client import TelegramClient

logger = logging.getLogger(__name__)
router = APIRouter()
telegram_client = TelegramClient()

@router.post("/telegram/webhook")
async def telegram_webhook(request: Request, db: Session = Depends(get_db)):
    """Handles incoming Telegram webhook updates."""
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    message = data.get("message") or data.get("edited_message")
    if not message:
        return {"status": "ignored", "reason": "No message object"}

    chat_id = str(message.get("chat", {}).get("id"))
    from_user = message.get("from", {})
    user_id = from_user.get("id")
    text = message.get("text", "").strip()

    if not text:
        return {"status": "ignored", "reason": "Empty text"}

    # Authorization Check
    if settings.OWNER_TELEGRAM_ID and str(user_id) != str(settings.OWNER_TELEGRAM_ID):
        logger.warning(f"Unauthorized access attempt from Telegram ID {user_id}")
        await telegram_client.send_message(
            chat_id=chat_id,
            text="⛔ **Unauthorized**: You are not registered as the shop owner."
        )
        return {"status": "unauthorized"}

    # Process message with Agent
    agent = SupermarketOpsAgent(db)
    result = agent.process_message(
        chat_id=chat_id,
        owner_id=str(user_id or settings.OWNER_TELEGRAM_ID or "default_owner"),
        user_message=text
    )

    # Send text response
    await telegram_client.send_message(chat_id=chat_id, text=result["text"])

    # If document generated (PDF / PPTX), send file
    if result.get("file_path"):
        import os
        filename = os.path.basename(result["file_path"])
        await telegram_client.send_document(
            chat_id=chat_id,
            file_path=result["file_path"],
            caption=f"📎 Document attached: {filename}"
        )

    return {"status": "ok"}
