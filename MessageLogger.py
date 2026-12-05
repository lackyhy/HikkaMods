# meta developer: @lackyhyyy666

import asyncio
import datetime
import io
import logging
import random
from collections import deque
from telethon import events, functions
from telethon.tl.types import Channel, Chat, User, UserStatusOffline, UserStatusOnline
from telethon.utils import get_display_name, get_peer_id
from .. import loader, utils

logger = logging.getLogger(__name__)

# Имена обработчиков, которые модуль вешает на клиент (для снятия при перезагрузке)
_HANDLER_NAMES = ("_on_delete_event", "_on_edit_event", "_on_user_update")


@loader.tds
class DeletedLoggerMod(loader.Module):
    """Перехватывает и пересылает удаленные сообщения (включая стикеры, медиа, голосовые) в заданный чат, а также логирует вход/выход пользователей из сети"""

    strings = {
        "name": "DeletedLogger",
        "chat_set": "✅ <b>Чат для логирования установлен:</b> <code>{}</code>",
        "invalid_chat": "❌ <b>Не удалось определить чат.</b> Передай ID/юзернейм чата или ответь на сообщение в нём.",
        "status": (
            "⚙️ <b>Статус DeletedLogger:</b>\n"
            "• <b>Лог-чат:</b> <code>{}</code>\n"
            "• <b>ЛС (PM):</b> {}\n"
            "• <b>Группы:</b> {}\n"
            "• <b>Свои сообщения:</b> {}\n"
            "• <b>Игнорируемых чатов:</b> <code>{}</code>\n"
            "• <b>Сообщений в кэше:</b> <code>{}</code>\n"
            "• <b>Онлайн-статусы:</b> {}\n"
            "• <b>Топик онлайна:</b> <code>{}</code>\n"
            "• <b>Отслеживаемые (онлайн):</b> {}"
        ),
        "toggle_pm": "👁 Логирование удалений в ЛС: {}",
        "toggle_group": "👥 Логирование удалений в группах: {}",
        "toggle_self": "👤 Логирование собственных сообщений: {}",
        "ignored_add": "🚫 <b>Чат/Пользователь добавлен в игнорируемые:</b> <code>{}</code>",
        "ignored_remove": "✅ <b>Чат/Пользователь удален из игнорируемых:</b> <code>{}</code>",
        "ignored_list": "🚫 <b>Список игнорируемых чатов/пользователей:</b>\n{}",
        "ignored_empty": "ℹ️ <b>Список игнорируемых чатов пуст.</b>",
        "toggle_online": "🟢 Логирование входа/выхода из сети: {}",
        "online_topic_set": "🧵 <b>Логи онлайна будут уходить в топик:</b> <code>{}</code>",
        "online_topic_reset": "🧵 <b>Топик для онлайна сброшен</b> — логи пойдут в основной чат (или будет создан новый топик, если лог-чат — форум).",
        "online_topic_created": "🧵 <b>Создан топик для онлайна:</b> <code>{}</code>",
        "online_topic_fail": "❌ <b>Не удалось создать топик.</b> Лог-чат должен быть группой с включёнными темами, а у аккаунта — право управлять темами.\n<code>{}</code>",
        "online_topic_usage": "ℹ️ <b>Использование:</b> <code>.onlinetopic</code> внутри топика, <code>.onlinetopic &lt;ID&gt;</code>, <code>.onlinetopic new [название]</code> или <code>.onlinetopic off</code>",
        "track_add": "👁 <b>Отслеживаю онлайн:</b> {}",
        "track_remove": "🙈 <b>Больше не отслеживаю онлайн:</b> {}",
        "track_list": "👁 <b>Отслеживаемые пользователи (онлайн):</b>\n{}",
        "track_empty": "ℹ️ <b>Список пуст</b> — логируется онлайн всех пользователей, чьи статусы приходят аккаунту.",
        "track_invalid": "❌ <b>Не удалось определить пользователя.</b>",
    }

    strings_ru = {
        "chat_set": "✅ <b>Чат для логирования установлен:</b> <code>{}</code>",
        "invalid_chat": "❌ <b>Не удалось определить чат.</b> Передай ID/юзернейм чата или ответь на сообщение в нём.",
        "status": (
            "⚙️ <b>Статус DeletedLogger:</b>\n"
            "• <b>Лог-чат:</b> <code>{}</code>\n"
            "• <b>ЛС (PM):</b> {}\n"
            "• <b>Группы:</b> {}\n"
            "• <b>Свои сообщения:</b> {}\n"
            "• <b>Игнорируемых чатов:</b> <code>{}</code>\n"
            "• <b>Сообщений в кэше:</b> <code>{}</code>\n"
            "• <b>Онлайн-статусы:</b> {}\n"
            "• <b>Топик онлайна:</b> <code>{}</code>\n"
            "• <b>Отслеживаемые (онлайн):</b> {}"
        ),
        "toggle_pm": "👁 Логирование удалений в ЛС: {}",
        "toggle_group": "👥 Логирование удалений в группах: {}",
        "toggle_self": "👤 Логирование собственных сообщений: {}",
        "ignored_add": "🚫 <b>Чат/Пользователь добавлен в игнорируемые:</b> <code>{}</code>",
        "ignored_remove": "✅ <b>Чат/Пользователь удален из игнорируемых:</b> <code>{}</code>",
        "ignored_list": "🚫 <b>Список игнорируемых чатов/пользователей:</b>\n{}",
        "ignored_empty": "ℹ️ <b>Список игнорируемых чатов пуст.</b>",
        "toggle_online": "🟢 Логирование входа/выхода из сети: {}",
        "online_topic_set": "🧵 <b>Логи онлайна будут уходить в топик:</b> <code>{}</code>",
        "online_topic_reset": "🧵 <b>Топик для онлайна сброшен</b> — логи пойдут в основной чат (или будет создан новый топик, если лог-чат — форум).",
        "online_topic_created": "🧵 <b>Создан топик для онлайна:</b> <code>{}</code>",
        "online_topic_fail": "❌ <b>Не удалось создать топик.</b> Лог-чат должен быть группой с включёнными темами, а у аккаунта — право управлять темами.\n<code>{}</code>",
        "online_topic_usage": "ℹ️ <b>Использование:</b> <code>.onlinetopic</code> внутри топика, <code>.onlinetopic &lt;ID&gt;</code>, <code>.onlinetopic new [название]</code> или <code>.onlinetopic off</code>",
        "track_add": "👁 <b>Отслеживаю онлайн:</b> {}",
        "track_remove": "🙈 <b>Больше не отслеживаю онлайн:</b> {}",
        "track_list": "👁 <b>Отслеживаемые пользователи (онлайн):</b>\n{}",
        "track_empty": "ℹ️ <b>Список пуст</b> — логируется онлайн всех пользователей, чьи статусы приходят аккаунту.",
        "track_invalid": "❌ <b>Не удалось определить пользователя.</b>",
    }

    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "log_chat",
                "me",
                lambda: "ID чата/канала или 'me' (Избранное), куда отправлять удаленные сообщения",
                validator=loader.validators.Union(
                    loader.validators.Integer(), loader.validators.String()
                ),
            ),
            loader.ConfigValue(
                "log_pms",
                True,
                lambda: "Логировать ли удаления в личных сообщениях",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "log_groups",
                True,
                lambda: "Логировать ли удаления в группах",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "log_self",
                True,
                lambda: "Логировать ли свои собственные сообщения (удаление и редактирование)",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "ignored_chats",
                [],
                lambda: "Список ID или usernames игнорируемых чатов/пользователей (ЛС и группы)",
                validator=loader.validators.Series(
                    validator=loader.validators.Union(
                        loader.validators.Integer(), loader.validators.String()
                    )
                )
                if hasattr(loader.validators, "Series")
                else loader.validators.Union(
                    loader.validators.List(), loader.validators.String()
                ),
            ),
            loader.ConfigValue(
                "max_cache",
                2500,
                lambda: "Количество сообщений, хранимых в кэше памяти",
                validator=loader.validators.Integer(minimum=100, maximum=10000),
            ),
            loader.ConfigValue(
                "utc_offset",
                3,
                lambda: "Часовой пояс для времени в логах (смещение от UTC в часах, 3 = МСК)",
                validator=loader.validators.Integer(minimum=-12, maximum=14),
            ),
            loader.ConfigValue(
                "log_online",
                True,
                lambda: "Логировать ли вход/выход пользователей из сети",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "online_topic",
                0,
                lambda: (
                    "ID топика в лог-чате для логов онлайна. 0 — если лог-чат форум, "
                    "топик создастся автоматически, иначе логи идут в основной чат"
                ),
                validator=loader.validators.Integer(minimum=0),
            ),
            loader.ConfigValue(
                "online_users",
                [],
                lambda: "ID пользователей, чей онлайн логировать. Пусто — логировать всех",
                validator=loader.validators.Series(
                    validator=loader.validators.Union(
                        loader.validators.Integer(), loader.validators.String()
                    )
                )
                if hasattr(loader.validators, "Series")
                else loader.validators.Union(
                    loader.validators.List(), loader.validators.String()
                ),
            ),
        )
        self._me_id = None
        self._cache = {}
        self._order = deque()
        # user_id -> {"online": bool, "since": datetime, "expires": datetime | None}
        self._online_state = {}
        self._topic_lock = asyncio.Lock()
        self._topic_create_failed = False

    async def client_ready(self, client, db):
        self.client = client
        self.db = db
        try:
            self._me_id = (await client.get_me()).id
        except Exception:
            self._me_id = None

        try:
            if hasattr(client, "list_event_handlers"):
                handlers = client.list_event_handlers()
                for handler, builder in list(handlers):
                    if getattr(handler, "__name__", "") in _HANDLER_NAMES:
                        client.remove_event_handler(handler, builder)
        except Exception:
            pass

        client.add_event_handler(self._on_delete_event, events.MessageDeleted())
        client.add_event_handler(self._on_edit_event, events.MessageEdited())
        client.add_event_handler(self._on_user_update, events.UserUpdate())

    async def on_unload(self):
        try:
            if hasattr(self, "client") and self.client and hasattr(self.client, "list_event_handlers"):
                handlers = self.client.list_event_handlers()
                for handler, builder in list(handlers):
                    if getattr(handler, "__name__", "") in _HANDLER_NAMES:
                        self.client.remove_event_handler(handler, builder)
        except Exception:
            pass

    def _get_ignored_chats(self):
        raw = self.config["ignored_chats"]
        if isinstance(raw, (list, tuple, set)):
            items = list(raw)
        elif isinstance(raw, (int, str)):
            if isinstance(raw, int):
                items = [raw]
            else:
                items = [x.strip() for x in str(raw).split(",") if x.strip()]
        else:
            items = []

        res = []
        for item in items:
            if isinstance(item, int):
                res.append(item)
            elif isinstance(item, str):
                item_str = item.strip()
                if item_str.lstrip("-").isdigit():
                    res.append(int(item_str))
                else:
                    res.append(item_str.lower().lstrip("@"))
        return res

    def _is_chat_ignored(self, chat_id, username=None):
        ignored = self._get_ignored_chats()
        if not ignored:
            return False

        if chat_id in ignored:
            return True

        if username:
            clean_user = username.lower().lstrip("@")
            if clean_user in ignored:
                return True

        return False

    def _is_log_chat(self, chat_id) -> bool:
        """Сообщения в самом лог-чате не кэшируем — иначе удаление логов логируется заново"""
        target = self._get_target_chat()
        if target in ("me", "self"):
            return bool(self._me_id) and chat_id == self._me_id
        return chat_id == target

    def _cache_put(self, key, message):
        """Кладёт сообщение в кэш с учётом лимита (обновление не двигает очередь)"""
        if key not in self._cache:
            self._order.append(key)
        self._cache[key] = message

        max_size = self.config["max_cache"]
        while len(self._order) > max_size:
            old_key = self._order.popleft()
            self._cache.pop(old_key, None)

    def _cache_pop(self, key):
        msg = self._cache.pop(key, None)
        if msg is not None:
            try:
                self._order.remove(key)
            except ValueError:
                pass
        return msg

    async def _is_own(self, msg) -> bool:
        if getattr(msg, "out", False):
            return True
        return bool(self._me_id) and getattr(msg, "sender_id", None) == self._me_id

    async def watcher(self, message):
        """Сохраняет входящие сообщения в кольцевой кэш"""
        if not hasattr(message, "id") or not hasattr(message, "chat_id") or not message.chat_id:
            return

        if self._is_log_chat(message.chat_id):
            return

        # Игнорируем чаты и пользователя из списка игнорируемых
        chat_username = None
        if hasattr(message, "chat") and getattr(message.chat, "username", None):
            chat_username = message.chat.username
        if self._is_chat_ignored(message.chat_id, chat_username):
            return

        key = (message.chat_id, message.id)
        if key not in self._cache:
            self._cache_put(key, message)

    async def _get_chat_link(self, msg):
        if msg.is_private:
            user_id = getattr(msg, "chat_id", None)
            if not user_id:
                try:
                    chat = await msg.get_chat()
                    if chat:
                        user_id = getattr(chat, "id", None)
                except Exception:
                    pass

            if not user_id:
                try:
                    sender = await msg.get_sender()
                    if sender:
                        user_id = getattr(sender, "id", None)
                except Exception:
                    pass

            if user_id:
                clean_id = str(abs(user_id))
                return f'<a href="tg://user?id={clean_id}">ЛС</a>'

            return "ЛС"

        try:
            chat = await msg.get_chat()
            title = utils.escape_html(getattr(chat, "title", str(msg.chat_id)))
            username = getattr(chat, "username", None)
            if username:
                return f'<a href="tg://resolve?domain={username}">{title}</a>'

            # Ссылки вида t.me/c/... работают только для супергрупп и каналов
            chat_id_str = str(msg.chat_id)
            if chat_id_str.startswith("-100"):
                return f'<a href="https://t.me/c/{chat_id_str[4:]}/{msg.id}">{title}</a>'
            return title
        except Exception:
            return utils.escape_html(str(msg.chat_id))

    @staticmethod
    def _clip(text: str, limit: int) -> str:
        """Обрезает сырой текст ДО экранирования, чтобы не порвать HTML-сущности"""
        text = text or ""
        return text if len(text) <= limit else text[: max(0, limit - 1)] + "…"

    async def _on_edit_event(self, event):
        """Обрабатывает редактирование сообщений Telegram API"""
        msg = getattr(event, "message", event)
        if not hasattr(msg, "id") or not hasattr(msg, "chat_id") or not msg.chat_id:
            return

        target = self._get_target_chat()
        if self._is_log_chat(msg.chat_id):
            return

        chat_username = None
        if hasattr(msg, "chat") and getattr(msg.chat, "username", None):
            chat_username = msg.chat.username
        if self._is_chat_ignored(msg.chat_id, chat_username):
            return

        if msg.is_private and not self.config["log_pms"]:
            return
        if not msg.is_private and not self.config["log_groups"]:
            return

        # Фильтрация собственных сообщений
        if not self.config["log_self"] and await self._is_own(msg):
            return

        key = (msg.chat_id, msg.id)
        old_msg = self._cache.get(key)
        # Обновляем состояние через _cache_put: раньше запись шла мимо очереди
        # и такие сообщения никогда не вытеснялись — кэш рос бесконечно
        self._cache_put(key, msg)

        if not old_msg:
            return

        old_text = getattr(old_msg, "raw_text", None) or getattr(old_msg, "text", "") or ""
        new_text = getattr(msg, "raw_text", None) or getattr(msg, "text", "") or ""

        if not old_text and getattr(old_msg, "media", None):
            old_text = "[Медиафайл]"
        if not new_text and getattr(msg, "media", None):
            new_text = "[Медиафайл]"

        if old_text == new_text:
            return

        try:
            sender = await msg.get_sender()
            sender_name = utils.escape_html(get_display_name(sender) or "Неизвестный")
            sender_id = getattr(sender, "id", "Unknown")
        except Exception:
            sender_name = "Неизвестный"
            sender_id = "Unknown"

        chat_link = await self._get_chat_link(msg)
        sender_str = f'<a href="tg://user?id={sender_id}">{sender_name}</a> [<code>{sender_id}</code>]' if sender_id != "Unknown" else sender_name

        header = (
            f"✏️ <b>Отредактировано сообщение</b>\n"
            f"👤 <b>От:</b> {sender_str} - ({chat_link})"
        )

        def build_log(part_limit):
            return (
                f"{header}\n\n"
                f"<b>Изначально:</b>\n{utils.escape_html(self._clip(old_text, part_limit))}\n\n"
                f"<b>Итог:</b>\n{utils.escape_html(self._clip(new_text, part_limit))}"
            )

        try:
            if getattr(msg, "media", None) and not getattr(old_msg, "media", None):
                await self.client.send_file(
                    target,
                    msg.media,
                    caption=build_log(300),
                    link_preview=False,
                )
            else:
                await self.client.send_message(target, build_log(1700), link_preview=False)
        except Exception as e:
            logger.error(f"Ошибка при логировании редактирования сообщения: {e}")

    async def _on_delete_event(self, event):
        """Обрабатывает удаление сообщений Telegram API"""
        target = self._get_target_chat()
        event_chat_id = event.chat_id

        for msg_id in event.deleted_ids:
            msg = None

            # Если chat_id передан в событии
            if event_chat_id:
                msg = self._cache_pop((event_chat_id, msg_id))
            else:
                # chat_id пустой бывает только для ЛС и обычных групп: у них общая
                # нумерация сообщений. Каналы/супергруппы (-100...) нумеруются
                # отдельно, их ID могут совпасть — такие чаты не рассматриваем.
                for c_id, m_id in list(self._cache):
                    if m_id == msg_id and not str(c_id).startswith("-100"):
                        msg = self._cache_pop((c_id, m_id))
                        break

            if not msg:
                continue

            # Фильтрация игнорируемых чатов (ЛС и группы)
            chat_username = None
            if hasattr(msg, "chat") and getattr(msg.chat, "username", None):
                chat_username = msg.chat.username
            if self._is_chat_ignored(msg.chat_id, chat_username):
                continue

            # Фильтрация ЛС / Группы
            if msg.is_private and not self.config["log_pms"]:
                continue
            if not msg.is_private and not self.config["log_groups"]:
                continue

            # Фильтрация собственных сообщений
            if not self.config["log_self"] and await self._is_own(msg):
                continue

            # Получаем отправителя и чат
            try:
                sender = await msg.get_sender()
                sender_name = utils.escape_html(get_display_name(sender) or "Неизвестный")
                sender_id = getattr(sender, "id", "Unknown")
            except Exception:
                sender_name = "Неизвестный"
                sender_id = "Unknown"

            chat_link = await self._get_chat_link(msg)
            sender_str = f'<a href="tg://user?id={sender_id}">{sender_name}</a> [<code>{sender_id}</code>]' if sender_id != "Unknown" else sender_name

            header = (
                f"🗑 <b>Удалено сообщение</b>\n"
                f"👤 <b>От:</b> {sender_str} - ({chat_link})"
            )

            msk_tz = datetime.timezone(datetime.timedelta(hours=self.config["utc_offset"]))

            sent_time_str = "Неизвестно"
            if hasattr(msg, "date") and msg.date:
                try:
                    sent_time_str = msg.date.astimezone(msk_tz).strftime("%d.%m.%Y %H:%M:%S")
                except Exception:
                    sent_time_str = msg.date.strftime("%d.%m.%Y %H:%M:%S")

            deleted_time_str = datetime.datetime.now(msk_tz).strftime("%d.%m.%Y %H:%M:%S")

            time_footer = (
                f"\n\n<b>Отправлено:</b> {sent_time_str}\n"
                f"<b>Удалено:</b> {deleted_time_str}"
            )

            try:
                is_sticker = False
                sticker_emoji = ""
                if hasattr(msg, "media") and msg.media and hasattr(msg.media, "document") and msg.media.document:
                    for attr in getattr(msg.media.document, "attributes", []):
                        if type(attr).__name__ == "DocumentAttributeSticker":
                            is_sticker = True
                            sticker_emoji = getattr(attr, "alt", "")
                            break

                if is_sticker:
                    sticker_info = f" {sticker_emoji}" if sticker_emoji else ""
                    text = f"{header}\n💬 <b>Стикер:</b>{sticker_info}{time_footer}"
                    await self.client.send_message(target, text, link_preview=False)
                    await self.client.send_file(target, msg.media)
                    doc = getattr(msg.media, "document", None)
                    if doc:
                        try:
                            await self.client(functions.messages.SaveRecentStickerRequest(id=doc, unsave=True))
                        except Exception:
                            pass
                elif msg.media:
                    caption = (
                        f"{header}\n💬 <b>Подпись:</b> {utils.escape_html(self._clip(msg.raw_text, 500))}{time_footer}"
                        if msg.raw_text
                        else f"{header}{time_footer}"
                    )
                    await self.client.send_file(
                        target,
                        msg.media,
                        caption=caption,
                        link_preview=False,
                    )
                elif msg.raw_text:
                    text = f"{header}\n💬 <b>Текст:</b>\n{utils.escape_html(self._clip(msg.raw_text, 3300))}{time_footer}"
                    await self.client.send_message(target, text, link_preview=False)
            except Exception as e:
                logger.error(f"Ошибка при пересылке удаленного сообщения: {e}")

    def _get_target_chat(self):
        target = self.config["log_chat"]
        if isinstance(target, str) and (target.lstrip("-").isdigit()):
            return int(target)
        return target

    # ───────────────────────── Онлайн / оффлайн ─────────────────────────

    def _tz(self):
        return datetime.timezone(datetime.timedelta(hours=self.config["utc_offset"]))

    def _fmt_dt(self, dt) -> str:
        if not dt:
            return "Неизвестно"
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(self._tz()).strftime("%d.%m.%Y %H:%M:%S")

    @staticmethod
    def _fmt_duration(seconds: float) -> str:
        seconds = int(max(0, seconds))
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h} ч {m} мин"
        if m:
            return f"{m} мин {s} с"
        return f"{s} с"

    @staticmethod
    def _parse_id_list(raw):
        if isinstance(raw, (list, tuple, set)):
            items = list(raw)
        elif isinstance(raw, int):
            items = [raw]
        elif isinstance(raw, str):
            items = [x.strip() for x in raw.split(",") if x.strip()]
        else:
            items = []

        res = []
        for item in items:
            if isinstance(item, int):
                res.append(item)
            elif isinstance(item, str):
                item = item.strip()
                if item.lstrip("-").isdigit():
                    res.append(int(item))
                elif item:
                    res.append(item.lower().lstrip("@"))
        return res

    def _get_online_users(self):
        return self._parse_id_list(self.config["online_users"])

    def _should_log_online(self, user_id, username=None) -> bool:
        tracked = self._get_online_users()
        if not tracked:
            return True
        if user_id in tracked:
            return True
        return bool(username) and username.lower() in tracked

    @staticmethod
    def _topic_of(message):
        """ID топика, в котором написано сообщение (None — не форум или General)"""
        reply_to = getattr(message, "reply_to", None)
        if not reply_to or not getattr(reply_to, "forum_topic", False):
            return None
        return getattr(reply_to, "reply_to_top_id", None) or getattr(reply_to, "reply_to_msg_id", None)

    async def _create_topic(self, target, title):
        """Создаёт топик в лог-чате и возвращает его ID"""
        entity = await self.client.get_entity(target)
        random_id = random.randint(-(2**63), 2**63 - 1)
        if hasattr(functions.channels, "CreateForumTopicRequest"):
            request = functions.channels.CreateForumTopicRequest(
                channel=entity, title=title, random_id=random_id
            )
        else:
            # В новых слоях TL метод переехал в messages.*
            request = functions.messages.CreateForumTopicRequest(
                peer=entity, title=title, random_id=random_id
            )

        result = await self.client(request)
        updates = getattr(result, "updates", []) or []
        for upd in updates:
            msg = getattr(upd, "message", None)
            if msg is not None and type(getattr(msg, "action", None)).__name__ == "MessageActionTopicCreate":
                return msg.id
        for upd in updates:
            if type(upd).__name__ == "UpdateMessageID":
                return upd.id
        raise RuntimeError("Telegram не вернул ID созданного топика")

    async def _get_online_topic(self, target):
        """Топик для логов онлайна. Если не задан и лог-чат — форум, создаёт его один раз"""
        topic = self.config["online_topic"]
        if topic:
            return topic
        if self._topic_create_failed or target in ("me", "self"):
            return None

        async with self._topic_lock:
            topic = self.config["online_topic"]
            if topic:
                return topic
            try:
                entity = await self.client.get_entity(target)
                if not getattr(entity, "forum", False):
                    self._topic_create_failed = True
                    return None
                topic = await self._create_topic(target, "🟢 Онлайн")
                self.config["online_topic"] = topic
                return topic
            except Exception as e:
                logger.warning(f"Не удалось создать топик для онлайна: {e}")
                self._topic_create_failed = True
                return None

    async def _send_online_log(self, text):
        target = self._get_target_chat()
        for attempt in range(2):
            topic = await self._get_online_topic(target)
            try:
                await self.client.send_message(
                    target, text, reply_to=topic or None, link_preview=False
                )
                return
            except Exception as e:
                # Топик удалили — сбрасываем и пробуем ещё раз (создастся новый)
                if attempt == 0 and topic and "TOPIC" in str(e).upper():
                    self.config["online_topic"] = 0
                    self._topic_create_failed = False
                    continue
                logger.error(f"Ошибка при логировании онлайна: {e}")
                return

    async def _on_user_update(self, event):
        """Обрабатывает смену статуса пользователя (в сети / не в сети)"""
        if not self.config["log_online"]:
            return

        status = getattr(event, "status", None)
        # UserUpdate также приходит на «печатает…»; скрытые статусы
        # (недавно / на этой неделе) не дают реального времени — пропускаем
        if not isinstance(status, (UserStatusOnline, UserStatusOffline)):
            return

        user_id = getattr(event, "user_id", None)
        if not user_id or user_id == self._me_id:
            return

        is_online = isinstance(status, UserStatusOnline)
        now = datetime.datetime.now(datetime.timezone.utc)
        prev = self._online_state.get(user_id)

        if is_online:
            # Повторные «в сети» во время одной сессии не логируем. Но если прошлый
            # онлайн давно истёк, а «вышел» мы не получили — это уже новая сессия
            if prev and prev["online"]:
                expired = prev["expires"] and prev["expires"] < now - datetime.timedelta(minutes=1)
                prev["expires"] = status.expires
                if not expired:
                    return
            self._online_state[user_id] = {"online": True, "since": now, "expires": status.expires}
        else:
            if prev and not prev["online"]:
                return
            self._online_state[user_id] = {"online": False, "since": status.was_online or now, "expires": None}
            # Без известного входа (первое событие после запуска) тоже логируем выход

        try:
            user = await event.get_user()
        except Exception:
            user = None
        if user is None:
            try:
                user = await self.client.get_entity(user_id)
            except Exception:
                user = None

        if user is not None and getattr(user, "bot", False):
            return

        username = getattr(user, "username", None) if user else None
        if self._is_chat_ignored(user_id, username):
            return
        if not self._should_log_online(user_id, username):
            return

        name = utils.escape_html(get_display_name(user) if user else "") or "Неизвестный"
        user_str = f'<a href="tg://user?id={user_id}">{name}</a> [<code>{user_id}</code>]'
        if username:
            user_str += f" (@{utils.escape_html(username)})"

        if is_online:
            text = (
                f"🟢 <b>В сети</b>\n"
                f"👤 {user_str}\n"
                f"🕒 <b>Зашёл:</b> {self._fmt_dt(now)}"
            )
        else:
            was_online = status.was_online or now
            text = (
                f"🔴 <b>Вышел из сети</b>\n"
                f"👤 {user_str}\n"
                f"🕒 <b>Был в сети:</b> {self._fmt_dt(was_online)}"
            )
            if prev and prev["online"]:
                text += f"\n⏱ <b>Сессия:</b> {self._fmt_duration((was_online - prev['since']).total_seconds())}"

        await self._send_online_log(text)

    async def _toggle_ignore(self, message, action="toggle"):
        args = utils.get_args_raw(message)
        reply = await message.get_reply_message()

        target_id = None
        display_name = ""

        if args:
            if args.lstrip("-").isdigit():
                target_id = int(args)
                display_name = str(target_id)
            else:
                try:
                    entity = await self.client.get_entity(args)
                    target_id = get_peer_id(entity)
                    title = getattr(entity, "title", None) or getattr(entity, "first_name", None)
                    display_name = f"{title} ({target_id})" if title else str(target_id)
                except Exception:
                    clean_arg = args.lower().lstrip("@")
                    target_id = clean_arg
                    display_name = f"@{clean_arg}"
        elif reply:
            target_id = reply.chat_id
            try:
                chat = await reply.get_chat()
                title = getattr(chat, "title", None) or getattr(chat, "first_name", None)
                display_name = f"{title} ({target_id})" if title else str(target_id)
            except Exception:
                display_name = str(target_id)
        elif message.chat_id:
            target_id = message.chat_id
            try:
                chat = await message.get_chat()
                title = getattr(chat, "title", None) or getattr(chat, "first_name", None)
                display_name = f"{title} ({target_id})" if title else str(target_id)
            except Exception:
                display_name = str(target_id)
        else:
            await utils.answer(message, self.strings("invalid_chat"))
            return

        ignored = self._get_ignored_chats()

        if action == "add":
            if target_id not in ignored:
                ignored.append(target_id)
            is_added = True
        elif action == "remove":
            if target_id in ignored:
                ignored.remove(target_id)
            is_added = False
        else:  # toggle
            if target_id in ignored:
                ignored.remove(target_id)
                is_added = False
            else:
                ignored.append(target_id)
                is_added = True

        self.config["ignored_chats"] = ignored

        if is_added:
            await utils.answer(message, self.strings("ignored_add").format(display_name))
        else:
            await utils.answer(message, self.strings("ignored_remove").format(display_name))

    @loader.command(ru_doc="[ID / @username / reply] — Установить целевой чат для отправки логов")
    async def setlogchat(self, message):
        """[ID / reply] — Set target chat for deleted message logs"""
        args = utils.get_args_raw(message)
        reply = await message.get_reply_message()

        target_id = None
        if args:
            if args.lstrip("-").isdigit():
                target_id = int(args)
            elif args.lower() in ["me", "self"]:
                target_id = "me"
            else:
                target_id = args
        elif reply:
            target_id = reply.chat_id
        else:
            target_id = message.chat_id

        self.config["log_chat"] = target_id
        # Топик принадлежал старому лог-чату
        self.config["online_topic"] = 0
        self._topic_create_failed = False
        await utils.answer(message, self.strings("chat_set").format(target_id))

    @loader.command(ru_doc="[ID / @username / reply] — Добавить или удалить чат/ЛС из списка игнорируемых")
    async def ignorechat(self, message):
        """[ID / @username / reply] — Add or remove a chat/PM from ignored list"""
        await self._toggle_ignore(message, action="toggle")

    @loader.command(ru_doc="[ID / @username / reply] — Удалить чат/ЛС из списка игнорируемых")
    async def delignorechat(self, message):
        """[ID / @username / reply] — Remove a chat/PM from ignored list"""
        await self._toggle_ignore(message, action="remove")

    @loader.command(ru_doc="Показать список игнорируемых чатов")
    async def ignorelist(self, message):
        """Show list of ignored chats"""
        ignored = self._get_ignored_chats()
        if not ignored:
            await utils.answer(message, self.strings("ignored_empty"))
            return

        res = [f"• <code>{item}</code>" for item in ignored]
        await utils.answer(
            message,
            self.strings("ignored_list").format("\n".join(res)),
        )

    @loader.command(ru_doc="Переключить перехват удалений в личных сообщениях")
    async def togglepmlog(self, message):
        """Toggle logging deletions in PMs"""
        new_state = not self.config["log_pms"]
        self.config["log_pms"] = new_state
        state_str = "<b>ВКЛ</b> ✅" if new_state else "<b>ВЫКЛ</b> ❌"
        await utils.answer(message, self.strings("toggle_pm").format(state_str))

    @loader.command(ru_doc="Переключить перехват удалений в группах")
    async def togglegrouplog(self, message):
        """Toggle logging deletions in groups"""
        new_state = not self.config["log_groups"]
        self.config["log_groups"] = new_state
        state_str = "<b>ВКЛ</b> ✅" if new_state else "<b>ВЫКЛ</b> ❌"
        await utils.answer(message, self.strings("toggle_group").format(state_str))

    @loader.command(ru_doc="Переключить логирование собственных сообщений")
    async def togglelogself(self, message):
        """Toggle logging self messages"""
        new_state = not self.config["log_self"]
        self.config["log_self"] = new_state
        state_str = "<b>ВКЛ</b> ✅" if new_state else "<b>ВЫКЛ</b> ❌"
        await utils.answer(message, self.strings("toggle_self").format(state_str))

    @loader.command(ru_doc="Показать статус и текущие настройки логгера")
    async def logstatus(self, message):
        """Show current configuration status"""
        await utils.answer(
            message,
            self.strings("status").format(
                self.config["log_chat"],
                "✅" if self.config["log_pms"] else "❌",
                "✅" if self.config["log_groups"] else "❌",
                "✅" if self.config["log_self"] else "❌",
                len(self._get_ignored_chats()),
                len(self._order),
                "✅" if self.config["log_online"] else "❌",
                self.config["online_topic"] or "основной чат",
                len(self._get_online_users()) or "все",
            ),
        )

    @loader.command(ru_doc="Переключить логирование входа/выхода из сети")
    async def toggleonlinelog(self, message):
        """Toggle logging users going online/offline"""
        new_state = not self.config["log_online"]
        self.config["log_online"] = new_state
        if not new_state:
            self._online_state.clear()
        state_str = "<b>ВКЛ</b> ✅" if new_state else "<b>ВЫКЛ</b> ❌"
        await utils.answer(message, self.strings("toggle_online").format(state_str))

    @loader.command(
        ru_doc="[ID / new [название] / off] — Топик для логов онлайна (без аргументов — текущий топик)"
    )
    async def onlinetopic(self, message):
        """[ID / new [title] / off] — Set forum topic for online logs (no args: current topic)"""
        args = utils.get_args_raw(message).strip()
        lowered = args.lower()

        if lowered in ("off", "0", "reset"):
            self.config["online_topic"] = 0
            self._topic_create_failed = False
            await utils.answer(message, self.strings("online_topic_reset"))
            return

        if lowered.split(" ", 1)[0] in ("new", "create"):
            title = args.split(" ", 1)[1].strip() if " " in args else "🟢 Онлайн"
            try:
                topic = await self._create_topic(self._get_target_chat(), title)
            except Exception as e:
                await utils.answer(
                    message, self.strings("online_topic_fail").format(utils.escape_html(str(e)))
                )
                return
            self.config["online_topic"] = topic
            self._topic_create_failed = False
            await utils.answer(message, self.strings("online_topic_created").format(topic))
            return

        if args.isdigit():
            topic = int(args)
        elif not args:
            topic = self._topic_of(message)
            if not topic:
                reply = await message.get_reply_message()
                topic = self._topic_of(reply) if reply else None
            if not topic:
                await utils.answer(message, self.strings("online_topic_usage"))
                return
        else:
            await utils.answer(message, self.strings("online_topic_usage"))
            return

        self.config["online_topic"] = topic
        self._topic_create_failed = False
        await utils.answer(message, self.strings("online_topic_set").format(topic))

    @loader.command(
        ru_doc="[ID / @username / reply] — Добавить/убрать пользователя из отслеживания онлайна (без аргументов — список)"
    )
    async def trackonline(self, message):
        """[ID / @username / reply] — Toggle a user in online tracking list (no args: show list)"""
        args = utils.get_args_raw(message).strip()
        reply = await message.get_reply_message()
        tracked = self._get_online_users()

        if not args and not reply:
            if not tracked:
                await utils.answer(message, self.strings("track_empty"))
            else:
                res = "\n".join(f"• <code>{item}</code>" for item in tracked)
                await utils.answer(message, self.strings("track_list").format(res))
            return

        user_id = None
        display = ""
        try:
            if args:
                entity = await self.client.get_entity(int(args) if args.lstrip("-").isdigit() else args)
            else:
                entity = await reply.get_sender()
            if isinstance(entity, User):
                user_id = entity.id
                display = f"{utils.escape_html(get_display_name(entity))} (<code>{user_id}</code>)"
        except Exception:
            if args.lstrip("-").isdigit():
                user_id = int(args)
                display = f"<code>{user_id}</code>"

        if not user_id:
            await utils.answer(message, self.strings("track_invalid"))
            return

        if user_id in tracked:
            tracked.remove(user_id)
            self.config["online_users"] = tracked
            await utils.answer(message, self.strings("track_remove").format(display))
        else:
            tracked.append(user_id)
            self.config["online_users"] = tracked
            await utils.answer(message, self.strings("track_add").format(display))