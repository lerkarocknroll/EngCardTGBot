import random
import logging
import os
from dotenv import load_dotenv
from telebot import TeleBot, types
from database import (
    init_database, add_user, get_random_word,
    get_wrong_options, add_new_word, count_user_words,
    delete_user_word
)

# Загружаем переменные окружения
load_dotenv()

# Настройки из .env файла
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = TeleBot(BOT_TOKEN)

# Команды
ADD_WORD = 'Добавить слово ➕'
DELETE_WORD = 'Удалить слово🔙'
NEXT = 'Дальше ⏭'

# Глобальная переменная для хранения текущего слова
current_words = {}


# Обработчики бота
@bot.message_handler(commands=['start', 'cards'])
def start(message):
    user = message.from_user
    add_user(user.id, user.username, user.first_name, user.last_name)

    welcome = """
    🎉 Добро пожаловать в EngCardTGBOT! 🎉

    Я помогу тебе изучать английские слова с помощью карточек.

    📝 Как пользоваться:
    1. Выбирай правильный перевод слова из 4 вариантов
    2. Используй кнопки для управления:
       - ➕ Добавить слово - добавить новое слово
       - 🔙 Удалить слово - убрать слово из изучения
       - ⏭ Дальше - следующее слово

    Начнем учиться! 🚀
    """

    bot.send_message(message.chat.id, welcome)
    show_word(message)


def show_word(message):
    user_id = message.from_user.id
    word = get_random_word(user_id)

    if not word:
        bot.send_message(message.chat.id,
                         "У вас пока нет слов для изучения. Добавьте слова с помощью кнопки 'Добавить слово ➕'")
        return

    word_id, english, russian = word
    current_words[user_id] = (word_id, english, russian)

    wrong_options = get_wrong_options(word_id, 3)
    all_options = [english] + wrong_options
    random.shuffle(all_options)

    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)

    row = []
    for i, option in enumerate(all_options):
        row.append(types.KeyboardButton(option))
        if (i + 1) % 2 == 0 or i == len(all_options) - 1:
            markup.row(*row)
            row = []

    markup.row(types.KeyboardButton(NEXT))
    markup.row(types.KeyboardButton(ADD_WORD), types.KeyboardButton(DELETE_WORD))

    bot.send_message(
        message.chat.id,
        f"Выбери перевод слова:\n🇷🇺 {russian}",
        reply_markup=markup
    )


@bot.message_handler(func=lambda message: message.text == NEXT)
def next_word(message):
    show_word(message)


@bot.message_handler(func=lambda message: message.text == ADD_WORD)
def add_word_handler(message):
    msg = bot.send_message(message.chat.id, "Введите слово на английском:")
    bot.register_next_step_handler(msg, process_english_word)


def process_english_word(message):
    english = message.text.strip().lower()
    if not english:
        bot.send_message(message.chat.id, "Слово не может быть пустым. Попробуйте еще раз.")
        show_word(message)
        return

    bot.send_message(message.chat.id, f"Английское слово: {english}\nТеперь введите перевод на русский:")
    bot.register_next_step_handler(message, lambda m: process_russian_word(m, english))


def process_russian_word(message, english):
    russian = message.text.strip().lower()
    if not russian:
        bot.send_message(message.chat.id, "Перевод не может быть пустым. Попробуйте еще раз.")
        show_word(message)
        return

    user_id = message.from_user.id

    if add_new_word(english, russian, user_id):
        count = count_user_words(user_id)
        bot.send_message(message.chat.id, f"✅ Слово добавлено! Теперь вы изучаете {count} слов.")
    else:
        bot.send_message(message.chat.id, "❌ Не удалось добавить слово. Попробуйте другое слово.")

    show_word(message)


@bot.message_handler(func=lambda message: message.text == DELETE_WORD)
def delete_word_handler(message):
    user_id = message.from_user.id
    if user_id in current_words:
        word_id, english, russian = current_words[user_id]
        if delete_user_word(user_id, word_id):
            bot.send_message(message.chat.id, f"✅ Слово '{english}' удалено из вашего списка изучения.")
        else:
            bot.send_message(message.chat.id, "❌ Не удалось удалить слово.")
    else:
        bot.send_message(message.chat.id, "❌ Сначала выберите слово для удаления.")

    show_word(message)


@bot.message_handler(func=lambda message: True)
def handle_text(message):
    user_id = message.from_user.id
    text = message.text

    if text in [NEXT, ADD_WORD, DELETE_WORD]:
        return

    if user_id in current_words:
        word_id, english, russian = current_words[user_id]
        if text.lower() == english.lower():
            bot.send_message(message.chat.id, f"✅ Правильно! {english} -> {russian}")
        else:
            bot.send_message(message.chat.id, f"❌ Неправильно. Правильный ответ: {english} -> {russian}")
    else:
        bot.send_message(message.chat.id, "Начните с команды /start")

    show_word(message)


# Запуск бота
if __name__ == "__main__":
    print("=" * 50)
    print("Инициализация базы данных...")
    init_database()
    print("Бот EngCardTGBOT запущен!")
    print("=" * 50)

    try:
        bot.polling(none_stop=True, interval=2, timeout=30)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
        print(f"Критическая ошибка: {e}")