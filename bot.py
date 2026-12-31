import os
import asyncio
import tempfile
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters
from youtube_transcript_api import YouTubeTranscriptApi
from deep_translator import GoogleTranslator
import edge_tts
import re

TOKEN = os.environ["BOT_TOKEN"]
VOICE = "hi-IN-SwaraNeural"
CHUNK = 4500


def video_id(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def get_text(vid):
    api = YouTubeTranscriptApi()
    parts = api.fetch(vid, languages=["en", "en-US", "en-GB"])
    return " ".join(p.text for p in parts)


def split_text(text, size):
    words = text.split()
    out, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 > size:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "यूट्यूब नॉवल का लिंक भेजिए। मैं उसे हिंदी आवाज़ में बनाकर भेजूँगा।"
    )


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    vid = video_id(update.message.text or "")
    if not vid:
        await update.message.reply_text("कृपया यूट्यूब का सही लिंक भेजिए।")
        return
    await update.message.reply_text("टेक्स्ट निकाल रहा हूँ...")
    try:
        text = await asyncio.to_thread(get_text, vid)
    except Exception:
        await update.message.reply_text("इस वीडियो का टेक्स्ट नहीं मिला।")
        return
    pieces = split_text(text, CHUNK)
    total = len(pieces)
    await update.message.reply_text(f"कुल {total} हिस्से बनेंगे। एक-एक करके आएँगे।")
    for i, piece in enumerate(pieces, 1):
        try:
            hindi = await asyncio.to_thread(
                GoogleTranslator(source="en", target="hi").translate, piece
            )
            path = os.path.join(tempfile.gettempdir(), f"part_{vid}_{i}.mp3")
            await edge_tts.Communicate(hindi, VOICE).save(path)
            with open(path, "rb") as f:
                await update.message.reply_audio(f, title=f"हिस्सा {i} / {total}")
            os.remove(path)
        except Exception:
            await update.message.reply_text(f"हिस्सा {i} में दिक़्क़त आई, आगे बढ़ रहा हूँ।")
    await update.message.reply_text("पूरा हो गया।")


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
app.run_polling()
