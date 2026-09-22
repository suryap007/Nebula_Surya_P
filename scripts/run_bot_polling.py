import os
import sys
import asyncio
import logging
import httpx

# Add root directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config.settings import settings
from app.db.session import SessionLocal, init_db
from app.agent.agent import SupermarketOpsAgent
from app.telegram.client import TelegramClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("telegram_polling")

async def run_polling():
    token = settings.TELEGRAM_BOT_TOKEN
    if not token or token == "MOCK_TELEGRAM_BOT_TOKEN":
        logger.error("Please set TELEGRAM_BOT_TOKEN in your .env file!")
        return

    logger.info("Initializing database...")
    init_db()

    telegram_client = TelegramClient(token)
    base_url = f"https://api.telegram.org/bot{token}"

    # Delete webhook to enable polling
    async with httpx.AsyncClient(timeout=10.0) as client:
        await client.post(f"{base_url}/deleteWebhook")
        logger.info("Cleared existing Telegram webhook to enable direct long polling.")

    logger.info(f"🤖 Bot is now live in LONG POLLING mode! Listening for Telegram messages...")

    offset = 0
    async with httpx.AsyncClient(timeout=30.0) as client:
        while True:
            try:
                resp = await client.get(f"{base_url}/getUpdates", params={"offset": offset, "timeout": 20})
                data = resp.json()

                if data.get("ok"):
                    for update in data.get("result", []):
                        offset = update["update_id"] + 1
                        message = update.get("message") or update.get("edited_message")
                        if not message:
                            continue

                        chat_id = str(message["chat"]["id"])
                        user_id = message.get("from", {}).get("id")
                        text = message.get("text", "").strip()

                        if not text:
                            continue

                        logger.info(f"Received message from chat_id={chat_id}, user_id={user_id}: '{text}'")

                        # Process message with DB session
                        db = SessionLocal()
                        try:
                            # Verification check
                            if settings.OWNER_TELEGRAM_ID and str(user_id) != str(settings.OWNER_TELEGRAM_ID):
                                logger.warning(f"Unauthorized Telegram ID {user_id} (Expected {settings.OWNER_TELEGRAM_ID}). Replying with authorization warning.")
                                await telegram_client.send_message(
                                    chat_id=chat_id,
                                    text=f"⛔ **Unauthorized**: Your Telegram User ID ({user_id}) does not match `OWNER_TELEGRAM_ID` ({settings.OWNER_TELEGRAM_ID}) in `.env`.\n\nPlease update `OWNER_TELEGRAM_ID={user_id}` in `.env`!"
                                )
                                continue

                            agent = SupermarketOpsAgent(db)
                            result = agent.process_message(
                                chat_id=chat_id,
                                owner_id=str(user_id or "owner"),
                                user_message=text
                            )

                            # Send text response
                            await telegram_client.send_message(chat_id=chat_id, text=result["text"])

                            # Send document if generated
                            if result.get("file_path"):
                                filename = os.path.basename(result["file_path"])
                                await telegram_client.send_document(
                                    chat_id=chat_id,
                                    file_path=result["file_path"],
                                    caption=f"📎 Document attached: {filename}"
                                )
                        finally:
                            db.close()

            except Exception as e:
                logger.error(f"Polling loop error: {e}")
                await asyncio.sleep(2)

if __name__ == "__main__":
    try:
        asyncio.run(run_polling())
    except KeyboardInterrupt:
        logger.info("Polling stopped.")
