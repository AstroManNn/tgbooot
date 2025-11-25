from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from dotenv import load_dotenv
import os
import random
import sqlite3
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from PIL import Image, ImageDraw, ImageFont
import logging
logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING) 
import time
import uuid
from pathlib import Path
import re
import glob
import asyncio
import datetime
import os
from pathlib import Path



async def debug_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.text:
        logger.info(f"📨 ЛЮБОЕ текстовое сообщение: '{update.message.text}'")
    elif update.message and update.message.photo:
        logger.info(f"🖼️ ЛЮБОЕ фото получено")

ADMIN_USER_ID = 973198554

ADD_QUESTION = "add_question"
ADD_OPTION1 = "add_option1"
ADD_OPTION2 = "add_option2"
ADD_OPTION3 = "add_option3"
ADD_OPTION4 = "add_option4"
ADD_ANSWER = "add_answer"
ADD_MEME_PHOTO = "add_meme_photo"
ADMIN_MENU = "admin_menu"
CLEAN_MEMES = "clean_memes"
ADD_MEME = "add_meme"
ADD_QUESTION = "add_question"
VIEW_QUESTIONS = "view_questions"
VIEW_LOGS = "view_logs"

LOGS_DIR = Path("user_logs")
LOGS_DIR.mkdir(exist_ok=True)

# настройка логирования
logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

# бд
def init_db():
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT,
            score INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscribers (
            user_id INTEGER PRIMARY KEY
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS memes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL,
            tag TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            option1 TEXT,
            option2 TEXT,
            option3 TEXT,
            option4 TEXT,
            answer TEXT
        )
    """)
        

    conn.commit()
    conn.close()

async def log_user_activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user = update.effective_user
        if not user:
            return
        
        user_id = user.id
        username = user.username or user.first_name or f"user_{user_id}"
        
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        log_entry = f"[{timestamp}] [{username} (ID: {user_id})] "
        
        if update.message:
            if update.message.text:
                log_entry += f"💬 Текст: {update.message.text}"
            elif update.message.photo:
                log_entry += "🖼️ Отправил фото"
                if update.message.caption:
                    log_entry += f" | Подпись: {update.message.caption}"
            elif update.message.document:
                log_entry += f"📎 Отправил документ: {update.message.document.file_name}"
            elif update.message.voice:
                log_entry += "🎤 Отправил голосовое сообщение"
            elif update.message.video:
                log_entry += "🎥 Отправил видео"
            elif update.message.sticker:
                log_entry += "😀 Отправил стикер"
            elif update.message.contact:
                log_entry += f"📱 Отправил контакт: {update.message.contact.first_name}"
            elif update.message.location:
                log_entry += f"📍 Отправил геолокацию: {update.message.location.latitude}, {update.message.location.longitude}"
            else:
                log_entry += "❓ Неизвестное сообщение"
        
        elif update.callback_query:
            log_entry += f"🔘 Callback: {update.callback_query.data}"
        
        elif update.edited_message:
            log_entry += f"✏️ Измененное сообщение: {update.edited_message.text}"
        
        log_file = LOGS_DIR / f"{user_id}.txt"
        
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None, 
            lambda: log_file.open("a", encoding="utf-8").write(log_entry + "\n")
        )
        
    except Exception as e:
        logger.error(f"Ошибка при записи лога: {e}")

async def show_logs_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает список всех лог-файлов для администратора"""
    user_id = update.effective_user.id
    message = update.message if update.message else update.callback_query.message
    
    if user_id != ADMIN_USER_ID:
        if update.callback_query:
            await update.callback_query.answer("❌ Доступ запрещен", show_alert=True)
        else:
            await message.reply_text("❌ Эта команда доступна только администратору.")
        return
    
    # Получаем все .txt файлы в папке логов
    log_files = list(LOGS_DIR.glob("*.txt"))
    
    if not log_files:
        await message.reply_text("📭 В папке логов нет файлов.")
        return
    
    # Сортируем по времени изменения (новые вверху)
    log_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    
    # Формируем сообщение со списком файлов
    message_text = "📋 <b>СПИСОК ЛОГОВ</b>\n\nВыберите файл для просмотра:\n\n"
    
    # Создаем inline-кнопки для каждого файла
    buttons = []
    for log_file in log_files[:20]:  # Ограничиваем первыми 20 файлами для удобства
        filename = log_file.name
        file_size = log_file.stat().st_size / 1024  # в КБ
        modified = time.strftime('%Y-%m-%d %H:%M', time.localtime(log_file.stat().st_mtime))
        
        # Отображаем имя файла и базовую информацию
        message_text += f"📁 <code>{filename}</code>\n"
        message_text += f"   └─ {file_size:.1f} КБ | {modified}\n\n"
        
        # Кнопка для выбора файла (используем только имя файла, без пути)
        buttons.append([
            InlineKeyboardButton(
                f"{filename} ({file_size:.1f} КБ)",
                callback_data=f"send_logfile_{filename}"
            )
        ])
    
    if len(log_files) > 20:
        message_text += f"\n<i>... и ещё {len(log_files) - 20} файлов</i>"
    
    # Кнопка закрытия
    buttons.append([InlineKeyboardButton("❌ Закрыть", callback_data="close_logs")])
    
    reply_markup = InlineKeyboardMarkup(buttons)
    await message.reply_text(message_text, reply_markup=reply_markup, parse_mode="HTML")
    logger.info(f"[LOGS] Админ {user_id} запросил список логов. Найдено файлов: {len(log_files)}")

async def send_logfile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет исходный лог-файл администратору"""
    query = update.callback_query
    await query.answer()
    
    if update.effective_user.id != ADMIN_USER_ID:
        await query.answer("❌ Доступ запрещен", show_alert=True)
        return
    
    data = query.data
    if not data.startswith("send_logfile_"):
        return
    
    # Извлекаем имя файла из callback_data
    filename = data[len("send_logfile_"):]
    
    # Проверка безопасности: разрешаем только .txt файлы из папки логов
    if not filename.endswith(".txt") or ".." in filename or "/" in filename or "\\" in filename:
        await query.edit_message_text("❌ Некорректное имя файла.")
        logger.warning(f"[SECURITY] Попытка доступа к файлу с некорректным именем: {filename}")
        return
    
    log_path = LOGS_DIR / filename
    
    # Проверяем существование файла
    if not log_path.exists():
        await query.edit_message_text(f"❌ Файл {filename} не найден.")
        logger.warning(f"[LOGS] Файл не найден: {log_path}")
        return
    
    try:
        # Отправляем исходный файл
        with open(log_path, "rb") as file:
            await query.message.reply_document(
                document=file,
                filename=filename,
                caption=f"📄 <b>Исходный лог-файл</b>\n\nИмя: <code>{filename}</code>\nРазмер: {log_path.stat().st_size / 1024:.1f} КБ",
                parse_mode="HTML"
            )
        
        # Удаляем сообщение со списком
        await query.delete_message()
        logger.info(f"[LOGS] Админ {update.effective_user.id} получил файл: {filename}")
        
    except Exception as e:
        logger.error(f"[LOGS] Ошибка при отправке файла {filename}: {e}", exc_info=True)
        await query.edit_message_text(
            f"❌ Ошибка при отправке файла {filename}. Проверьте права доступа."
        )

async def close_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Закрывает интерфейс просмотра логов"""
    query = update.callback_query
    await query.answer()
    await query.delete_message()
    logger.info(f"[LOGS] Админ {update.effective_user.id} закрыл список логов")

#ВСЁ ДЛЯ ВИКТОРИНЫ

async def add_question_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    message = update.message if update.message else update.callback_query.message
    
    if user_id != ADMIN_USER_ID:
        if update.callback_query:
            await update.callback_query.answer("❌ Доступ запрещен", show_alert=True)
        else:
            await message.reply_text("❌ У вас нет прав.")
        return

    context.user_data.pop("state", None)
    context.user_data.pop("question_data", None)
    
    await message.reply_text("📝 Введите текст вопроса:")
    context.user_data["state"] = ADD_QUESTION
    context.user_data["question_data"] = {}

def update_score(user_id, name, points):
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()

    if result:
        cursor.execute("UPDATE users SET score = score + ? WHERE user_id = ?", (points, user_id))
    else:
        cursor.execute("INSERT INTO users (user_id, name, score) VALUES (?, ?, ?)", (user_id, name, points))

    conn.commit()
    conn.close()

def get_top_players(limit=5):
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()

    cursor.execute("SELECT name, score FROM users ORDER BY score DESC LIMIT ?", (limit,))
    top = cursor.fetchall()

    conn.close()
    return top

def add_question(q_text, options, correct):
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO questions (question, option1, option2, option3, option4, answer)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (q_text, *options, correct))

    conn.commit()
    conn.close()

def get_random_question():
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM questions ORDER BY RANDOM() LIMIT 1")
    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "id": row[0],
            "question": row[1],
            "options": [row[2], row[3], row[4], row[5]], 
            "answer": row[6]  
        }
    else:
        return None

def get_all_questions():
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, question, option1, option2, option3, option4, answer FROM questions ORDER BY id")
    questions = cursor.fetchall()
    conn.close()
    return questions

def delete_question(question_id):
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    conn.commit()
    conn.close()

async def view_questions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для просмотра всех вопросов (только для админа)"""
    user_id = update.effective_user.id
    message = update.message if update.message else update.callback_query.message
    
    if user_id != ADMIN_USER_ID:
        if update.callback_query:
            await update.callback_query.answer("❌ Доступ запрещен", show_alert=True)
        else:
            await message.reply_text("❌ Эта команда доступна только администратору.")
        return

    questions = get_all_questions()
    
    if not questions:
        await message.reply_text("📭 В базе данных нет вопросов.")
        return

    # Формируем сообщение со всеми вопросами
    message_text = "📋 Все вопросы в базе данных:\n\n"
    for q in questions:
        q_id, question, opt1, opt2, opt3, opt4, answer = q
        options = [opt1, opt2, opt3, opt4]
        options_text = "\n".join([f"{i+1}. {opt}" for i, opt in enumerate(options) if opt])
        
        message_text += (
            f"ID: {q_id}\n"
            f"❓ {question}\n"
            f"{options_text}\n"
            f"✅ Ответ: {answer}\n"
            f"{'─' * 30}\n"
        )
    
    # Разбиваем длинное сообщение на части (лимит Telegram - 4096 символов)
    max_length = 4000
    if len(message_text) > max_length:
        parts = [message_text[i:i+max_length] for i in range(0, len(message_text), max_length)]
        for part in parts:
            await message.reply_text(part)
    else:
        await message.reply_text(message_text)
    
    # Добавляем подсказку для удаления
    await message.reply_text(
        "ℹ️ Чтобы удалить вопрос, используйте команду:\n"
        "`/delete_question <ID>`\n"
        "Пример: `/delete_question 5`",
        parse_mode="Markdown"
    )

async def delete_question_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("❌ Эта команда доступна только администратору.")
        return

    if not context.args:
        await update.message.reply_text("UsageId: `/delete_question <ID вопроса>`", parse_mode="Markdown")
        return

    try:
        question_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ ID вопроса должен быть числом!")
        return

    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT question FROM questions WHERE id = ?", (question_id,))
    result = cursor.fetchone()
    conn.close()

    if not result:
        await update.message.reply_text(f"❌ Вопрос с ID {question_id} не найден!")
        return

    delete_question(question_id)
    
    await update.message.reply_text(
        f"✅ Вопрос ID {question_id} успешно удален!\n"
        f"Текст вопроса: {result[0]}"
    )
    
    logger.info(f"[ADMIN] Вопрос ID {question_id} удален администратором {update.effective_user.id}")

#рандомный мем получение
def get_random_meme():
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT path, tag FROM memes ORDER BY RANDOM() LIMIT 1")
        result = cursor.fetchone()
        
        if result:
            path, author = result
            if os.path.exists(path):
                return {"path": path, "author": author}
            else:
                cursor.execute("DELETE FROM memes WHERE path = ?", (path,))
                conn.commit()
                logger.warning(f"Файл {path} не найден. Запись удалена из БД.")
                return None
        return None
    finally:
        conn.close()

async def show_memes_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()  
    
    MEMES_DIR = "memes"
    
    IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')
    
    folder_count = 0
    db_count = 0
    mismatched_files = 0
    
    try:
        if os.path.exists(MEMES_DIR) and os.path.isdir(MEMES_DIR):
            all_files = os.listdir(MEMES_DIR)
            image_files = [
                f for f in all_files 
                if f.lower().endswith(IMAGE_EXTENSIONS) and os.path.isfile(os.path.join(MEMES_DIR, f))
            ]
            folder_count = len(image_files)
        else:
            await update.message.reply_text(
                "⚠️ Папка `memes` не существует!\n"
                "Создайте её в корне проекта или создайте первый мем через бота."
            )
            return

        conn = sqlite3.connect("bot.db")
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM memes")
        db_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT path FROM memes")
        db_paths = [row[0] for row in cursor.fetchall()]
        
        for db_path in db_paths:
            if not os.path.exists(db_path):
                mismatched_files += 1
        
        conn.close()

        response = (
            f"🧮 Статистика мемов:\n\n"
            f"📁 Файлов в папке memes: {folder_count}\n"
            f"🗃️ Записей в базе данных: {db_count}\n"
        )
        
        if mismatched_files > 0:
            response += (
                f"\n⚠️ Несоответствий: {mismatched_files}\n"
                f"Некоторые файлы из базы отсутствуют на диске.\n"
                f"Используйте /clean_memes для очистки (только для админа)."
            )
        
        emojis = ["🎉", "🔥", "😎", "💎", "🚀"]
        if folder_count > 0:
            response += f"\n\n{random.choice(emojis)} Самый свежий мем можно получить через кнопку '🎲 Случайный Мем' в меню!"
        
        await update.message.reply_text(response) 

    except Exception as e:
        logger.error(f"Ошибка в команде /memes: {e}")
        await update.message.reply_text(
            "💥 Произошла ошибка при подсчёте мемов. Попробуйте позже."
        )

async def clean_memes_db(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для очистки БД от битых записей мемов (только для админа)"""
    # Определяем, откуда пришёл вызов: из команды или callback
    user_id = update.effective_user.id
    message = update.message if update.message else update.callback_query.message
    
    if user_id != ADMIN_USER_ID:
        if update.callback_query:
            await update.callback_query.answer("❌ Доступ запрещен", show_alert=True)
        else:
            await message.reply_text("❌ Эта команда доступна только администратору.")
        return
    
    # Показываем текущую статистику перед очисткой
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()
    
    # Общее количество записей
    cursor.execute("SELECT COUNT(*) FROM memes")
    total_records = cursor.fetchone()[0]
    
    # Количество несуществующих файлов
    cursor.execute("SELECT id, path FROM memes")
    records = cursor.fetchall()
    missing_files = [(record_id, path) for record_id, path in records if not os.path.exists(path)]
    missing_count = len(missing_files)
    
    conn.close()
    
    # Если нет битых записей
    if missing_count == 0:
        await message.reply_text(
            "✅ База данных чиста!\n"
            f"Всего мемов: {total_records}\n"
            "Нет записей с отсутствующими файлами."
        )
        return
    
    # Формируем сообщение с деталями для подтверждения
    confirmation_text = (
        "⚠️ <b>НАЙДЕНЫ БИТЫЕ ЗАПИСИ В БАЗЕ ДАННЫХ</b>\n\n"
        f"📁 Всего записей: {total_records}\n"
        f"❌ Отсутствующих файлов: {missing_count}\n\n"
        "<b>Примеры отсутствующих файлов:</b>\n"
    )
    
    # Показываем до 5 примеров для наглядности
    examples = missing_files[:5]
    for record_id, path in examples:
        confirmation_text += f"• ID {record_id}: `{os.path.basename(path)}`\n"
    
    if missing_count > 5:
        confirmation_text += f"\n... и еще {missing_count - 5} файлов"
    
    confirmation_text += (
        "\n\n<b>Подтвердите очистку:</b>\n"
        "Отправьте `confirm` чтобы удалить эти записи\n"
        "Или `/cancel` чтобы отменить"
    )
    
    # Сохраняем данные для подтверждения
    context.user_data["clean_memes_pending"] = True
    context.user_data["missing_files"] = missing_files
    
    await message.reply_text(confirmation_text, parse_mode="HTML")
    logger.info(f"[CLEAN_MEMES] Админ {user_id} инициировал проверку. Найдено {missing_count} битых записей")

async def confirm_clean_memes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("❌ Эта команда доступна только администратору.")
        return
    
    if not context.user_data.get("clean_memes_pending", False):
        await update.message.reply_text("ℹ️ Нет активной операции очистки для подтверждения. Сначала выполните /clean_memes")
        return
    
    if update.message.text.strip().lower() != "confirm":
        await update.message.reply_text("❌ Неверная команда подтверждения. Отправьте `confirm` для подтверждения очистки.", parse_mode="Markdown")
        return
    
    missing_files = context.user_data.get("missing_files", [])
    
    if not missing_files:
        await update.message.reply_text("❌ Нет записей для удаления.")
        context.user_data.clear()
        return
    
    try:
        conn = sqlite3.connect("bot.db")
        cursor = conn.cursor()
        
        deleted_count = 0
        deleted_ids = []
        
        for record_id, path in missing_files:
            cursor.execute("DELETE FROM memes WHERE id = ?", (record_id,))
            deleted_count += 1
            deleted_ids.append(record_id)
            logger.info(f"[CLEAN_MEMES] Удалена запись ID {record_id} с отсутствующим файлом: {path}")
        
        conn.commit()
        conn.close()
        
        report = (
            "✅ <b>ОЧИСТКА ЗАВЕРШЕНА</b>\n\n"
            f"🗑️ Удалено записей: {deleted_count}\n"
            f"📁 Осталось в базе: {get_memes_count()}\n\n"
            "<b>Удаленные ID:</b>\n"
        )
        
        id_groups = [deleted_ids[i:i+10] for i in range(0, len(deleted_ids), 10)]
        for group in id_groups:
            report += f"• {', '.join(map(str, group))}\n"
        
        report += (
            "\nℹ️ База данных теперь синхронизирована с файловой системой.\n"
            "Это улучшит производительность и предотвратит ошибки при отправке мемов."
        )
        
        await update.message.reply_text(report, parse_mode="HTML")
        logger.info(f"[CLEAN_MEMES] Успешно удалено {deleted_count} битых записей администратором {update.effective_user.id}")
        
    except Exception as e:
        logger.error(f"[CLEAN_MEMES] Ошибка при очистке: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ Произошла ошибка при очистке базы данных. Проверьте логи."
        )
    
    finally:
        context.user_data.clear()

async def add_meme_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для начала добавления мема (только для админа)"""
    user_id = update.effective_user.id
    message = update.message if update.message else update.callback_query.message
    
    if user_id != ADMIN_USER_ID:
        if update.callback_query:
            await update.callback_query.answer("❌ Доступ запрещен", show_alert=True)
        else:
            await message.reply_text("❌ Эта команда доступна только администратору.")
        return
    
    # Сбрасываем предыдущие состояния
    context.user_data.clear()
    
    await message.reply_text(
        "🖼️ <b>РЕЖИМ ДОБАВЛЕНИЯ МЕМА</b>\n\n"
        "Отправьте фото для добавления в галерею.\n"
        "Подпись к фото будет использована как автор (или ваше имя, если подписи нет).\n\n"
        "ℹ️ Вы можете добавить несколько мемов подряд.\n"
        "Отправьте /cancel чтобы выйти из режима.",
        parse_mode="HTML"
    )
    context.user_data["state"] = ADD_MEME_PHOTO
    logger.info(f"[ADD_MEME] Админ {user_id} активировал режим добавления мемов")

async def handle_add_meme_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("add_meme_mode", False) or context.user_data.get("state") != ADD_MEME_PHOTO:
        logger.debug(f"[ADD_MEME] Игнорируем фото - режим не активен. Состояние: {context.user_data}")
        return
    
    if update.effective_user.id != ADMIN_USER_ID:
        logger.warning(f"[ADD_MEME] Не админ {update.effective_user.id} пытается добавить мем")
        await update.message.reply_text("❌ У вас нет прав для этого действия.")
        context.user_data.clear()
        return
    
    if not update.message.photo:
        logger.debug(f"[ADD_MEME] Получен не фото (тип: {update.message.effective_attachment})")
        await update.message.reply_text("⚠️ Пожалуйста, отправьте фото (не документ/стикер).")
        return
    
    logger.info(f"[ADD_MEME] Получено фото в режиме добавления мема. Состояние: {context.user_data}")
    
    try:
        photo = update.message.photo[-1] 
        file = await photo.get_file()
        
        MEMES_DIR = "memes"
        Path(MEMES_DIR).mkdir(exist_ok=True)
        
        caption = update.message.caption or ""
        user = update.effective_user
        author = caption.strip() if caption else (
            f"@{user.username}" if user.username else user.first_name or f"user_{user.id}"
        )
        
        timestamp = int(time.time())
        unique_id = uuid.uuid4().hex[:6]
        sanitized_author = re.sub(r'[\\/*?:"<>|\s]', '_', author.replace("@", ""))
        filename = f"admin_{sanitized_author}_{timestamp}_{unique_id}.jpg"
        filepath = os.path.join(MEMES_DIR, filename)
        
        await file.download_to_drive(filepath)
        logger.info(f"[ADD_MEME] Файл сохранен: {filepath}")
        
        conn = sqlite3.connect("bot.db")
        cursor = conn.cursor()
        cursor.execute("INSERT INTO memes (path, tag) VALUES (?, ?)", (filepath, author))
        conn.commit()
        conn.close()
        
        file_size = os.path.getsize(filepath) / 1024  
        await update.message.reply_photo(
            photo=filepath,
            caption=(
                f"✅ <b>Мем успешно добавлен!</b>\n\n"
                f"🎭 Автор: {author}\n"
                f"📁 Файл: <code>{filename}</code>\n"
                f"📏 Размер: {file_size:.1f} КБ\n\n"
                f"📊 Всего мемов: {get_memes_count()}\n\n"
                "ℹ️ Чтобы добавить следующий мем, отправьте фото.\n"
                "Напишите /cancel чтобы выйти из режима."
            ),
            parse_mode="HTML"
        )
        logger.info(f"[ADD_MEME] Админ {user.id} добавил мем: {filepath} | Автор: {author}")
        
        context.user_data["state"] = ADD_MEME_PHOTO
        context.user_data["add_meme_mode"] = True
        logger.info(f"[ADD_MEME] Состояние обновлено после добавления. Состояние: {context.user_data}")

        return
        
    except Exception as e:
        logger.error(f"[ADD_MEME] Ошибка при добавлении: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ Произошла ошибка при сохранении мема. Попробуйте снова."
        )
        if 'filepath' in locals() and os.path.exists(filepath):
            os.remove(filepath)
            logger.info(f"[CLEANUP] Удален битый файл: {filepath}")
        context.user_data.clear()

async def cancel_operation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data:
        context.user_data.pop("add_meme_mode", None)
        context.user_data.pop("state", None)
        
        await update.message.reply_text("❌ Режим добавления мемов отменен.")
        logger.info(f"[CANCEL] Админ {update.effective_user.id} вышел из режима добавления мемов")
    else:
        await update.message.reply_text("ℹ️ Нет активных операций для отмены.")

def get_memes_count():
    """Вспомогательная функция для подсчета мемов"""
    conn = sqlite3.connect("bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM memes")
    count = cursor.fetchone()[0]
    conn.close()
    return count

# постоянная клавиатура внизу экрана
bottom_keyboard = ReplyKeyboardMarkup(
    [
        [KeyboardButton("🎲 Случайный Мем"), KeyboardButton("🖼️ Создать Мем")],
        [KeyboardButton("❓ Викторина"), KeyboardButton("👑 Топ Игроков")],
        [KeyboardButton("⁉️ Все команды")]
    ],
    resize_keyboard=True,
    one_time_keyboard=False
)

# КОМАНДЫ

#start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    
    user_id = update.effective_user.id
    with sqlite3.connect("bot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO subscribers (user_id) VALUES (?)", (user_id,))
        conn.commit()

    await update.message.reply_text(
        "Ты подписан на рассылку!\n\n"
        "Выбери действие из меню ниже:",
        reply_markup=bottom_keyboard
    )

#help
async def help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    text = (
        "Вот что я умею:\n"
        "/start - поздороваться\n"
        "/help - показать это сообщение\n"
        "/menu - открыть меню\n"
        "/top - топ игроков\n"
        "/memes - колличество мемов на текущий момент\n"
        "Cкоро будет больше команд\n"
        "\n"
        "\n"
        "\n"
        "\n"
        "\n"
        "Команды админа:\n"
        "/admenu - админ меню\n"
        "/clean_memes - очистить БД от битых записей\n"
        "/addq - добавить вопрос\n"
        "/view_questions - посмотреть все вопросы\n"
        "/delete_question <ID> - удалить вопрос\n"
        "/addmeme - добавление мемов\n"
        "/clean_memes - удаление пустых мемов\n"
        "/logs - получить список логов пользователей\n"
        "/cancel - отмена операции\n"
    )
    await update.message.reply_text(text)

#top
async def top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    top_players = get_top_players()

    if not top_players:
        await update.message.reply_text("Пока никто не набрал очков((")
        return

    text = "топ игроков:\n\n"
    for i, (name, score) in enumerate(top_players, start=1):
        text += f"{i}. {name} - {score} очков\n"

    await update.message.reply_text(text)

async def send_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = get_random_question()
    if not q:
        await update.message.reply_text("🤷‍♂️ В базе нет вопросов. Добавьте их через /addq")
        return

    context.user_data["correct_answer"] = q["answer"]

    buttons = [
        InlineKeyboardButton(opt, callback_data=f"answer_{opt}")
        for opt in q["options"]
        if opt  
    ]
    
    if not buttons:
        await update.message.reply_text("⚠️ Вопрос не имеет вариантов ответа")
        return

    markup = InlineKeyboardMarkup.from_column(buttons)

    await update.message.reply_text(
        f"❓ {q['question']}",
        reply_markup=markup
    )
    logger.info(f"[QUIZ] Отправлен вопрос ID {q['id']} пользователю {update.effective_user.id}")

async def send_random_meme(update: Update, context: ContextTypes.DEFAULT_TYPE, is_inline=False):
    meme = get_random_meme()
    
    if not meme:
        message = "🤷‍♂️ В базе пока нет мемов. Создайте свой первый мем через кнопку '🖼️ Создать Мем'!"
        if is_inline:
            await update.callback_query.edit_message_text(message)
        else:
            await update.message.reply_text(message)
        return
    
    try:
        caption = f"🎭 Автор: {meme['author']}"
        with open(meme['path'], 'rb') as photo_file:
            if is_inline:
                await update.callback_query.message.reply_photo(photo=photo_file, caption=caption)
                await update.callback_query.answer()  
            else:
                await update.message.reply_photo(photo=photo_file, caption=caption)
                
        logger.info(f"[RANDOM_MEME] Отправлен мем: {meme['path']} от {meme['author']}")
    except Exception as e:
        logger.error(f"Ошибка при отправке мема {meme['path']}: {e}")
        conn = sqlite3.connect("bot.db")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM memes WHERE path = ?", (meme['path'],))
        conn.commit()
        conn.close()
        
        error_msg = "💥 Ошибка при отправке мема. Возможно, файл был удален. Попробуйте еще раз."
        if is_inline:
            await update.callback_query.edit_message_text(error_msg)
        else:
            await update.message.reply_text(error_msg)

async def handle_admin_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = context.user_data.get("state")
    if state not in [ADD_QUESTION, ADD_OPTION1, ADD_OPTION2, ADD_OPTION3, ADD_OPTION4, ADD_ANSWER]:
        return  

    if update.effective_user.id != ADMIN_USER_ID:
        logger.warning(f"[ADMIN] Не админ {update.effective_user.id} пытается использовать FSM")
        await update.message.reply_text("❌ У вас нет прав.")
        context.user_data.clear()
        return

    q_data = context.user_data.get("question_data", {})
    text = update.message.text.strip()

    if state == ADD_QUESTION:
        q_data["question"] = text
        context.user_data["question_data"] = q_data
        await update.message.reply_text("➡ Введите вариант 1:")
        context.user_data["state"] = ADD_OPTION1

    elif state == ADD_OPTION1:
        q_data["option1"] = text
        context.user_data["question_data"] = q_data
        await update.message.reply_text("➡ Введите вариант 2:")
        context.user_data["state"] = ADD_OPTION2

    elif state == ADD_OPTION2:
        q_data["option2"] = text
        context.user_data["question_data"] = q_data
        await update.message.reply_text("➡ Введите вариант 3:")
        context.user_data["state"] = ADD_OPTION3

    elif state == ADD_OPTION3:
        q_data["option3"] = text
        context.user_data["question_data"] = q_data
        await update.message.reply_text("➡ Введите вариант 4:")
        context.user_data["state"] = ADD_OPTION4

    elif state == ADD_OPTION4:
        q_data["option4"] = text
        context.user_data["question_data"] = q_data
        await update.message.reply_text(
            "✅ Варианты получены. Теперь введите правильный ответ (точно как в одном из вариантов):\n"
            f"1. {q_data['option1']}\n"
            f"2. {q_data['option2']}\n"
            f"3. {q_data['option3']}\n"
            f"4. {q_data['option4']}"
        )
        context.user_data["state"] = ADD_ANSWER

    elif state == ADD_ANSWER:
        options = [q_data["option1"], q_data["option2"], q_data["option3"], q_data["option4"]]
        if text not in options:
            await update.message.reply_text(
                "⚠ Ответ должен точно совпадать с одним из вариантов.\n"
                "Попробуйте ещё раз (скопируйте текст из списка):"
            )
            return

        q_data["answer"] = text

        add_question(
            q_data["question"],
            [q_data["option1"], q_data["option2"], q_data["option3"], q_data["option4"]],
            q_data["answer"]
        )

        await update.message.reply_text(
            "🎉 Вопрос успешно добавлен!\n\n"
            f"❓ {q_data['question']}\n"
            f"1️⃣ {q_data['option1']}\n"
            f"2️⃣ {q_data['option2']}\n"
            f"3️⃣ {q_data['option3']}\n"
            f"4️⃣ {q_data['option4']}\n"
            f"✅ Ответ: {q_data['answer']}"
        )

        context.user_data.clear()

async def handle_bottom_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("state", None)
    context.user_data.pop("question_data", None)
    
    text = update.message.text.strip() 
    
    if "🎲 Случайный Мем" in text:
        await send_random_meme(update, context)
    elif "🖼️ Создать Мем" in text:
        context.user_data.pop("wait_for_photo", None)
        context.user_data.pop("wait_for_text", None)
        
        await update.message.reply_text("Отправь мне картинку для мема")
        context.user_data["wait_for_photo"] = True
    elif "❓ Викторина" in text:
        await send_quiz(update, context)
    elif "👑 Топ Игроков" in text:
        await top(update, context) 
    elif "⁉️ Все команды" in text:
        await help(update, context)
    else:
        return

async def send_daily_meme(app_instance):
    with sqlite3.connect("bot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM subscribers")
        users = cursor.fetchall()

    meme_folder = "memes"

    if not os.path.exists(meme_folder):
        logger.warning("Папка memes не существует")
        return

    meme_files = [f for f in os.listdir(meme_folder) if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif'))]

    if not meme_files:
        logger.warning("Нет мемов для отправки")
        return

    random_meme = random.choice(meme_files)

    for (user_id,) in users:
        try:
            with open(os.path.join(meme_folder, random_meme), "rb") as photo_file:
                await app_instance.bot.send_photo(chat_id=user_id, photo=photo_file)
        except Exception as e:
            logger.error(f"Ошибка при отправке мема пользователю {user_id}: {e}")

async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text.lower()

    if "привет" in user_text:
        await update.message.reply_text("Привет крутой писюнчик!")
    else:
        await update.message.reply_text(f"🤔 Я не понимаю команду '{user_text}'. Нажмите /help для помощи.")

#кнопки
keyboard = [
    [InlineKeyboardButton("🎲 Случайный Мем", callback_data="random_meme"),
     InlineKeyboardButton("🖼️ Создать Мем", callback_data="create_meme")],
    [InlineKeyboardButton("❓ Викторина", callback_data="quiz"),
     InlineKeyboardButton("👑 Топ Игроков", callback_data="top")]
]

menu = InlineKeyboardMarkup(keyboard)

async def admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Открывает админ-меню"""
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("❌ Эта команда доступна только администратору.")
        return
    
    # Очищаем состояние
    context.user_data.clear()
    
    keyboard = [
        [InlineKeyboardButton("🗑 Очистка мемов", callback_data=CLEAN_MEMES),
         InlineKeyboardButton("🖼️ Добавить мем", callback_data=ADD_MEME)],
        [InlineKeyboardButton("❓ Добавить вопрос", callback_data=ADD_QUESTION),
         InlineKeyboardButton("👁️ Просмотр вопросов", callback_data=VIEW_QUESTIONS)],
        [InlineKeyboardButton("📜 Логи пользователей", callback_data=VIEW_LOGS)]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "👨‍💻 <b>АДМИН МЕНЮ</b>\n\nВыбери действие:",
        reply_markup=reply_markup,
        parse_mode="HTML"
    )
    logger.info(f"[ADMIN_MENU] Админ {update.effective_user.id} открыл админ-меню")

async def handle_admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопок админ-меню"""
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == CLEAN_MEMES:
        await clean_memes_db(update, context)
    elif data == ADD_MEME:
        await add_meme_start(update, context)
    elif data == ADD_QUESTION:
        await add_question_start(update, context)
    elif data == VIEW_QUESTIONS:
        await view_questions(update, context)
    elif data == VIEW_LOGS:
        await show_logs_list(update, context)
    else:
        await query.edit_message_text("❌ Неизвестная команда.")
        logger.warning(f"[ADMIN_MENU] Неизвестный callback: {data}")

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Выбери что хочешь сделать:",
        reply_markup=menu
    )

async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "random_meme":
        await send_random_meme(update, context, is_inline=True)
    elif data == "create_meme":
        await query.edit_message_text("Отправь мне картинку для мема")
        context.user_data["wait_for_photo"] = True
    elif data == "quiz":
        await send_quiz_from_inline(update, context) 
    elif data == "top":
        top_players = get_top_players()

        if not top_players:
            await query.edit_message_text("Пока никто не набрал очков((")
            return

        text = "топ игроков:\n\n"
        for i, (name, score) in enumerate(top_players, start=1):
            text += f"{i}. {name} - {score} очков\n"

        await query.edit_message_text(text)
    elif data.startswith("answer_"):
        await check_answer(update, context, data)

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if "state" in context.user_data and not context.user_data.get("add_meme_mode", False):
        context.user_data.clear()
        logger.info("[RESET] Сброшены все состояния из-за получения фото")
    
    if not context.user_data.get("wait_for_photo"):
        await update.message.reply_text("Сначала нажмите '🖼️ Создать Мем' в меню")
        return

    if not update.message.photo:
        await update.message.reply_text("Пожалуйста, отправь фото.")
        return

    photo = update.message.photo[-1]
    file = await photo.get_file()

    os.makedirs("temp", exist_ok=True)
    await file.download_to_drive("temp/meme.jpg")

    context.user_data["wait_for_photo"] = False
    context.user_data["wait_for_text"] = True

    await update.message.reply_text("Фото получено. Напиши текст для него.")

async def handle_meme_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    
    if not context.user_data.get("wait_for_text"):
        return

    text = update.message.text or ""
    input_image_path = "temp/meme.jpg"
    
    MEMES_DIR = "memes"
    Path(MEMES_DIR).mkdir(exist_ok=True)
    
    user = update.message.from_user
    raw_username = user.first_name or f"user_{user.id}"
    
    sanitized_name = re.sub(r'[\\/*?:"<>|\s]', '_', raw_username)  
    sanitized_name = re.sub(r'_+', '_', sanitized_name)      
    sanitized_name = sanitized_name.strip('_')[:30]         
    if not sanitized_name:
        sanitized_name = f"user_{user.id}"
    
    timestamp = int(time.time())
    unique_id = uuid.uuid4().hex[:6]
    unique_filename = f"meme_{sanitized_name}_{timestamp}_{unique_id}.jpg"
    output_path = os.path.join(MEMES_DIR, unique_filename)
    
    if not os.path.exists(input_image_path):
        await update.message.reply_text("❌ Фото не найдено. Попробуйте начать заново: нажмите '🖼️ Создать Мем'.")
        context.user_data.clear()
        return

    try:
        img = Image.open(input_image_path)
        orig_mode = img.mode
        width, height = img.size
        logger.info(f"[MEME] Обработка изображения: mode={orig_mode}, size=({width},{height})")

        if img.mode not in ("RGBA", "RGB"):
            img = img.convert("RGBA")

        text_layer = Image.new("RGBA", img.size, (255,255,255,0))
        draw = ImageDraw.Draw(text_layer)

        font_path = "Impact.ttf"
        font_size = max(28, int(width * 0.10))
        try:
            font = ImageFont.truetype(font_path, size=font_size)
        except Exception as e:
            logger.warning(f"Не удалось загрузить шрифт: {e}, используем стандартный")
            font = ImageFont.load_default()

        max_text_width = int(width * 0.9)
        words = text.split()
        lines = []
        if words:
            line = ""
            for w in words:
                test = line + " " + w if line else w
                bbox = draw.textbbox((0,0), test, font=font)
                test_w = bbox[2] - bbox[0]
                if test_w <= max_text_width:
                    line = test
                else:
                    if line:
                        lines.append(line)
                    line = w
            if line:
                lines.append(line)
        else:
            lines = [""]

        line_height = draw.textbbox((0,0), "Ay", font=font)[3]
        total_text_height = line_height * len(lines)
        margin = int(width * 0.03)
        y = height - total_text_height - margin

        outline_range = max(1, int(font_size * 0.06))
        for i, line in enumerate(lines):
            line_width = draw.textbbox((0,0), line, font=font)[2]
            line_x = (width - line_width) // 2
            line_y = y + i * line_height

            for dx in range(-outline_range, outline_range + 1):
                for dy in range(-outline_range, outline_range + 1):
                    if dx == 0 and dy == 0:
                        continue
                    draw.text((line_x + dx, line_y + dy), line, font=font, fill=(0,0,0,255))

            draw.text((line_x, line_y), line, font=font, fill=(255,255,255,255))

        combined = Image.alpha_composite(img.convert("RGBA"), text_layer)
        final = combined.convert("RGB")
        final.save(output_path, format="JPEG", quality=95, optimize=True)

        relative_path = os.path.join(MEMES_DIR, unique_filename)
        conn = sqlite3.connect("bot.db")
        cursor = conn.cursor()
        cursor.execute("INSERT INTO memes (path, tag) VALUES (?, ?)", (relative_path, sanitized_name))
        conn.commit()
        conn.close()

        with open(output_path, "rb") as photo_file:
            await update.message.reply_photo(photo=photo_file, caption=f"✅ Мем от @{user.username or sanitized_name} готов!")

        context.user_data.pop("wait_for_text", None)
        context.user_data.pop("wait_for_photo", None)
        logger.info(f"[MEME] Мем успешно сохранен: {relative_path}")

    except Exception as e:
        logger.exception("❌ Ошибка при создании мема")
        await update.message.reply_text("💥 Произошла ошибка при создании мема. Попробуйте снова.")
        context.user_data.clear()
    finally:
        if os.path.exists(input_image_path):
            os.remove(input_image_path)
            logger.info(f"[CLEANUP] Временный файл удален: {input_image_path}")

async def send_quiz_from_inline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Для InlineKeyboard"""
    q = get_random_question()
    if not q:
        await update.callback_query.edit_message_text("Нет вопросов в базе.")
        return

    context.user_data["correct_answer"] = q["answer"]

    buttons = [
        InlineKeyboardButton(opt, callback_data=f"answer_{opt}")
        for opt in q["options"]
    ]
    markup = InlineKeyboardMarkup.from_column(buttons)

    await update.callback_query.edit_message_text(
        q["question"],
        reply_markup=markup
    )

async def check_answer(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    query = update.callback_query
    selected = data.replace("answer_", "")
    correct = context.user_data.get("correct_answer")

    if not correct:
        await query.edit_message_text("❌ Сессия викторины истекла. Начните заново.")
        return

    if selected == correct:
        user_id = query.from_user.id
        name = query.from_user.first_name
        update_score(user_id, name, 10)
        await query.edit_message_text(f"✅ Правильно, бля! +10 очков")
    else:
        await query.edit_message_text(f"❌ Даун. Правильный ответ: {correct}")
    
    context.user_data.pop("correct_answer", None)

init_db()

async def on_startup(app):
    await app.bot.delete_webhook(drop_pending_updates=True)
    
    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_daily_meme, CronTrigger(hour="*/2"), args=(app,))
    scheduler.start()
    logger.info("🔁 Scheduler запущен!")

app = ApplicationBuilder().token(BOT_TOKEN).build()

app.post_init = on_startup

app.add_handler(MessageHandler(filters.ALL, debug_all), group=-1)

app.add_handler(CommandHandler("start", start), group=0)
app.add_handler(CommandHandler("help", help), group=0)
app.add_handler(CommandHandler("menu", menu_handler), group=0)
app.add_handler(CommandHandler("admenu", admin_menu), group=0)
app.add_handler(CommandHandler("top", top), group=0)
app.add_handler(CommandHandler("addq", add_question_start), group=0)
app.add_handler(CommandHandler("memes", show_memes_count), group=0)
app.add_handler(CommandHandler("clean_memes", clean_memes_db), group=0)
app.add_handler(CommandHandler("view_questions", view_questions), group=0)
app.add_handler(CommandHandler("delete_question", delete_question_command), group=0)
app.add_handler(CommandHandler("addmeme", add_meme_start), group=0)
app.add_handler(CommandHandler("logs", show_logs_list), group=0)
app.add_handler(CommandHandler("cancel", cancel_operation), group=0)
app.add_handler(
    MessageHandler(
        filters.TEXT & filters.ChatType.PRIVATE & filters.Regex(r'^confirm$'),
        confirm_clean_memes
    ),
    group=2
)

app.add_handler(CallbackQueryHandler(
    send_logfile,
    pattern="^send_logfile_"
), group=5)

app.add_handler(CallbackQueryHandler(
    close_logs,
    pattern="^close_logs$"
), group=5)

app.add_handler(CallbackQueryHandler(handle_admin_menu, pattern=f"^{CLEAN_MEMES}|^{ADD_MEME}|^{ADD_QUESTION}|^{VIEW_QUESTIONS}|^{VIEW_LOGS}$"), group=5)

app.add_handler(MessageHandler(
    filters.TEXT & (~filters.COMMAND),
    handle_meme_text
), group=3)

app.add_handler(MessageHandler(
    filters.Text([
        "🎲 Случайный Мем", 
        "🖼️ Создать Мем", 
        "❓ Викторина", 
        "👑 Топ Игроков",
        "⁉️ Все команды"
    ]), 
    handle_bottom_menu
), group=2)

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_admin_input), group=1)
app.add_handler(MessageHandler(filters.ALL, log_user_activity), group=-4)
app.add_handler(CallbackQueryHandler(log_user_activity), group=-4)
app.add_handler(
    MessageHandler(
        filters.PHOTO & filters.ChatType.PRIVATE,
        handle_add_meme_photo
    ),
    group=1
)

app.add_handler(CallbackQueryHandler(handle_buttons), group=5)

app.add_handler(MessageHandler(filters.PHOTO, handle_photo), group=6)

if __name__ == "__main__":
    app.run_polling()