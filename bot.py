
import os
import logging
import asyncio
import aiohttp
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.utils.executor import start_webhook
from yt_dlp import YoutubeDL
from aiohttp import web

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Bot token (Hardcoded as requested)
BOT_TOKEN = '8850260949:AAFi6v3p_W7jwDyDsABZZ_q9hKXSgANsbog'

# Webhook settings
WEBHOOK_HOST = os.getenv('WEBHOOK_HOST', '')
WEBHOOK_PATH = f'/webhook/{BOT_TOKEN}'
WEBAPP_HOST = '0.0.0.0'
WEBAPP_PORT = int(os.getenv('PORT', 8080))

WEBHOOK_URL = f'{WEBHOOK_HOST}{WEBHOOK_PATH}'

# Initialize bot and dispatcher
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot)
dp.middleware.setup(LoggingMiddleware())

# Common yt-dlp options
COMMON_OPTS = {
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'ytsearch',
    'source_address': '0.0.0.0',
}

async def keep_alive():
    """Pings the webhook URL every 5 minutes to prevent the service from sleeping."""
    await asyncio.sleep(30)
    while True:
        try:
            if WEBHOOK_HOST:
                async with aiohttp.ClientSession() as session:
                    async with session.get(WEBHOOK_HOST) as response:
                        logger.info(f"Keep-alive ping sent to {WEBHOOK_HOST}, status: {response.status}")
        except Exception as e:
            logger.error(f"Keep-alive ping failed: {e}")
        await asyncio.sleep(300)

@dp.message_handler(commands=['start', 'help'])
async def send_welcome(message: types.Message):
    welcome_text = (
        "👋 سلام! به ربات پیشرفته دانلود موسیقی و ویدیو خوش آمدید.\n\n"
        "🔹 **نحوه استفاده:**\n"
        "1️⃣ اسم آهنگ یا خواننده را بفرستید (MP3 دریافت کنید).\n"
        "2️⃣ برای دانلود **ویدیو**، قبل از اسم آهنگ کلمه 'video' یا 'ویدیو' را بنویسید.\n\n"
        "🚀 این ربات برای پایداری در Render بهینه‌سازی شده است."
    )
    await message.reply(welcome_text, parse_mode='Markdown')

async def download_and_send(message, query, is_video=False):
    status_msg = await message.reply("🔍 در حال جستجو...")
    
    try:
        search_query = f"ytsearch1: {query}"
        if not is_video:
            search_query += " audio"

        ydl_opts = COMMON_OPTS.copy()
        if is_video:
            ydl_opts.update({
                'format': 'best[ext=mp4]/best',
                'outtmpl': '%(id)s.mp4',
            })
        else:
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'outtmpl': '%(id)s.mp3',
            })

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_query, download=True)
            video_info = info['entries'][0] if 'entries' in info else info
            
            file_ext = 'mp4' if is_video else 'mp3'
            file_path = f"{video_info['id']}.{file_ext}"
            title = video_info.get('title', 'Unknown')

            await status_msg.edit_text("✅ فایل آماده شد! در حال ارسال...")

            if os.path.exists(file_path):
                with open(file_path, 'rb') as f:
                    if is_video:
                        await bot.send_video(message.chat.id, f, caption=f"🎬 {title}")
                    else:
                        await bot.send_audio(message.chat.id, f, caption=f"🎵 {title}")
                os.remove(file_path)
            else:
                await status_msg.edit_text("❌ خطا در دانلود فایل.")

    except Exception as e:
        logger.error(f"Error: {e}")
        await status_msg.edit_text("❌ متاسفانه مشکلی پیش آمد.")

@dp.message_handler(content_types=['text'])
async def handle_text(message: types.Message):
    text = message.text.lower()
    is_video = False
    query = text

    if text.startswith(('video', 'ویدیو')):
        is_video = True
        query = text.replace('video', '').replace('ویدیو', '').strip()
    
    if not query:
        return

    await download_and_send(message, query, is_video)

@dp.message_handler(content_types=['voice'])
async def handle_voice(message: types.Message):
    await message.reply("🎙 لطفاً نام آهنگ را تایپ کنید.")

async def on_startup(dispatcher):
    if WEBHOOK_HOST:
        await bot.set_webhook(WEBHOOK_URL)
        logger.info(f'Webhook set to {WEBHOOK_URL}')
    else:
        logger.warning('WEBHOOK_HOST not set! Bot might not receive messages.')
    asyncio.create_task(keep_alive())

async def on_shutdown(dispatcher):
    await bot.delete_webhook()

# Health check handler for Render
async def handle_root(request):
    return web.Response(text="Bot is alive!")

if __name__ == '__main__':
    # We use start_webhook which is the standard way in aiogram
    start_webhook(
        dispatcher=dp,
        webhook_path=WEBHOOK_PATH,
        on_startup=on_startup,
        on_shutdown=on_shutdown,
        skip_updates=True,
        host=WEBAPP_HOST,
        port=WEBAPP_PORT,
    )
