from agents.kp_agent import generate_kp

test_brief = """
Клиент: ООО "Ромашка"
Задача: Нужен Telegram-бот для приема заявок на ремонт квартир.
Бюджет: до 150 000 рублей.
Сроки: нужен к концу месяца.
"""

if __name__ == "__main__":
    print("Отправляю бриф в OpenAI...")
    result = generate_kp(test_brief)
    print("\n" + "="*40 + "\n")
    print(result)
    print("\n" + "="*40)