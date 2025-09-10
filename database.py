import psycopg2
import os
import json
from dotenv import load_dotenv

load_dotenv()

# Настройки из .env файла
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'engcardtgbot'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD'),
    'port': os.getenv('DB_PORT', '5432')
}


def get_db_connection():
    """Установка соединения с базой данных"""
    try:
        conn = psycopg2.connect(
            host=DB_CONFIG['host'],
            database=DB_CONFIG['database'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            port=DB_CONFIG['port'],
            client_encoding='UTF8'
        )
        return conn
    except Exception as e:
        print(f"Ошибка подключения к БД: {e}")
        return None


def init_database():
    """Инициализация базы данных и создание таблиц"""
    conn = get_db_connection()
    if not conn:
        print("Не удалось подключиться к базе данных для инициализации")
        return

    cur = None
    try:
        cur = conn.cursor()

        # Создаем таблицу пользователей
        cur.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Создаем таблицу слов (общая для всех)
        cur.execute('''
            CREATE TABLE IF NOT EXISTS words (
                word_id SERIAL PRIMARY KEY,
                english TEXT UNIQUE NOT NULL,
                russian TEXT NOT NULL,
                is_system BOOLEAN DEFAULT FALSE,
                added_by BIGINT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Создаем таблицу связи пользователей и слов
        cur.execute('''
            CREATE TABLE IF NOT EXISTS user_words (
                user_word_id SERIAL PRIMARY KEY,
                user_id BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
                word_id INTEGER REFERENCES words(word_id) ON DELETE CASCADE,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, word_id)
            )
        ''')

        # Загружаем начальные слова из JSON файла только если их нет
        with open('words.json', 'r', encoding='utf-8') as f:
            initial_words = json.load(f)

        # Проверяем, есть ли уже системные слова
        cur.execute("SELECT COUNT(*) FROM words WHERE is_system = TRUE")
        system_words_count = cur.fetchone()[0]

        if system_words_count == 0:
            for eng, rus in initial_words:
                cur.execute(
                    "INSERT INTO words (english, russian, is_system, added_by) VALUES (%s, %s, TRUE, 0) ON CONFLICT (english) DO NOTHING",
                    (eng.lower(), rus.lower())
                )
            print(f"Добавлено {len(initial_words)} системных слов")

        conn.commit()
        print("База данных инициализирована успешно!")

    except Exception as e:
        print(f"Ошибка при создании БД: {e}")
        conn.rollback()
    finally:
        if cur:
            cur.close()
        conn.close()


def add_user(user_id, username, first_name, last_name):
    """Добавить пользователя в базу данных"""
    conn = get_db_connection()
    if not conn:
        return False

    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (user_id, username, first_name, last_name) VALUES (%s, %s, %s, %s) ON CONFLICT (user_id) DO NOTHING",
            (user_id, username, first_name, last_name)
        )

        # Автоматически добавляем системные слова для нового пользователя
        cur.execute('''
            INSERT INTO user_words (user_id, word_id, is_active)
            SELECT %s, w.word_id, TRUE
            FROM words w
            WHERE w.is_system = TRUE
            ON CONFLICT (user_id, word_id) DO NOTHING
        ''', (user_id,))

        conn.commit()
        return True
    except Exception as e:
        print(f"Ошибка при добавлении пользователя: {e}")
        conn.rollback()
        return False
    finally:
        if cur:
            cur.close()
        conn.close()


def get_random_word(user_id):
    """Получить случайное слово для пользователя"""
    conn = get_db_connection()
    if not conn:
        return None

    cur = None
    try:
        cur = conn.cursor()
        cur.execute('''
            SELECT w.word_id, w.english, w.russian 
            FROM words w
            JOIN user_words uw ON w.word_id = uw.word_id 
            WHERE uw.user_id = %s AND uw.is_active = TRUE
            ORDER BY RANDOM() 
            LIMIT 1
        ''', (user_id,))

        word = cur.fetchone()
        return word
    except Exception as e:
        print(f"Ошибка при получении слова: {e}")
        return None
    finally:
        if cur:
            cur.close()
        conn.close()


def get_wrong_options(word_id, limit=3):
    """Получить неправильные варианты ответов"""
    conn = get_db_connection()
    if not conn:
        return []

    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT english FROM words WHERE word_id != %s ORDER BY RANDOM() LIMIT %s",
            (word_id, limit)
        )
        options = [row[0] for row in cur.fetchall()]
        return options
    except Exception as e:
        print(f"Ошибка при получении вариантов: {e}")
        return []
    finally:
        if cur:
            cur.close()
        conn.close()


def add_new_word(english, russian, user_id):
    """Добавить новое слово в базу данных (только для этого пользователя)"""
    conn = get_db_connection()
    if not conn:
        return False

    cur = None
    try:
        cur = conn.cursor()

        # Проверяем, существует ли слово
        cur.execute("SELECT word_id FROM words WHERE english = %s", (english.lower(),))
        existing_word = cur.fetchone()

        if existing_word:
            word_id = existing_word[0]
            # Слово существует, добавляем связь для пользователя
            cur.execute(
                "INSERT INTO user_words (user_id, word_id, is_active) VALUES (%s, %s, TRUE) ON CONFLICT (user_id, word_id) DO UPDATE SET is_active = TRUE",
                (user_id, word_id)
            )
        else:
            # Слово не существует, создаем новое
            cur.execute(
                "INSERT INTO words (english, russian, added_by) VALUES (%s, %s, %s) RETURNING word_id",
                (english.lower(), russian.lower(), user_id)
            )
            word_id = cur.fetchone()[0]
            # Добавляем связь для пользователя
            cur.execute(
                "INSERT INTO user_words (user_id, word_id, is_active) VALUES (%s, %s, TRUE)",
                (user_id, word_id)
            )

        conn.commit()
        return True

    except Exception as e:
        print(f"Ошибка при добавлении слова '{english}': {e}")
        conn.rollback()
        return False
    finally:
        if cur:
            cur.close()
        conn.close()


def count_user_words(user_id):
    """Подсчитать количество слов пользователя"""
    conn = get_db_connection()
    if not conn:
        return 0

    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM user_words WHERE user_id = %s AND is_active = TRUE",
            (user_id,)
        )
        count = cur.fetchone()[0]
        return count
    except Exception as e:
        print(f"Ошибка при подсчете слов: {e}")
        return 0
    finally:
        if cur:
            cur.close()
        conn.close()


def delete_user_word(user_id, word_id):
    """Удалить/деактивировать слово для пользователя"""
    conn = get_db_connection()
    if not conn:
        return False

    cur = None
    try:
        cur = conn.cursor()

        # Проверяем, является ли слово системным
        cur.execute("SELECT is_system FROM words WHERE word_id = %s", (word_id,))
        is_system = cur.fetchone()[0]

        if is_system:
            # Для системных слов просто деактивируем
            cur.execute(
                "UPDATE user_words SET is_active = FALSE WHERE user_id = %s AND word_id = %s",
                (user_id, word_id)
            )
        else:
            # Для пользовательских слов удаляем связь
            cur.execute(
                "DELETE FROM user_words WHERE user_id = %s AND word_id = %s",
                (user_id, word_id)
            )

        conn.commit()
        return True

    except Exception as e:
        print(f"Ошибка при удалении слова: {e}")
        conn.rollback()
        return False
    finally:
        if cur:
            cur.close()
        conn.close()