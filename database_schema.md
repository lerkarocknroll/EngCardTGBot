# Схема базы данных EngCardTGBOT


### 1. users
- `user_id` BIGINT PRIMARY KEY - ID пользователя Telegram
- `username` TEXT - username пользователя
- `first_name` TEXT - имя пользователя
- `last_name` TEXT - фамилия пользователя
- `created_at` TIMESTAMP - дата создания записи

### 2. words
- `word_id` SERIAL PRIMARY KEY - ID слова
- `english` TEXT UNIQUE NOT NULL - слово на английском
- `russian` TEXT NOT NULL - перевод на русский
- `is_system` BOOLEAN DEFAULT FALSE - является ли слово системным
- `added_by` BIGINT DEFAULT 0 - ID пользователя, добавившего слово
- `created_at` TIMESTAMP - дата создания записи

### 3. user_words
- `user_word_id` SERIAL PRIMARY KEY - ID связи пользователя и слова
- `user_id` BIGINT REFERENCES users(user_id) - ID пользователя
- `word_id` INTEGER REFERENCES words(word_id) - ID слова
- `is_active` BOOLEAN DEFAULT TRUE - активно ли слово для изучения
- `created_at` TIMESTAMP - дата создания записи
- UNIQUE(user_id, word_id) - уникальная связь пользователя и слова

