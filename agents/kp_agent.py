from services.llm_service import generate_text
import re

KP_SYSTEM_PROMPT = """
Ты — профессиональный менеджер по продажам. Напиши коммерческое предложение (КП).
СТРУКТУРА:
# КОММЕРЧЕСКОЕ ПРЕДЛОЖЕНИЕ
## 1. Задача и контекст
## 2. Предлагаемое решение
## 3. Состав работ, сроки и стоимость
## 4. Дополнительные опции
## 5. Следующие шаги

Для таблицы стоимости используй ТОЛЬКО Markdown-формат:
| Этап | Срок | Стоимость |
|---|---|---|
| Анализ | 2 недели | 100 000 руб. |
| Разработка | 4 недели | 400 000 руб. |

КАТЕГОРИЧЕСКИ НЕ ИСПОЛЬЗУЙ HTML-теги (никаких <table>, <tr>, <td>). Если ты используешь HTML, программа выдаст ошибку.
Если каких-то данных не хватает, пиши [УТОЧНИТЬ].
"""

def clean_html_tables(text: str) -> str:
    """Принудительно вычищает HTML-теги таблиц, если нейросеть их вставила."""
    # Заменяем HTML-теги на маркдаун-разделители
    text = text.replace("<table>", "").replace("</table>", "")
    text = text.replace("<tr>", "\n").replace("</tr>", "")
    text = text.replace("<td>", " | ").replace("</td>", "")
    text = text.replace("<th>", " | ").replace("</th>", "")
    
    # Удаляем любые оставшиеся HTML-теги
    text = re.sub(r'<[^>]+>', '', text)
    return text

def generate_kp(brief_text: str, feedback: str = None) -> str:
    print("[Agent KP] Генерирую коммерческое предложение...")
    user_prompt = f"Бриф клиента:\n{brief_text}"
    if feedback:
        user_prompt += f"\n\nВНИМАНИЕ! Исправь ошибки:\n{feedback}"
        
    raw_text = generate_text(KP_SYSTEM_PROMPT, user_prompt)
    
    # Очищаем возможный HTML-мусор перед отправкой на проверку
    clean_text = clean_html_tables(raw_text)
    return clean_text