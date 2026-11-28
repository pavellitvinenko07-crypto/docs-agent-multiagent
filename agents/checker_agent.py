import re
from services.llm_service import generate_text

def check_document(text: str) -> dict:
    issues = []
    score = 10

    # 1. Проверка разделов
    text_lower = text.lower()
    required_keywords = ["задача", "решение", "состав", "дополнительн", "следующие шаги"]
    for kw in required_keywords:
        if kw not in text_lower:
            issues.append(f"Отсутствует раздел: {kw}")
            score -= 2

    # 2. Проверка таблицы (ищем маркдаун-таблицу)
    if "|" not in text:
        issues.append("В документе нет правильной Markdown-таблицы стоимости")
        score -= 2

    # 3. Семантическая проверка (LLM)
    if score >= 8:
        system_prompt = "Ты — строгий редактор. Оцени текст коммерческого предложения от 1 до 10. Если нет грубых ошибок (отсутствие разделов, выдуманные факты), ставь 9 или 10. Мелкие стилистические недочеты не снижают оценку ниже 9. Верни ТОЛЬКО число."
        user_prompt = f"Оцени этот текст:\n\n{text}"
        try:
            llm_score_str = generate_text(system_prompt, user_prompt)
            match = re.search(r'\d+', llm_score_str)
            if match:
                llm_score = int(match.group())
                if llm_score < 9:
                    score = min(score, llm_score)
                    issues.append(f"LLM-редактор: есть смысловые недочеты (оценка {llm_score})")
        except Exception as e:
            issues.append(f"Ошибка LLM: {e}")

    return {"score": max(1, score), "issues": issues}