# Инструкция по развёртыванию с нуля

> Цель: за 1 день поднять рабочего Telegram-бота, который генерит КП / договор / NDA по брифу менеджера.

---

## Шаг 0 — что нужно подготовить

1. **Логотип компании** в PNG, прозрачный фон (для шапки PDF)
2. **Реальный подписанный договор компании** в любом виде (PDF, docx) — оттуда выпиши все реквизиты. **Не доверяй цифрам из ТЗ** — там часто опечатки.
3. **Образец КП** (если есть) — для калибровки стиля промпта генератора
4. **Аккаунт Google** (для OpenAI) и **карта** (для пополнения баланса OpenAI)
5. **Доступ к Telegram** (создавать бота)
6. **Python 3.11+** установлен (на Mac: `brew install python@3.11`)

---

## Шаг 1 — Telegram-бот

1. В Telegram найди `@BotFather` → `/newbot`
2. Имя бота (отображается): любое (например, `Docs Agent`)
3. Username: должен заканчиваться на `bot` (например, `your_docs_bot`)
4. Получаешь токен — сохрани его в надёжное место (это твой `TELEGRAM_BOT_TOKEN`)

5. Узнай свой Chat ID:
   - Найди `@userinfobot` в Telegram
   - Напиши ему любое сообщение
   - Он покажет твой `id` — это `DIRECTOR_CHAT_ID` и пока `MANAGER_CHAT_IDS`

---

## Шаг 2 — OpenAI

1. Зарегистрируйся на https://platform.openai.com/
2. Пополни баланс минимум на $10 (для тестов хватит)
3. API Keys → Create new secret key → копируй (это `OPENAI_API_KEY`)
4. Хранение: на одну генерацию КП уходит ~$0.05–0.15 (зависит от длины брифа)

---

## Шаг 3 — структура проекта

```bash
mkdir -p docs-agent && cd docs-agent
mkdir -p config templates assets agents services bot database data scripts "Описание структуры"
```

Положи туда:
- `TZ.md` (из этого комплекта)
- `CLAUDE.md` (из этого комплекта, обнови блок «Текущий статус»)
- `README.md` (из этого комплекта)

Создай пустые служебные файлы:
```bash
touch agents/__init__.py services/__init__.py bot/__init__.py database/__init__.py config/__init__.py
```

---

## Шаг 4 — venv и зависимости

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

Создай `requirements.txt`:

```
openai>=2.41.0
python-telegram-bot==21.6
google-api-python-client==2.149.0
google-auth==2.35.0
google-auth-httplib2==0.2.0
google-auth-oauthlib>=1.2.0
weasyprint>=69.0
jinja2==3.1.4
python-dotenv==1.0.1
aiosqlite==0.20.0
markdown==3.7
python-docx>=1.1.0
pypdf>=4.0.0
```

Установи:

```bash
pip install -U pip
pip install -r requirements.txt
```

Системные либы для WeasyPrint:

**macOS:**
```bash
brew install pango cairo gdk-pixbuf libffi
```
В скриптах запуска используй: `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib python ...`

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf2.0-0
```

---

## Шаг 5 — .env

Создай `.env` в корне проекта:

```env
# Telegram
TELEGRAM_BOT_TOKEN=___ТУТ_ТОКЕН___
MANAGER_CHAT_IDS=___ID_МЕНЕДЖЕРА___
DIRECTOR_CHAT_ID=___ID_РУКОВОДИТЕЛЯ___

# OpenAI
OPENAI_API_KEY=___ТУТ_KEY___
OPENAI_MODEL_GENERATOR=gpt-4o
OPENAI_MODEL_CHECKER=gpt-4o

# Google Drive — опционально
GOOGLE_OAUTH_CLIENT_PATH=config/oauth_client.json
GOOGLE_OAUTH_TOKEN_PATH=config/google_token.json
GOOGLE_DRIVE_FOLDER_NAME=Docs_Архив

# База
DATABASE_PATH=data/docs.db
```

И `.gitignore`:

```
.env
SECRETS.md
config/oauth_client.json
config/google_token.json
config/google_credentials.json
data/*.db
data/*.db-journal
data/archive/
.venv/
__pycache__/
*.pyc
.DS_Store
```

---

## Шаг 6 — реквизиты компании

Создай `config/requisites.json` по образцу из TZ.md §11.

⚠ **КРИТИЧНО:** возьми цифры из **реального подписанного договора**, не из ТЗ. ИНН, ОГРН, КПП, банк, р/с, к/с, БИК — всё сверь.

Заполни также `legal_clauses` — фиксированные юридические значения для договоров.

---

## Шаг 7 — реализация по этапам

Открой `CLAUDE.md` и `TZ.md` в Claude Code и говори:

> «Прочитай CLAUDE.md и TZ.md. Беру роль Principal Engineer. Идём по этапу 1 ТЗ: инфраструктура. План → одобрение → код. Без явного "делай" не пиши код.»

Дальше ассистент сам построит план по этапам ТЗ.

### Ключевые точки контроля

1. **После этапа 1** — `python -m scripts.test_connections` должен показать все 3 зелёных (OpenAI, Telegram, Drive если делаешь).

2. **После этапа 2** — `python -m scripts.test_pdf` должен сгенерить 3 PDF (KP, Contract, NDA). Открой и посмотри визуально.

3. **После этапа 3** — `python -m scripts.test_pipeline kp` (и contract, nda) должны проходить на 10/10 или хотя бы 9/10. Если 7–8 — копай в валидаторы и регулярки (часто проблема в форматировании эталонной строки).

4. **После этапа 4** — `python -m bot.main` запускает бота, в Telegram пишешь `/start`, всё работает end-to-end.

---

## Шаг 8 — тонкая настройка

После того как пайплайн заработал, обычно нужно:

1. **Подкрутить регулярки в `structure_validator.py`** под форматирование твоих шаблонов (Jinja2 может выдавать «5 (5)» вместо «5 (пяти)» — учти в regex).
2. **Откалибровать промпт генератора КП** под реальный стиль компании (опираясь на образец КП).
3. **Добавить кастомные поля брифа** под специфику компании (виды продуктов, типы сценариев).

---

## Грабли (из реального опыта)

| Грабли | Решение |
|--------|---------|
| `weasyprint 62.x` → `AttributeError: 'super' object has no attribute 'transform'` | Обнови до `weasyprint>=69.0` |
| `openai 1.x` → `Client.__init__() got an unexpected keyword argument 'proxies'` | Обнови до `openai>=2.0` |
| Service Account → `storageQuotaExceeded` при upload в Drive | Service account не пишет в личный Drive. Используй OAuth (см. TZ.md §8) или Shared Drive (требует Workspace). |
| OAuth → «Доступ заблокирован: приложение не прошло проверку Google» | В OAuth consent screen → **Test users** → **+ Add** → впиши свой email |
| LLM-проверщик галлюцинирует «отсутствует подпись», хотя она есть | Не доверяй LLM детерминированные проверки. Переноси в код (regex). |
| LLM возвращает JSON с русскими ключами `оценка/замечания` | Используй OpenAI Structured Outputs (`response_format=json_schema`) — это гарантирует английские ключи. |
| zip с кириллическими именами файлов на macOS unzip | Распаковывай через Python `zipfile` (имена уже в UTF-8). |
| КП проходит проверку, но раздел 4 пропущен (нумерация 1-2-3-5) | В промпте генератора явно: «раздел 4 ОБЯЗАТЕЛЕН, если опций нет — фраза „не предусмотрено"». В проверщике — каноническая структура с 5 разделами. |
| БИК в ТЗ компании 9 цифр (вместо 9 валидных) | Все цифры реквизитов всегда сверяй с реальным подписанным договором. |
| Telegram `get_file` падает с TimedOut | `read_timeout=60, connect_timeout=20` + retry × 3 |

---

## Что отдать своему AI-ассистенту

Положи в корень проекта эти 3 файла из комплекта handoff:

1. `CLAUDE.md` — точка входа для ассистента
2. `README.md` — описание проекта
3. `TZ.md` — техническое задание

Дальше можно начинать с фразы:

> «Прочитай CLAUDE.md и TZ.md. Беру роль Principal Engineer для разработки этой системы. Текущий статус — пусто. Идём по этапам ТЗ. Перед каждым этапом — план → жди "делай" → потом код. Готов?»
