"""Single AsyncTeleBot instance for the app."""
import io

from telebot.async_telebot import AsyncTeleBot
from telebot.asyncio_helper import ApiTelegramException

from core.config import token_for_bot
from utils.premium_emojis import strip_custom_emoji_html

bot = AsyncTeleBot(token_for_bot(), parse_mode="HTML")


def _rewind_upload(media_or_photo):
    """Multipart can drain BytesIO; rewind before retry so Telegram doesn't get 0 bytes."""
    m = getattr(media_or_photo, "media", media_or_photo)
    if isinstance(m, io.BytesIO) or hasattr(m, "seek"):
        try:
            m.seek(0)
        except Exception:
            pass


def _entity_text_invalid(exc: BaseException) -> bool:
    if isinstance(exc, ApiTelegramException):
        d = (exc.description or "").upper()
        return "ENTITY_TEXT_INVALID" in d
    return "entity_text_invalid" in str(exc).lower()


def _patch_send_fallbacks() -> None:
    """Retry send/edit once with <tg-emoji> stripped if Telegram rejects custom emoji HTML."""

    cls = AsyncTeleBot
    _send = cls.send_message
    _edit = cls.edit_message_text
    _doc = cls.send_document
    _photo = cls.send_photo
    _edit_media = cls.edit_message_media

    async def send_message(self, chat_id, text, **kwargs):
        if isinstance(text, str) and "<tg-emoji" in text.lower():
            try:
                return await _send(self, chat_id, text, **kwargs)
            except Exception as e:
                if _entity_text_invalid(e):
                    return await _send(
                        self, chat_id, strip_custom_emoji_html(text), **kwargs
                    )
                raise
        return await _send(self, chat_id, text, **kwargs)

    async def edit_message_text(self, text, *args, **kwargs):
        if isinstance(text, str) and "<tg-emoji" in text.lower():
            try:
                return await _edit(self, text, *args, **kwargs)
            except Exception as e:
                if _entity_text_invalid(e):
                    return await _edit(
                        self, strip_custom_emoji_html(text), *args, **kwargs
                    )
                raise
        return await _edit(self, text, *args, **kwargs)

    async def send_document(
        self, chat_id, document, reply_to_message_id=None, caption=None, **kwargs
    ):
        cap = caption if caption is not None else kwargs.get("caption")
        if isinstance(cap, str) and "<tg-emoji" in cap.lower():
            try:
                return await _doc(
                    self,
                    chat_id,
                    document,
                    reply_to_message_id=reply_to_message_id,
                    caption=caption,
                    **kwargs,
                )
            except Exception as e:
                if _entity_text_invalid(e):
                    new_cap = strip_custom_emoji_html(cap)
                    return await _doc(
                        self,
                        chat_id,
                        document,
                        reply_to_message_id=reply_to_message_id,
                        caption=new_cap,
                        **kwargs,
                    )
                raise
        return await _doc(
            self,
            chat_id,
            document,
            reply_to_message_id=reply_to_message_id,
            caption=caption,
            **kwargs,
        )

    async def send_photo(self, chat_id, photo, caption=None, **kwargs):
        cap = caption if caption is not None else kwargs.get("caption")
        if isinstance(cap, str) and "<tg-emoji" in cap.lower():
            try:
                return await _photo(self, chat_id, photo, caption=caption, **kwargs)
            except Exception as e:
                if _entity_text_invalid(e):
                    _rewind_upload(photo)
                    kw = {k: v for k, v in kwargs.items() if k != "caption"}
                    return await _photo(
                        self, chat_id, photo,
                        caption=strip_custom_emoji_html(cap), **kw
                    )
                raise
        return await _photo(self, chat_id, photo, caption=caption, **kwargs)

    async def edit_message_media(self, media, chat_id=None, message_id=None, **kwargs):
        cap = getattr(media, "caption", None) if media else None
        if isinstance(cap, str) and "<tg-emoji" in cap.lower():
            try:
                return await _edit_media(self, media, chat_id, message_id, **kwargs)
            except Exception as e:
                if _entity_text_invalid(e) and hasattr(media, "caption"):
                    media.caption = strip_custom_emoji_html(cap)
                    _rewind_upload(media)
                    return await _edit_media(self, media, chat_id, message_id, **kwargs)
                raise
        return await _edit_media(self, media, chat_id, message_id, **kwargs)

    bot.send_message = send_message.__get__(bot, cls)
    bot.edit_message_text = edit_message_text.__get__(bot, cls)
    bot.send_document = send_document.__get__(bot, cls)
    bot.send_photo = send_photo.__get__(bot, cls)
    bot.edit_message_media = edit_message_media.__get__(bot, cls)


_patch_send_fallbacks()
