# Техническое задание — Docs Agent

> Мультиагентная система генерации КП, договоров и NDA.
> Версия учитывает реальный опыт разработки: гибридный проверщик, гибкий парсер брифа, отказ от Drive в пользу Telegram-доставки.

---

## 1. Общее описание

### 1.1 Цель

Автоматизировать подготовку коммерческих предложений и договоров компании. Менеджер шлёт бриф в Telegram-бот → система собирает документ → агент-проверщик оценивает качество → при ≥9/10 документ конвертируется в PDF и отправляется менеджеру файлом. При <9 — до 3 кругов доработки. После 3 кругов документ всё равно отправляется менеджеру с пометкой «нужна ручная проверка».

### 1.2 Документы

1. **КП** (коммерческое предложение) — основной документ продаж
2. **Договор оказания услуг** — основной договор с Приложением №1
3. **NDA** — соглашение о конфиденциальности перед аудитом
4. _(В будущем: оферта — структура аналогична договору)_

### 1.3 Приоритет реализации

КП → Договор → NDA → (потом) оферта

---

## 2. Архитектура

```
Менеджер (Telegram)
       │
       ▼
[Telegram-бот (handlers.py)]
       │  (текст / файл .txt/.md/.pdf/.docx)
       ▼
[Brief Parser (strict)] ──fallback──► [Brief Extractor (LLM)]
       │
       ▼
[Orchestrator] — управляет циклом до 3 итераций
       │
       ├──► [KP Agent] / [Contract Agent] / [NDA Agent]
       │           │
       │           ▼
       │   [LLM Service — OpenAI gpt-4o]
       │           │
       │           ▼  Markdown (через Jinja2-шаблон)
       │
       ▼
┌──────────── Гибридный проверщик ────────────┐
│                                              │
│  [requisites_validator]  — код, regex        │
│    └─ сверка реквизитов символ-в-символ     │
│                                              │
│  [structure_validator]   — код, regex        │
│    └─ наличие всех разделов и клауз         │
│                                              │
│  [checker_agent LLM]                         │
│    └─ только семантика                       │
│                                              │
└──────────────────────────────────────────────┘
       │
   score >= 9 ?
  ┌────┴────┐
  ▼         ▼
[PDF]    [Доработка] (итер++, до 3)
  │
  ▼
[Telegram: PDF файлом в чат]
  +
[Local archive: data/archive/YYYY-MM/]
```

---

## 3. Компоненты

### 3.1 KP Agent (`agents/kp_agent.py`)

**Роль:** Генерирует **только тело** КП (разделы 1–5) в Markdown. Шапка, реквизиты и подпись подставляются автоматически через Jinja2-шаблон.

**Структура КП (КАНОНИЧЕСКАЯ, ровно 5 разделов):**

```
[Шапка из шаблона]
[Исх. № N от ДД месяца ГГГГ]

# КОММЕРЧЕСКОЕ ПРЕДЛОЖЕНИЕ
[Название проекта]
[Вводный абзац]

## 1. Задача и контекст
[3–5 буллетов]

## 2. Предлагаемое решение
### 2.1 [Название]
### 2.2 [Название]
...

## 3. Состав работ, сроки и стоимость
[Таблица: Этап | Задача | Состав | Срок | Стоимость]
**ИТОГО: [СУММА] ₽ / [СРОК]**

## 4. Дополнительные опции
[ОБЯЗАТЕЛЬНО — если опций нет, явная фраза «не предусмотрено»]

## 5. Следующие шаги
[Таблица: № | Шаг | Описание]

[Подпись из шаблона]
```

**Правила:**
- Все 5 разделов обязательны, без пропусков нумерации
- Сроки формата «Мес. 1, нед. 1–2»
- Стоимость: конкретная сумма ИЛИ «по результатам аудита»
- Не выдумывать данные которых нет в брифе → `[УТОЧНИТЬ]`

### 3.2 Contract Agent (`agents/contract_agent.py`)

**Роль:** Генерирует договор оказания услуг + Приложение №1 или NDA.

**Принцип:** LLM возвращает только **структурированные данные** (массив этапов с описаниями, сумма прописью, порядок оплаты) через **structured outputs** (JSON Schema). Сам текст договора рендерится Jinja2-шаблоном — LLM **не может** переписать юридические клаузулы.

**Жёстко зафиксированные клаузулы:**
- Пени: 0.05%/день, max 20%
- Срок приёмки: 5 рабочих дней
- Претензионный срок: 7 календарных дней
- Юрисдикция: Арбитражный суд г. Москвы
- НДС не облагается
- Расторжение клиентом: штраф 50% + уведомление за 14 дней
- Расторжение исполнителем: штраф 50%
- Просрочка >15 дней: возврат всей суммы

### 3.3 Checker Agent — ГИБРИДНЫЙ (`agents/checker_agent.py`)

**Принципиальное решение:** LLM на детерминированных вопросах галлюцинирует. Поэтому всё что можно — проверяет код.

**Schema финального скоринга:**
- `score = 10`
- −2 за каждое расхождение реквизитов (макс −6)
- −1 за каждый отсутствующий структурный элемент (макс −3)
- −1 за каждую LLM-критику смысла (макс −3)
- Minor LLM-замечания **НЕ штрафуют**

#### 3.3.1 Requisites Validator (`agents/requisites_validator.py`)

Детерминированная проверка реквизитов. Берёт каждое поле клиента из брифа → ищет в документе **точное совпадение строки**. Любое расхождение → critical_issue.

Также проверяет наличие эталонных реквизитов компании (свой набор для каждого типа документа).

#### 3.3.2 Structure Validator (`agents/structure_validator.py`)

Detекторы regex:
- **КП**: 5 разделов по номерам, подпись директора, ИТОГО, заголовок «КОММЕРЧЕСКОЕ ПРЕДЛОЖЕНИЕ», исходящий номер
- **Договор**: 9 разделов, Приложение №1, юр.клаузы (пени, приёмка, претензия, АС), подпись, «НДС не облагается», условие 50/50
- **NDA**: 6 разделов, заголовок «СОГЛАШЕНИЕ О КОНФИДЕНЦИАЛЬНОСТИ», подпись, АС

#### 3.3.3 LLM Checker (семантический)

Промпт КОРОТКИЙ. Не оценивает структуру и реквизиты (их проверил код). Только:
- Согласуется ли решение с задачей клиента в брифе?
- Нет ли выдуманных деталей?
- Нет ли смысловых противоречий?
- Грамматика / стиль?

Возвращает два уровня замечаний через JSON Schema:
- `critical_semantic` — штрафует score
- `minor_semantic` — не штрафует, для информации

### 3.4 Orchestrator (`agents/orchestrator.py`)

```python
def orchestrate(brief, doc_type, *, number, doc_date=None, on_iteration=None):
    MAX = 3
    previous_feedback = None
    for i in range(MAX):
        document = _generate(doc_type, brief, number, doc_date, previous_feedback)
        check = checker_agent.check(document, doc_type, iteration=i, brief=brief)
        if on_iteration:
            on_iteration(i + 1, check["score"], check)
        if check["score"] >= 9:
            return Success(document, check)
        previous_feedback = check  # для следующей итерации
    return NeedsReview(document, check)  # после 3 итераций <9 — всё равно отдаём
```

---

## 4. Telegram-бот

### 4.1 Команды

| Команда | Описание |
|---------|----------|
| `/start` | Приветствие + меню |
| `/kp` | Создать КП |
| `/dogovor` | Создать договор |
| `/nda` | Создать NDA |
| `/status` | Статус последнего документа |
| `/help` | Справка |
| `/cancel` | Отменить текущий диалог |

### 4.2 Поддержка форматов ввода

Менеджер может прислать бриф **тремя способами**:

1. **Жёсткий шаблон** «Поле: значение» — быстрый код-парсер
2. **Произвольный текст** (Notion, переписка) — LLM-экстрактор вытащит поля
3. **Файл** `.txt`, `.md`, `.markdown`, `.pdf`, `.docx` — извлечение текста → LLM-экстрактор

### 4.3 Накопление брифа

Между сообщениями бот хранит уже извлечённые поля в `ctx.user_data["brief"]`. Если чего-то не хватает — просит **только недостающее**, человекочитаемыми описаниями:

```
⚠ Не хватает данных. Пришлите одним сообщением что осталось:

• Номер документа (например: 7 или 22/04)
• Название клиента (полное юридическое, например: ООО «Альфа»)
• Тип продукта (голосовой агент / текстовый бот / контент-завод / аналитика / кастом)

Можно в свободной форме — я пойму.

Уже получено (3):
✅ Задача клиента
✅ Используемые системы
✅ Бюджет клиента
```

### 4.4 Прогресс по итерациям

После приёма брифа бот шлёт прогресс в чат на каждой итерации:

```
⚙ Итерация 1/3 · оценка 8/10
Замечаний: 2 крит., 1 мелких

⚙ Итерация 2/3 · оценка 9/10

🎉 Готово! Оценка 9/10.
[PDF файлом в чат]
```

### 4.5 Таймауты

- `connect_timeout=30s`, `read_timeout=120s`, `write_timeout=120s`
- `get_file` с retry × 3 (Telegram API иногда тупит на файлах)

---

## 5. Генерация PDF

### 5.1 Стек

- **WeasyPrint 69+** (не 62 — он сломан на pydyf 0.12)
- **Системные либы** (Mac/Linux): `pango`, `cairo`, `gdk-pixbuf`, `libffi`
- На macOS запуск: `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib`

### 5.2 Pipeline

1. Агент генерирует Markdown (тело документа)
2. Jinja2 оборачивает в полный документ (с реквизитами из `config/requisites.json`)
3. `markdown` → HTML с CSS-стилями компании
4. WeasyPrint → PDF

### 5.3 Стили (`templates/pdf_styles.css`)

- Фирменный цвет заголовков (например `#0050ff`)
- Таблицы с чётким форматированием, зебра-строки
- Колонтитул на каждой странице (реквизиты, номер страницы)
- Логотип в шапке (PNG)
- Шрифт системный (Helvetica/Arial), если не задан фирменный

### 5.4 Имя файла

`<Тип>_<Клиент>_<YYYY-MM-DD>.pdf`
Например: `KP_OOO_TechnoStroy_2026-06-09.pdf`

---

## 6. Доставка результата

**Основной вариант (MVP):** PDF файлом прямо в Telegram через `send_document`.

**Локальный архив:** `data/archive/<YYYY-MM>/<filename>.pdf` — для истории.

**Google Drive (опционально):** через OAuth личного аккаунта. Service account не подойдёт без Google Workspace (нет квоты на личном Drive).

---

## 7. Технический стек

| Компонент | Технология | Версия |
|-----------|------------|--------|
| Язык | Python | 3.11+ |
| Telegram Bot | python-telegram-bot | 21.x |
| LLM | OpenAI API (`gpt-4o`) | openai 2.41+ |
| PDF | WeasyPrint | 69+ |
| Шаблоны | Jinja2 | 3.x |
| БД | SQLite | встроенная |
| Парсинг файлов | pypdf, python-docx | latest |
| Конфиг | python-dotenv | 1.x |
| Google Drive (опц.) | google-api-python-client + google-auth-oauthlib | latest |

---

## 8. API-ключи

| Ключ | Переменная | Где получить | Стоимость |
|------|------------|--------------|-----------|
| Telegram Bot Token | `TELEGRAM_BOT_TOKEN` | @BotFather → `/newbot` | Бесплатно |
| Telegram Chat ID менеджеров | `MANAGER_CHAT_IDS` | @userinfobot | Бесплатно |
| Telegram Chat ID руководителя | `DIRECTOR_CHAT_ID` | @userinfobot | Бесплатно |
| OpenAI API Key | `OPENAI_API_KEY` | platform.openai.com | ~$5–20 / 1М токенов |
| Google OAuth (опц.) | `config/oauth_client.json` | console.cloud.google.com | Бесплатно |

---

## 9. Структура проекта

```
docs-agent/
│
├── .env                    # токены (не коммитить!)
├── .gitignore
├── requirements.txt
├── README.md
├── CLAUDE.md
├── TZ.md
├── Архитектура.md
├── SECRETS.md
│
├── Описание структуры/
│   ├── СОПРОВОЖДЕНИЕ.md
│   └── ПРАВИЛА.md
│
├── config/
│   ├── settings.py          # централизованная загрузка из .env
│   ├── requisites.json      # реквизиты компании (захардкожены)
│   ├── oauth_client.json    # (опц.) OAuth для Google Drive
│   └── google_token.json    # (опц.) сохранённый refresh_token
│
├── templates/
│   ├── kp_template.md       # Jinja2 шаблон КП
│   ├── contract_template.md # Jinja2 шаблон договора + Приложение №1
│   ├── nda_template.md      # Jinja2 шаблон NDA
│   └── pdf_styles.css       # стили для WeasyPrint
│
├── assets/
│   └── logo.png             # логотип компании для PDF
│
├── agents/
│   ├── __init__.py
│   ├── kp_agent.py          # генератор КП
│   ├── contract_agent.py    # генератор договора и NDA
│   ├── checker_agent.py     # гибридный проверщик
│   ├── requisites_validator.py  # код-сверка реквизитов
│   ├── structure_validator.py   # код-сверка структуры и клауз
│   └── orchestrator.py
│
├── services/
│   ├── __init__.py
│   ├── llm_service.py       # OpenAI обёртка (generate + check_with_schema)
│   ├── pdf_service.py       # Markdown → HTML → PDF
│   ├── drive_service.py     # (опц.) Google Drive upload
│   ├── brief_parser.py      # строгий парсер «Поле: значение»
│   ├── brief_extractor.py   # LLM-экстрактор из произвольного текста
│   └── file_reader.py       # извлечение текста из txt/md/pdf/docx
│
├── bot/
│   ├── __init__.py
│   ├── main.py              # запуск бота
│   └── handlers.py          # все обработчики команд
│
├── database/
│   ├── __init__.py
│   └── db.py                # SQLite-журнал
│
├── scripts/
│   ├── test_connections.py  # тест 3 коннекшнов
│   ├── test_pdf.py          # генерация тестовых PDF из фиктивных данных
│   ├── test_pipeline.py     # E2E без Telegram
│   └── oauth_setup.py       # (опц.) разовая OAuth-настройка Drive
│
└── data/
    ├── docs.db              # SQLite
    └── archive/<YYYY-MM>/   # PDF-архив
```

---

## 10. SQLite-схема

```sql
CREATE TABLE document_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_user_id INTEGER NOT NULL,
    document_type TEXT NOT NULL,        -- 'kp' | 'contract' | 'nda'
    document_number TEXT,
    brief_text TEXT NOT NULL,
    status TEXT DEFAULT 'processing',   -- 'processing' | 'completed' | 'needs_review' | 'failed'
    current_iteration INTEGER DEFAULT 0,
    final_score REAL,
    drive_link TEXT,                    -- путь к локальному PDF или Drive-ссылка
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE generation_iterations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER REFERENCES document_requests(id),
    iteration_number INTEGER NOT NULL,
    generated_document TEXT NOT NULL,
    checker_score REAL,
    checker_feedback TEXT,              -- JSON: critical_issues, minor_issues, recommendations
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## 11. Конфиг реквизитов компании

`config/requisites.json` — пример структуры с плейсхолдерами:

```json
{
  "company_name": "ООО «___»",
  "full_name": "Общество с ограниченной ответственностью «___»",
  "tagline": "___",
  "inn": "__________",
  "kpp": "_________",
  "ogrn": "_____________",
  "legal_address": "___________________________________",
  "address_short": "___________________________________",
  "bank": "___",
  "account": "____________________",
  "correspondent_account": "____________________",
  "bik": "_________",
  "director_full": "___________________________",
  "director_short": "________",
  "director_position": "Генеральный директор",
  "phone": "+7 (___) ___-__-__",
  "email": "___@___",
  "website": "___",
  "products": {
    "product_a": {"name": "___", "price_from": 0, "description": "___"},
    "product_b": {"name": "___", "price_from": 0, "description": "___"}
  },
  "legal_clauses": {
    "penalty_per_day_percent": 0.05,
    "penalty_max_percent": 20,
    "acceptance_days": 5,
    "claim_response_days": 7,
    "court": "Арбитражный суд г. Москвы",
    "termination_notice_days": 14,
    "termination_penalty_percent": 50,
    "delay_refund_threshold_days": 15
  },
  "_source": "Все цифры сверены с реальным подписанным договором № ___ от ___. Не использовать значения из ТЗ — там могут быть ошибки."
}
```

⚠ **Важно:** все реквизиты сверь с реальным подписанным договором — в ТЗ часто бывают опечатки (особенно БИК и номера счетов).

---

## 12. .env

```env
# Telegram
TELEGRAM_BOT_TOKEN=___
MANAGER_CHAT_IDS=___,___      # ID через запятую
DIRECTOR_CHAT_ID=___

# OpenAI
OPENAI_API_KEY=sk-proj-PLACEHOLDER_REPLACE_ME
OPENAI_MODEL_GENERATOR=gpt-4o
OPENAI_MODEL_CHECKER=gpt-4o

# Google Drive (опционально, через OAuth)
GOOGLE_OAUTH_CLIENT_PATH=config/oauth_client.json
GOOGLE_OAUTH_TOKEN_PATH=config/google_token.json
GOOGLE_DRIVE_FOLDER_NAME=____Документы
# GOOGLE_DRIVE_FOLDER_ID=___    # автозаполнится после oauth_setup

# База данных
DATABASE_PATH=data/docs.db
```

---

## 13. План реализации (этапы)

### Этап 1 — Инфраструктура (2–3 ч)
1. venv, requirements.txt, pip install
2. Получить Telegram-бот через @BotFather
3. Получить OpenAI API key
4. Заполнить `.env` и `config/requisites.json`
5. `services/llm_service.py` — обёртка OpenAI
6. Smoke-test: 3 коннекшна (OpenAI / Telegram / опц. Drive)

### Этап 2 — Шаблоны и PDF (2–3 ч)
1. Шаблоны Markdown с Jinja2 (КП, договор, NDA)
2. CSS-стили для PDF
3. `services/pdf_service.py` (WeasyPrint)
4. Установить системные либы (pango/cairo)
5. `scripts/test_pdf.py` — статичные примеры → визуальная приёмка

### Этап 3 — Агенты и оркестратор (3–4 ч)
1. `agents/kp_agent.py` — промпт + рендеринг
2. `agents/contract_agent.py` — JSON Schema + рендеринг
3. `agents/requisites_validator.py` — код-сверка реквизитов
4. `agents/structure_validator.py` — код-сверка структуры и клауз
5. `agents/checker_agent.py` — гибридный проверщик
6. `agents/orchestrator.py` — цикл итераций
7. `scripts/test_pipeline.py` — E2E без Telegram

### Этап 4 — Telegram-бот (2–3 ч)
1. `database/db.py` — SQLite журнал
2. `services/brief_parser.py` — строгий парсер
3. `services/brief_extractor.py` — LLM-экстрактор
4. `services/file_reader.py` — извлечение из txt/md/pdf/docx
5. `bot/handlers.py` — команды + ConversationHandler + накопление брифа
6. `bot/main.py` — запуск
7. Тест в реальном Telegram

### Этап 5 — Доводка (1–2 ч)
1. Подкрутить промпты по результатам тестов
2. Обновить регулярки валидатора структуры (адаптировать под реальные документы)
3. Логирование, обработка ошибок
4. Финальный E2E

**Итого: ~12–16 часов**

---

## 14. Ключевые риски и решения

| Риск | Вероятность | Решение |
|------|-------------|---------|
| LLM галлюцинирует на проверке (нет подписи, нет раздела) | Высокая | Гибридный проверщик: всё детерминированное — в коде. LLM только на семантике. |
| LLM пишет неверные реквизиты компании | Высокая | Реквизиты захардкожены в `requisites.json` и Jinja2-шаблоне, LLM не имеет к ним доступа. |
| Клиент не указал все данные в брифе | Высокая | Парсер ставит `[УТОЧНИТЬ]`, бот переспрашивает с человеко-читаемыми описаниями. |
| OpenAI возвращает невалидный JSON | Средняя | Используем `response_format=json_schema` (Structured Outputs) — гарантирует ключи и типы. |
| WeasyPrint падает с `super().transform` | Средняя | Зависимость pydyf 0.12 vs WeasyPrint 62 — поднимай WeasyPrint до 69+. |
| Telegram API timeout на файлах | Средняя | `read_timeout=120s` + retry × 3 на `get_file`. |
| OAuth не работает: «приложение не проверено» | Высокая | В OAuth consent screen → Test users → добавить свой email. Иначе любой логин блокируется. |
| Service Account не может писать в личный Drive | Высокая | Использовать OAuth личного аккаунта или Workspace Shared Drive. Service Account на личном Drive = `storageQuotaExceeded`. |
| БИК / р/с / ИНН в исходном ТЗ битые | Часто | Всегда сверяй с реальным подписанным договором. |
| Менеджер шлёт бриф не по шаблону | Часто | Гибкий парсер: строгий → LLM-fallback. Поддержка файлов. |

---

## 15. Чек-лист запуска

- [ ] Создан Telegram-бот через @BotFather
- [ ] Получены CHAT_ID менеджера и руководителя через @userinfobot
- [ ] Получен OpenAI API key
- [ ] Заполнен `.env`
- [ ] Заполнен `config/requisites.json` реальными данными (сверь с подписанным договором!)
- [ ] Положен логотип в `assets/logo.png`
- [ ] Установлены системные либы (`brew install pango cairo gdk-pixbuf libffi`)
- [ ] `pip install -r requirements.txt`
- [ ] `python -m scripts.test_connections` — все 3 коннекшна зелёные
- [ ] `python -m scripts.test_pdf` — PDF генерится, визуально ок
- [ ] `python -m scripts.test_pipeline kp/contract/nda` — все типы проходят на 9+/10
- [ ] `python -m bot.main` — бот живой
- [ ] Реальный тест в Telegram с реальным брифом
- [ ] Проверка эскалации (3 итерации <9)
