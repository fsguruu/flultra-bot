import os
import logging
import asyncio
from aiogram import types
from services.core.cobalt_engine import fetch_media_from_cobalt
from services.core.ytdlp_engine import sync_download_video, get_media_caption
from services.utils_service import format_caption, is_fake_file, download_temp_file
from services.telegram_sender import send_universal_media
from messages import msgs

logger = logging.getLogger(__name__)


async def process_twitter(url: str, message: types.Message, wait_msg: types.Message):
    """
    Twitter/X
    1 — Cobalt (video/gif/one image + picker for carousel).
    2 — yt-dlp as fallback.
    """
    video_path = None
    cover_donor_path = None

    try:
        # ===============================================================
        # Уровень 1: Cobalt
        # ===============================================================
        cobalt_data = await fetch_media_from_cobalt(url)
        await wait_msg.edit_text(msgs.DOWNLOADING.format(tag="X"))
        if cobalt_data:
            original_caption = await get_media_caption(url)
            caption = format_caption(url, original_caption)

            media_data = {"caption": caption}

            # === Кейс 1: Carousel ===
            if cobalt_data.get("picker"):
                media_data["type"] = "carousel"
                picker = cobalt_data["picker"]
                media_data["carousel_items"] = [
                    {"type": item.get("type", "photo"), "url": item["url"]} for item in picker
                ]

                if picker:
                    cover_donor_path = await download_temp_file(picker[0]["url"])
                    media_data["avatar_path"] = cover_donor_path

            # === Кейс 2: Video, GIF or a single photo ===
            elif cobalt_data.get("video_url"):
                media_data["type"] = "video"
                video_path = await download_temp_file(cobalt_data["video_url"])
                media_data["video_path"] = video_path if not is_fake_file(video_path) else None

            await send_universal_media(message, wait_msg, media_data)
            return

        # ===============================================================
        # Уровень 2: yt-dlp (fallback)
        # ===============================================================
        await wait_msg.edit_text(msgs.DOWNLOADING_SECOND.format(tag="X"))
        video_path = await asyncio.to_thread(sync_download_video, url)

        if video_path and not is_fake_file(video_path):
            original_caption = await get_media_caption(url)

            media_data = {
                "type": "video",
                "video_path": video_path,
                "caption": format_caption(url, original_caption),
            }

            await send_universal_media(message, wait_msg, media_data)
            return

        await wait_msg.edit_text(msgs.TW_DOWNLOAD_FAILED)

    finally:
        files_to_clean = [video_path, cover_donor_path]
        for file in files_to_clean:
            if file and os.path.exists(file):
                try:
                    os.remove(file)
                except Exception:
                    pass