import os
import logging
import asyncio
import hashlib
import sqlite3

from aiohttp import web
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("BOT_TOKEN")
BASE_URL = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
PORT = int(os.getenv("PORT", "10000"))
DB_PATH = os.getenv("DATABASE_PATH", "arabic_school.sqlite3")

if not TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN")
if not BASE_URL:
    raise RuntimeError("Не найдена переменная окружения RENDER_EXTERNAL_URL")

WEBHOOK_SECRET = hashlib.sha256(TOKEN.encode()).hexdigest()[:40]

LANGUAGES = {
    "ru": "🇷🇺 Русский",
    "ar": "🇸🇦 العربية",
    "en": "🇬🇧 English",
    "tr": "🇹🇷 Türkçe",
    "fr": "🇫🇷 Français",
}

TEXT = {
    "ru": {
        "choose_language": "🌍 Добро пожаловать в Arabic Learning School!\n\nВыберите язык интерфейса:",
        "language_saved": "Язык интерфейса сохранён: Русский.",
        "choose_class": "Выберите свой класс:",
        "class_selected": "Выбран {grade}-й класс.\n\nТеперь выберите уровень:",
        "levels": ["Начальный", "Средний", "Продвинутый"],
        "menu": "🏫 Arabic Learning School\n\nКласс: {grade}\nУровень: {level}\n\nВыберите раздел:",
        "lesson": "📚 Урок арабского языка\n\nТема: Приветствие\n\nمَرْحَبًا — Привет!\nالسَّلَامُ عَلَيْكُمْ — Мир вам!\nكَيْفَ حَالُكَ؟ — Как дела?\nأَنَا بِخَيْرٍ — У меня всё хорошо.\n\nПовторите выражения вслух.",
        "exam": "📝 Экзамен",
        "question": "Вопрос {number} из {total}\n\n{question}",
        "result": "📊 Экзамен завершён!\n\nПравильных ответов: {score} из {total}\nРезультат: {percent}%\n\n{message}",
        "passed": "🎉 Экзамен сдан! Следующий уровень открыт.",
        "failed": "Пока экзамен не сдан. Для перехода нужно набрать не менее 80%. Попробуйте ещё раз.",
        "lesson_button": "📖 Открыть урок",
        "exam_button": "📝 Экзамен",
        "next_level": "🔓 Следующий уровень",
        "settings": "⚙️ Настройки",
        "change_language": "🌍 Изменить язык",
        "back_menu": "⬅️ В меню",
        "language_changed": "Выберите язык интерфейса:",
        "need_setup": "Сначала выберите класс и уровень командой /start.",
        "restart_exam": "Экзамен не найден. Начните заново через меню.",
        "level_names": ["Начальный", "Средний", "Продвинутый"],
    },
    "ar": {
        "choose_language": "🌍 مرحبًا بك في مدرسة تعليم اللغة العربية!\n\nاختر لغة الواجهة:",
        "language_saved": "تم حفظ لغة الواجهة: العربية.",
        "choose_class": "اختر صفك الدراسي:",
        "class_selected": "تم اختيار الصف {grade}.\n\nاختر مستواك:",
        "levels": ["مبتدئ", "متوسط", "متقدم"],
        "menu": "🏫 مدرسة تعليم اللغة العربية\n\nالصف: {grade}\nالمستوى: {level}\n\nاختر القسم:",
        "lesson": "📚 درس اللغة العربية\n\nالموضوع: التحية\n\nمَرْحَبًا\nالسَّلَامُ عَلَيْكُمْ\nكَيْفَ حَالُكَ؟\nأَنَا بِخَيْرٍ\n\nاقرأ العبارات وكررها بصوتك.",
        "exam": "📝 الاختبار",
        "question": "السؤال {number} من {total}\n\n{question}",
        "result": "📊 انتهى الاختبار!\n\nالإجابات الصحيحة: {score} من {total}\nالنتيجة: {percent}%\n\n{message}",
        "passed": "🎉 نجحت في الاختبار! تم فتح المستوى التالي.",
        "failed": "لم تنجح هذه المرة. تحتاج إلى 80٪ على الأقل للانتقال. حاول مرة أخرى.",
        "lesson_button": "📖 افتح الدرس",
        "exam_button": "📝 الاختبار",
        "next_level": "🔓 المستوى التالي",
        "settings": "⚙️ الإعدادات",
        "change_language": "🌍 تغيير اللغة",
        "back_menu": "⬅️ القائمة",
        "language_changed": "اختر لغة الواجهة:",
        "need_setup": "اختر الصف والمستوى أولًا باستخدام /start.",
        "restart_exam": "لم يتم العثور على الاختبار. ابدأ من القائمة.",
        "level_names": ["مبتدئ", "متوسط", "متقدم"],
    },
    "en": {
        "choose_language": "🌍 Welcome to Arabic Learning School!\n\nChoose your interface language:",
        "language_saved": "Interface language saved: English.",
        "choose_class": "Choose your school grade:",
        "class_selected": "Grade {grade} selected.\n\nNow choose your level:",
        "levels": ["Beginner", "Intermediate", "Advanced"],
        "menu": "🏫 Arabic Learning School\n\nGrade: {grade}\nLevel: {level}\n\nChoose a section:",
        "lesson": "📚 Arabic lesson\n\nTopic: Greetings\n\nمَرْحَبًا — Hello!\nالسَّلَامُ عَلَيْكُمْ — Peace be upon you!\nكَيْفَ حَالُكَ؟ — How are you?\nأَنَا بِخَيْرٍ — I am fine.\n\nRead and repeat the expressions aloud.",
        "exam": "📝 Exam",
        "question": "Question {number} of {total}\n\n{question}",
        "result": "📊 Exam completed!\n\nCorrect answers: {score} of {total}\nResult: {percent}%\n\n{message}",
        "passed": "🎉 You passed! The next level is unlocked.",
        "failed": "Not passed yet. You need at least 80% to advance. Try again.",
        "lesson_button": "📖 Open lesson",
        "exam_button": "📝 Exam",
        "next_level": "🔓 Next level",
        "settings": "⚙️ Settings",
        "change_language": "🌍 Change language",
        "back_menu": "⬅️ Menu",
        "language_changed": "Choose your interface language:",
        "need_setup": "Choose your grade and level first with /start.",
        "restart_exam": "No active exam found. Start again from the menu.",
        "level_names": ["Beginner", "Intermediate", "Advanced"],
    },
    "tr": {
        "choose_language": "🌍 Arabic Learning School'a hoş geldiniz!\n\nArayüz dilini seçin:",
        "language_saved": "Arayüz dili kaydedildi: Türkçe.",
        "choose_class": "Sınıfınızı seçin:",
        "class_selected": "{grade}. sınıf seçildi.\n\nŞimdi seviyenizi seçin:",
        "levels": ["Başlangıç", "Orta", "İleri"],
        "menu": "🏫 Arabic Learning School\n\nSınıf: {grade}\nSeviye: {level}\n\nBir bölüm seçin:",
        "lesson": "📚 Arapça dersi\n\nKonu: Selamlaşma\n\nمَرْحَبًا — Merhaba!\nالسَّلَامُ عَلَيْكُمْ — Selamün aleyküm!\nكَيْفَ حَالُكَ؟ — Nasılsın?\nأَنَا بِخَيْرٍ — İyiyim.\n\nİfadeleri sesli okuyup tekrar edin.",
        "exam": "📝 Sınav",
        "question": "{total} sorudan {number}. soru\n\n{question}",
        "result": "📊 Sınav tamamlandı!\n\nDoğru cevaplar: {score}/{total}\nSonuç: %{percent}\n\n{message}",
        "passed": "🎉 Sınavı geçtiniz! Sonraki seviye açıldı.",
        "failed": "Henüz geçemediniz. İlerlemek için en az %80 almalısınız. Tekrar deneyin.",
        "lesson_button": "📖 Dersi aç",
        "exam_button": "📝 Sınav",
        "next_level": "🔓 Sonraki seviye",
        "settings": "⚙️ Ayarlar",
        "change_language": "🌍 Dili değiştir",
        "back_menu": "⬅️ Menü",
        "language_changed": "Arayüz dilini seçin:",
        "need_setup": "Önce /start komutuyla sınıfınızı ve seviyenizi seçin.",
        "restart_exam": "Aktif sınav bulunamadı. Menüden yeniden başlayın.",
        "level_names": ["Başlangıç", "Orta", "İleri"],
    },
    "fr": {
        "choose_language": "🌍 Bienvenue à Arabic Learning School !\n\nChoisissez la langue de l’interface :",
        "language_saved": "Langue de l’interface enregistrée : Français.",
        "choose_class": "Choisissez votre classe :",
        "class_selected": "Classe {grade} sélectionnée.\n\nChoisissez maintenant votre niveau :",
        "levels": ["Débutant", "Intermédiaire", "Avancé"],
        "menu": "🏫 Arabic Learning School\n\nClasse : {grade}\nNiveau : {level}\n\nChoisissez une rubrique :",
        "lesson": "📚 Leçon d’arabe\n\nSujet : Salutations\n\nمَرْحَبًا — Bonjour !\nالسَّلَامُ عَلَيْكُمْ — Que la paix soit sur vous !\nكَيْفَ حَالُكَ؟ — Comment allez-vous ?\nأَنَا بِخَيْرٍ — Je vais bien.\n\nLisez et répétez les expressions à voix haute.",
        "exam": "📝 Examen",
        "question": "Question {number} sur {total}\n\n{question}",
        "result": "📊 Examen terminé !\n\nBonnes réponses : {score} sur {total}\nRésultat : {percent}%\n\n{message}",
        "passed": "🎉 Examen réussi ! Le niveau suivant est débloqué.",
        "failed": "Examen non réussi. Il faut obtenir au moins 80 % pour avancer. Réessayez.",
        "lesson_button": "📖 Ouvrir la leçon",
        "exam_button": "📝 Examen",
        "next_level": "🔓 Niveau suivant",
        "settings": "⚙️ Paramètres",
        "change_language": "🌍 Changer la langue",
        "back_menu": "⬅️ Menu",
        "language_changed": "Choisissez la langue de l’interface :",
        "need_setup": "Choisissez d’abord votre classe et votre niveau avec /start.",
        "restart_exam": "Aucun examen actif. Recommencez depuis le menu.",
        "level_names": ["Débutant", "Intermédiaire", "Avancé"],
    },
}

# Questions are authored in Arabic so that Arabic remains the learning language.
QUESTIONS = [
    ("ماذا تعني كلمة «كِتَابٌ»؟", ["Книга", "Школа", "Дом"], 0,
     ["Book", "Kitap", "Livre", "كتاب"]),
    ("كيف نقول «дом» بالعربية؟", ["قَلَمٌ", "بَيْتٌ", "بَابٌ"], 1,
     ["بيت", "House", "Ev", "Maison"]),
    ("ماذا تعني كلمة «مَدْرَسَةٌ»؟", ["Машина", "Вода", "Школа"], 2,
     ["School", "Okul", "École", "مدرسة"]),
    ("كيف نقول «спасибо» بالعربية؟", ["شُكْرًا", "مَرْحَبًا", "نَعَمْ"], 0,
     ["Thank you", "Teşekkürler", "Merci", "شكرا"]),
    ("ماذا تعني كلمة «مَرْحَبًا»؟", ["До свидания", "Привет", "Пожалуйста"], 1,
     ["Hello", "Merhaba", "Bonjour", "مرحبا"]),
]


def db_connect():
    return sqlite3.connect(DB_PATH)


def init_db():
    with db_connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                user_id INTEGER PRIMARY KEY,
                language TEXT NOT NULL DEFAULT 'ru',
                grade INTEGER,
                level INTEGER NOT NULL DEFAULT 0,
                unlocked INTEGER NOT NULL DEFAULT 0
            )
        """)


def get_student(user_id):
    with db_connect() as conn:
        row = conn.execute(
            "SELECT language, grade, level, unlocked FROM students WHERE user_id=?",
            (user_id,),
        ).fetchone()
    if row is None:
        return {"language": "ru", "grade": None, "level": 0, "unlocked": 0}
    return {"language": row[0], "grade": row[1], "level": row[2], "unlocked": row[3]}


def save_student(user_id, **values):
    allowed = {"language", "grade", "level", "unlocked"}
    values = {key: value for key, value in values.items() if key in allowed}
    if not values:
        return
    current = get_student(user_id)
    current.update(values)
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO students (user_id, language, grade, level, unlocked)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                language=excluded.language,
                grade=excluded.grade,
                level=excluded.level,
                unlocked=excluded.unlocked
        """, (
            user_id, current["language"], current["grade"],
            current["level"], current["unlocked"]
        ))


def t(student, key, **kwargs):
    lang = student.get("language", "ru")
    template = TEXT.get(lang, TEXT["ru"])[key]
    return template.format(**kwargs) if isinstance(template, str) else template


def language_keyboard():
    rows = []
    items = list(LANGUAGES.items())
    for i in range(0, len(items), 2):
        rows.append([
            InlineKeyboardButton(name, callback_data=f"lang:{code}")
            for code, name in items[i:i + 2]
        ])
    return InlineKeyboardMarkup(rows)


def class_keyboard(student):
    buttons = [
        InlineKeyboardButton(str(i), callback_data=f"class:{i}")
        for i in range(1, 13)
    ]
    rows = [buttons[i:i + 4] for i in range(0, 12, 4)]
    rows.append([InlineKeyboardButton(t(student, "settings"), callback_data="settings")])
    return InlineKeyboardMarkup(rows)


def level_keyboard(student):
    names = t(student, "levels")
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(name, callback_data=f"level:{i}")]
        for i, name in enumerate(names)
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    student = get_student(update.effective_user.id)
    context.user_data.clear()
    await update.effective_message.reply_text(
        t(student, "choose_language"),
        reply_markup=language_keyboard(),
    )


async def show_class_choice(message, student):
    await message.reply_text(
        t(student, "choose_class"),
        reply_markup=class_keyboard(student),
    )


async def show_menu(query, student):
    lang = student["language"]
    level_names = TEXT[lang]["level_names"]
    level_name = level_names[student["level"]]
    rows = [
        [InlineKeyboardButton(t(student, "lesson_button"), callback_data="lesson")],
        [InlineKeyboardButton(t(student, "exam_button"), callback_data="exam")],
        [InlineKeyboardButton(t(student, "settings"), callback_data="settings")],
    ]
    if student["unlocked"] > student["level"]:
        rows.insert(2, [
            InlineKeyboardButton(t(student, "next_level"), callback_data="next")
        ])
    await query.edit_message_text(
        t(student, "menu", grade=student["grade"], level=level_name),
        reply_markup=InlineKeyboardMarkup(rows),
    )


async def send_question(query, student, context):
    index = context.user_data["question"]
    question, options, correct, _ = QUESTIONS[index]
    keyboard = [
        [InlineKeyboardButton(option, callback_data=f"answer:{i}")]
        for i, option in enumerate(options)
    ]
    await query.edit_message_text(
        t(student, "question", number=index + 1, total=len(QUESTIONS), question=question),
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    student = get_student(user_id)
    data = query.data

    if data.startswith("lang:"):
        language = data.split(":", 1)[1]
        if language not in LANGUAGES:
            return
        save_student(user_id, language=language)
        student = get_student(user_id)
        await query.edit_message_text(t(student, "language_saved"))
        await show_class_choice(query.message, student)
        return

    if data == "settings":
        await query.edit_message_text(
            t(student, "language_changed"),
            reply_markup=language_keyboard(),
        )
        return

    if data.startswith("class:"):
        grade = int(data.split(":", 1)[1])
        if not 1 <= grade <= 12:
            return
        save_student(user_id, grade=grade, level=0, unlocked=0)
        student = get_student(user_id)
        await query.edit_message_text(
            t(student, "class_selected", grade=grade),
            reply_markup=level_keyboard(student),
        )
        return

    if data.startswith("level:"):
        level = int(data.split(":", 1)[1])
        if not 0 <= level <= 2:
            return
        save_student(user_id, level=level, unlocked=level)
        student = get_student(user_id)
        await show_menu(query, student)
        return

    if data == "menu":
        student = get_student(user_id)
        if student["grade"] is None:
            await query.edit_message_text(
                t(student, "choose_class"),
                reply_markup=class_keyboard(student),
            )
        else:
            await show_menu(query, student)
        return

    if data == "lesson":
        await query.edit_message_text(
            t(student, "lesson"),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(t(student, "exam_button"), callback_data="exam")],
                [InlineKeyboardButton(t(student, "back_menu"), callback_data="menu")],
            ]),
        )
        return

    if data == "exam":
        if student["grade"] is None:
            await query.edit_message_text(t(student, "need_setup"))
            return
        context.user_data["question"] = 0
        context.user_data["score"] = 0
        await send_question(query, student, context)
        return

    if data.startswith("answer:"):
        if "question" not in context.user_data:
            await query.edit_message_text(t(student, "restart_exam"))
            return
        answer = int(data.split(":", 1)[1])
        index = context.user_data["question"]
        if not 0 <= answer < 3:
            return
        if answer == QUESTIONS[index][2]:
            context.user_data["score"] += 1
        context.user_data["question"] += 1

        if context.user_data["question"] < len(QUESTIONS):
            await send_question(query, student, context)
        else:
            score = context.user_data["score"]
            percent = round(score * 100 / len(QUESTIONS))
            if percent >= 80:
                message = t(student, "passed")
                if student["level"] < 2:
                    save_student(user_id, unlocked=max(student["unlocked"], student["level"] + 1))
            else:
                message = t(student, "failed")
            context.user_data.pop("question", None)
            context.user_data.pop("score", None)
            await query.edit_message_text(
                t(student, "result", score=score, total=len(QUESTIONS),
                  percent=percent, message=message),
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton(t(student, "lesson_button"), callback_data="lesson")],
                    [InlineKeyboardButton(t(student, "exam_button"), callback_data="exam")],
                    [InlineKeyboardButton(t(student, "back_menu"), callback_data="menu")],
                ]),
            )
        return

    if data == "next":
        if student["unlocked"] > student["level"]:
            save_student(user_id, level=student["unlocked"])
        student = get_student(user_id)
        await show_menu(query, student)


async def telegram_webhook(request):
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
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
    init_db()

    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(buttons))

    await application.initialize()
    await application.start()

    web_app = web.Application()
    web_app.router.add_get("/", health)
    web_app.router.add_post(f"/telegram/{WEBHOOK_SECRET}", telegram_webhook)

    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    await application.bot.set_webhook(
        url=f"{BASE_URL}/telegram/{WEBHOOK_SECRET}",
        secret_token=WEBHOOK_SECRET,
    )
    logger.info("Arabic Learning School webhook запущен: %s", BASE_URL)

    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()
        await application.stop()
        await application.shutdown()


if __name__ == "__main__":
    asyncio.run(run())
    
