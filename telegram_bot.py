#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple Telegram bot (official Bot API via HTTP) with ReplyKeyboardMarkup.
Scenario: /start -> buttons [Утро, Вечер] -> send corresponding exercise list and stop.
Author: ChatGPT
"""
import os
import time
import json
import logging
from typing import Dict, List
import requests

# --- Config ------------------------------------------------------------------

API_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8564819557:AAHVbWhdnCAcMQjOb8e6HVFHDIRnbir03xk").strip()
BASE_URL = f"https://api.telegram.org/bot{API_TOKEN}"
POLL_TIMEOUT = 50  # long-polling seconds
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger("tele-bot")

if not API_TOKEN:
    raise SystemExit("Set TELEGRAM_BOT_TOKEN environment variable with your bot token.")

# --- Data: exercises ----------------------------------------------------------
# Extendable structure. Keys: "morning", "evening".
# Each item: {"name": str, "duration": str, "instruction": str}

EXERCISES: Dict[str, List[Dict[str, str]]] = {
    "morning": [
        {
            "name": "Дыхание с осевой вытяжкой",
            "duration": "1 мин",
            "instruction": "Вдох: макушка вверх, крестец вниз. Выдох: расслабить трапеции. Плечи не поднимать."
        },
        {
            "name": "Мобилизация шеи",
            "duration": "1 мин",
            "instruction": "Полукруг по груди, плавно. Без запрокидывания головы."
        },
        {
            "name": "Кошка–корова (сегментами)",
            "duration": "2 мин",
            "instruction": "Волна от копчика к шее. Контроль: не перехлёстывать поясницу."
        },
        {
            "name": "Тазовый наклон + центр (стоя)",
            "duration": "1 мин",
            "instruction": "Плавно: «поясница вперёд → нейтраль → поясница назад»."
        },
        {
            "name": "Скручивание сидя с фиксацией",
            "duration": "1 мин",
            "instruction": "Влево — пауза 5 вдохов; вправо — всего 2 вдоха. Выравниваем торсию."
        },
        {
            "name": "Односторонняя активация левой стороны",
            "duration": "2 мин",
            "instruction": "Левая рука над головой. Наклон корпуса вправо, акцент — включение левой боковой линии. 15 медленных повторов."
        },
        {
            "name": "Лёгкое вытяжение задней линии (стоя)",
            "duration": "2 мин",
            "instruction": "Колени мягкие. Голова полностью расслаблена."
        },
    ],
    "evening": [
        {
            "name": "Дыхание-коробка",
            "duration": "1 мин",
            "instruction": "Вдох 4 — пауза 4 — выдох 4 — пауза 4."
        },
        {
            "name": "Расслабление шеи в 3 плоскостях",
            "duration": "2 мин",
            "instruction": "Ухо к плечу по 20 сек; подбородок к подмышке по 20 сек; мягкое вытяжение затылка вниз-назад 20 сек."
        },
        {
            "name": "Мобилизация грудного отдела (сидя)",
            "duration": "1 мин",
            "instruction": "Руки за голову. Вдох — раскрываем грудь, выдох — чуть округляем."
        },
        {
            "name": "Скрутки лёжа",
            "duration": "2 мин",
            "instruction": "Колени влево — 1 мин; вправо — 30 сек. Удлиняем правую сторону."
        },
        {
            "name": "Декомпрессия поясницы",
            "duration": "1 мин",
            "instruction": "Колени к груди. Мягкое покачивание таза."
        },
        {
            "name": "Растяжение правой боковой линии",
            "duration": "1 мин",
            "instruction": "Лёжа на левом боку. Правая рука над головой. Спокойное дыхание."
        },
        {
            "name": "Сфинкс или полукобра",
            "duration": "1 мин",
            "instruction": "Поддерживаем грудной отдел, не прогибаем поясницу."
        },
        {
            "name": "Завершающее расслабление",
            "duration": "1 мин",
            "instruction": "Удлиняем выдох до 6–8 секунд."
        },
    ]
}

# --- Helpers -----------------------------------------------------------------

def build_exercise_text(items: List[Dict[str, str]]) -> str:
    lines = ["🏋️ Комплекс упражнений:\n"]
    for i, item in enumerate(items, 1):
        lines.append(f"{i}) {item['name']}\n— Длительность: {item['duration']}\n— Как делать: {item['instruction']}\n")
    total_minutes = sum(int(''.join(c for c in d['duration'] if c.isdigit())) for d in items)
    lines.append(f"Итого: ~{total_minutes} минут.")
    return "\n".join(lines)


def send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
    resp = requests.post(f"{BASE_URL}/sendMessage", data=payload, timeout=20)
    if not resp.ok:
        logger.error("sendMessage failed: %s", resp.text)


def get_updates(offset: int | None = None, timeout: int = POLL_TIMEOUT) -> List[dict]:
    params = {"timeout": timeout}
    if offset:
        params["offset"] = offset
    resp = requests.get(f"{BASE_URL}/getUpdates", params=params, timeout=timeout + 5)
    if not resp.ok:
        logger.error("getUpdates failed: %s", resp.text)
        return []
    data = resp.json()
    if not data.get("ok"):
        logger.error("getUpdates not ok: %s", data)
        return []
    return data.get("result", [])


def start_keyboard() -> dict:
    # ReplyKeyboardMarkup JSON as per official Bot API
    return {
        "keyboard": [[{"text": "Утро"}], [{"text": "Вечер"}]],
        "resize_keyboard": True,
        "one_time_keyboard": True,
        "is_persistent": False
    }


def handle_update(update: dict) -> None:
    message = update.get("message") or update.get("edited_message")
    if not message:
        return

    chat_id = message["chat"]["id"]
    text = (message.get("text") or "").strip()

    if text == "/start":
        send_message(chat_id, "Выберите комплекс:", reply_markup=start_keyboard())
        return

    if text == "Утро":
        send_message(chat_id, build_exercise_text(EXERCISES["morning"]))
        return

    if text == "Вечер":
        send_message(chat_id, build_exercise_text(EXERCISES["evening"]))
        return

    # Optional: ignore any other input silently (as per linear scenario).
    # Uncomment to inform user:
    # send_message(chat_id, "Введите /start для выбора комплекса.")

# --- Main loop ---------------------------------------------------------------

def main() -> None:
    logger.info("Bot started (long-polling).")
    last_update_id = None
    while True:
        try:
            for upd in get_updates(offset=last_update_id + 1 if last_update_id else None):
                last_update_id = upd["update_id"]
                handle_update(upd)
        except KeyboardInterrupt:
            logger.info("Bot stopped by user.")
            break
        except Exception as e:
            logger.exception("Unexpected error: %s", e)
            time.sleep(2)


if __name__ == "__main__":
    main()
