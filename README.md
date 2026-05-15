# 🤖 Delato5 Telegram Bot

Telegram-бот для промо-кампании Delato5 с системой розыгрышей через QR-коды Soliq.

## 📋 Функционал

### Для пользователей:
- ✅ Регистрация через номер телефона
- 📸 Сканирование QR-кодов с чеков Soliq
- ✏️ Ручной ввод данных покупки
- 🎟️ Просмотр количества шансов
- 📊 История покупок

### Для администраторов (/admin):
- 👥 Список всех участников с пагинацией
- ⏳ Проверка покупок (одобрение/отклонение)
- 📊 Статистика кампании
- 🎰 Проведение розыгрыша
- 📢 Рассылка сообщений всем участникам

## 🚀 Установка и запуск

### 1. Клонировать проект
```bash
git clone <repo>
cd delato5_bot
```

### 2. Создать виртуальное окружение
```bash
python -m venv venv
source venv/bin/activate        # Linux/Mac
# или
venv\Scripts\activate           # Windows
```

### 3. Установить зависимости
```bash
pip install -r requirements.txt
```

### 4. Настроить переменные окружения
```bash
cp .env.example .env
nano .env  # Отредактируйте файл
```

Заполните `.env`:
```env
BOT_TOKEN=ваш_токен_от_BotFather
ADMIN_IDS=ваш_telegram_id,другой_admin_id
DB_PATH=delato5.db
SOLIQ_API_URL=https://api.soliq.uz/api/v1
SOLIQ_API_KEY=ваш_ключ_soliq  # Необязательно для тестирования
```

### 5. Запустить бота
```bash
python bot.py
```

## 🗂️ Структура проекта

```
delato5_bot/
├── bot.py                    # Точка входа
├── requirements.txt
├── .env.example
├── handlers/
│   ├── user.py              # Регистрация, меню, шансы
│   ├── purchase.py          # QR-сканирование, ручной ввод
│   └── admin.py             # Панель администратора
└── utils/
    ├── database.py          # SQLite операции
    ├── soliq.py             # Верификация QR через Soliq API
    └── keyboards.py         # Кнопки и клавиатуры
```

## 🗄️ База данных (SQLite)

### Таблицы:
| Таблица | Описание |
|---------|----------|
| `users` | Участники (telegram_id, телефон, имя) |
| `purchases` | Покупки (чек, магазин, количество товаров) |
| `chances` | Шансы в розыгрыше (один за каждый товар) |
| `giveaways` | История розыгрышей и победители |
| `qr_codes_used` | Использованные QR-коды (защита от дублей) |

## 📱 Команды бота

| Команда | Описание |
|---------|----------|
| `/start` | Начать/регистрация |
| `/admin` | Панель администратора (только для admins) |

## 🔧 Как получить токен бота
1. Найдите @BotFather в Telegram
2. Отправьте `/newbot`
3. Следуйте инструкциям
4. Скопируйте токен в `.env`

## 🆔 Как узнать свой Telegram ID
Напишите @userinfobot — он покажет ваш ID.

## 🔑 Soliq API
Для полноценной верификации чеков нужен ключ от [Soliq API](https://soliq.uz).
Без ключа бот парсит QR-код напрямую (подходит для тестирования).

## 🚀 Деплой на сервере

```bash
# Установить как systemd сервис
sudo nano /etc/systemd/system/delato5bot.service
```

```ini
[Unit]
Description=Delato5 Telegram Bot
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/delato5_bot
ExecStart=/home/ubuntu/delato5_bot/venv/bin/python bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable delato5bot
sudo systemctl start delato5bot
```
