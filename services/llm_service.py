from openai import OpenAI
from config.settings import OPENAI_API_KEY, OPENAI_MODEL_GENERATOR

client = OpenAI(api_key=OPENAI_API_KEY)

def generate_text(system_prompt: str, user_prompt: str) -> str:
    """Отправляет запрос в OpenAI и возвращает текстовый ответ."""
    response = client.chat.completions.create(
        model=OPENAI_MODEL_GENERATOR,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.4, # Чуть меньше креатива, больше точности
    )
    return response.choices[0].message.content