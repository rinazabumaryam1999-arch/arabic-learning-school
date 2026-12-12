
import os
import logging
import asyncio
import hashlib

from aiohttp import web
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("BOT_TOKEN")
BASE_URL = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
PORT = int(os.getenv("PORT", "10000"))

if not TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN")

if not BASE_URL:
    raise RuntimeError("Не найден RENDER_EXTERNAL_URL")

WEBHOOK_SECRET = hashlib.sha256(
    TOKEN.encode()
).hexdigest()[:40]

LEVELS = ["Начальный", "Средний", "Продвинутый"]

QUESTIONS = [
    ("Как сказать «Привет» по-арабски?", ["مرحبا", "كتاب", "مدرسة"], 0),
    ("Что означает كلمة كتاب?", ["Школа", "Книга", "Дом"], 1),
    ("Как сказать «Дом»?", ["بيت", "قلم", "باب"], 0),
    ("Что означает كلمة مدرسة?", ["Машина", "Школа", "Вода"], 1),
    ("Как сказать «Спасибо»?", ["شكرا", "مرحبا", "نعم"], 0),
]

LESSON = (
    "📚 Урок арабского языка\n\n"
    "Тема: Приветствие\n\n"
    "مرحبا — Привет!\n"
    "السلام عليكم — Мир вам!\n"
    "كيف حالك؟ — Как дела?\n"
    "أنا بخير — У меня всё хорошо.\n\n"
    "Повтори слова вслух и запомни их."
)


def class_keyboard():
    buttons = [
        InlineKeyboardButton(
            f"{i} класс", callback_data=f"class:{i}"
        )
        for i in range(1, 13)
    ]
    return InlineKeyboardMarkup(
        [buttons[i:i + 3] for i in range(0, 12, 3)]
    )


def level_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            name, callback_data=f"level:{i}"
        )]
        for i, name in enumerate(LEVELS)
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌟 Добро пожаловать в школу арабского языка!\n\n"
        "Здесь ты будешь изучать арабский язык "
        "с объяснениями на русском.\n\n"
        "Выбери свой класс:",
        reply_markup=class_keyboard()
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user = context.user_data

    if data.startswith("class:"):
        user["grade"] = int(data.split(":")[1])
        await query.edit_message_text(
            f"Выбран {user['grade']} класс.\n\n"
            "Выбери начальный уровень обучения:",
            reply_markup=level_keyboard()
        )

    elif data.startswith("level:"):
        level = int(data.split(":")[1])
        user["level"] = level
        user["unlocked"] = level
        await show_menu(query, user)

    elif data == "lesson":
        await query.edit_message_text(
            LESSON,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "📝 Начать экзамен", callback_data="exam"
                )],
                [InlineKeyboardButton(
                    "⬅️ Меню", callback_data="menu"
                )]
            ])
        )

    elif data == "menu":
        await show_menu(query, user)

    elif data == "exam":
        if "level" not in user:
            await query.edit_message_text(
                "Сначала выбери класс и уровень командой /start."
            )
            return

        user["question"] = 0
        user["score"] = 0
        await send_question(query, user)

    elif data.startswith("answer:"):
        if "question" not in user:
            await query.edit_message_text(
                "Начни экзамен заново командой /start."
            )
            return

        answer = int(data.split(":")[1])
        index = user["question"]

        if answer == QUESTIONS[index][2]:
            user["score"] += 1

        user["question"] += 1

        if user["question"] < len(QUESTIONS):
            await send_question(query, user)
        else:
            score = user["score"]
            percent = score * 20

            message = (
                f"📊 Экзамен завершён!\n\n"
                f"Правильных ответов: {score} из 5\n"
                f"Результат: {percent}%\n\n"
            )

            if percent >= 80:
                message += "🎉 Экзамен сдан! Следующий уровень открыт."
                if user["level"] < 2:
                    user["unlocked"] = user["level"] + 1
            else:
                message += "Попробуй ещё раз. Нужно набрать 80%."

            await query.edit_message_text(
                message,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton(
                        "📖 К уроку", callback_data="lesson"
                    )],
                    [InlineKeyboardButton(
                        "🔄 Повторить экзамен", callback_data="exam"
                    )],
                    [InlineKeyboardButton(
                        "🏠 Меню", callback_data="menu"
                    )]
                ])
            )

    elif data == "next":
        if user.get("unlocked", 0) > user.get("level", 0):
            user["level"] = user["unlocked"]
        await show_menu(query, user)


async def show_menu(query, user):
    grade = user["grade"]
    level = user["level"]

    menu_buttons = [
        [InlineKeyboardButton(
            "📖 Открыть урок", callback_data="lesson"
        )],
        [InlineKeyboardButton(
            "📝 Экзамен", callback_data="exam"
        )]
    ]

    if user.get("unlocked", 0) > level:
        menu_buttons.append([
            InlineKeyboardButton(
                "🔓 Следующий уровень", callback_data="next"
            )
        ])

    await query.edit_message_text(
        f"🏫 Школа арабского языка\n\n"
        f"Класс: {grade}\n"
        f"Уровень: {LEVELS[level]}\n\n"
        "Выбери занятие:",
        reply_markup=InlineKeyboardMarkup(menu_buttons)
    )


async def send_question(query, user):
    index = user["question"]
    question, answers, correct = QUESTIONS[index]

    keyboard = [
        [InlineKeyboardButton(
            answer, callback_data=f"answer:{i}"
        )]
        for i, answer in enumerate(answers)
    ]

    await query.edit_message_text(
        f"📝 Вопрос {index + 1} из 5\n\n{question}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def telegram_webhook(request):
    if request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    ) != WEBHOOK_SECRET:
        raise web.HTTPForbidden()

    try:
        data = await request.json()
        update = Update.de_json(data, application.bot)
        await application.update_queue.put(update)
    except Exception:
        logger.exception("Ошибка обработки обновления Telegram")
        raise web.HTTPBadRequest()

    return web.Response(text="OK")


async def health(request):
    return web.Response(text="Arabic Learning School is running")


async def run():
    global application

    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(buttons))

    await application.initialize()
    await application.start()

    web_app = web.Application()
    web_app.router.add_get("/", health)
    web_app.router.add_post(
        f"/telegram/{WEBHOOK_SECRET}", telegram_webhook
    )

    runner = web.AppRunner(web_app)
    await runner.setup()

    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    await application.bot.set_webhook(
        url=f"{BASE_URL}/telegram/{WEBHOOK_SECRET}",
        secret_token=WEBHOOK_SECRET
    )

    logger.info("Telegram webhook запущен: %s", BASE_URL)

    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()
        await application.stop()
        await application.shutdown()


if __name__ == "__main__":
    asyncio.run(run())
  
