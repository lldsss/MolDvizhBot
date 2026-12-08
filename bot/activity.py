"""Record handled Telegram interactions without creating player profiles."""

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Message

from database.activity import record_interaction


class TrackActivity(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        chat = data.get("event_chat")
        if user and not user.is_bot and not (
            isinstance(event, Message) and event.sender_chat
        ):
            group_id = None
            if chat and chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
                group_id = chat.id
            await record_interaction(user.id, group_id)
        return await handler(event, data)
