import os
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
MANAGER_CHAT_IDS = os.getenv("MANAGER_CHAT_IDS").split(",")
DIRECTOR_CHAT_ID = os.getenv("DIRECTOR_CHAT_ID")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL_GENERATOR = os.getenv("OPENAI_MODEL_GENERATOR", "gpt-4o")
OPENAI_MODEL_CHECKER = os.getenv("OPENAI_MODEL_CHECKER", "gpt-4o")

GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH")
GOOGLE_DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID")
DATABASE_PATH = os.getenv("DATABASE_PATH", "data/docs.db")