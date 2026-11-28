import asyncio
import re
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes
from agents.kp_agent import generate_kp
from agents.checker_agent import check_document
from services.pdf_service import generate_pdf

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Я Docs Agent. Отправь мне бриф, и я сделаю КП!")

async def handle_brief(update: Update, context: ContextTypes.DEFAULT_TYPE):
    brief_text = update.message.text
    user_id = update.message.from_user.id
    
    await update.message.reply_text("⏳ Принял бриф. Запускаю процесс...")
    
    try:
        MAX_ITERATIONS = 3
        feedback = None
        final_score = 0
        final_kp_text = ""

        for attempt in range(MAX_ITERATIONS):
            await update.message.reply_text(f"🤖 Итерация {attempt + 1}/{MAX_ITERATIONS}: Генерирую текст...")
            kp_text = await asyncio.to_thread(generate_kp, brief_text, feedback)
            
            await update.message.reply_text("🔍 Проверяю качество...")
            check_result = await asyncio.to_thread(check_document, kp_text)
            score = check_result['score']
            issues = check_result['issues']
            
            final_score = score
            final_kp_text = kp_text

            if score >= 9:
                await update.message.reply_text(f"✅ Отлично! Оценка {score}/10. Замечаний нет.")
                break
            else:
                status_msg = f"⚠ Оценка {score}/10. Замечания:\n- " + "\n- ".join(issues)
                await update.message.reply_text(status_msg)
                feedback = "\n".join(issues)

        if final_score < 9:
            await update.message.reply_text(f"⚠ Достигнут лимит итераций. Отправляю лучший вариант (оценка {final_score}/10).")

        await update.message.reply_text("📄 Формирую PDF-файл...")
        
        # --- СУПЕР-ФИЛЬТР ---
        # 1. Удаляем все HTML-теги (включая атрибуты)
        final_kp_text = re.sub(r'<[^>]+>', ' ', final_kp_text)
        # 2. Оставляем ТОЛЬКО буквы, цифры, пробелы, переносы строк и базовую пунктуацию
        final_kp_text = re.sub(r'[^\w\s\.\,\;\:\-\|\#\(\)\"\'\/\n\r]', '', final_kp_text)
        # 3. Обрезаем до заголовка
        if "#" in final_kp_text:
            final_kp_text = final_kp_text[final_kp_text.find("#"):]
        
        filename = f"KP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        pdf_path = await asyncio.to_thread(generate_pdf, final_kp_text, filename)
        
        # --- ОТПРАВКА ---
        await asyncio.sleep(1)
        try:
            with open(pdf_path, "rb") as pdf_file:
                await update.message.reply_document(
                    document=pdf_file,
                    filename=filename,
                    caption=f"✅ Ваше КП готово! (Оценка {final_score}/10)"
                )
        except Exception as send_error:
            await update.message.reply_text(f"❌ Ошибка отправки файла: {send_error}")
            
    except Exception as e:
        await update.message.reply_text(f"❌ Общая ошибка: {e}")