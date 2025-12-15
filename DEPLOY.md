# Деплой VFS Telegram Bot

## Вариант 1: VPS сервер (рекомендуется)

### Шаг 1: Купите VPS
Рекомендую **Hetzner** (хороший IP для VFS):
1. Зайдите на https://hetzner.cloud
2. Создайте сервер: Ubuntu 22.04, CX11 (€3.5/мес)
3. Запомните IP и пароль

### Шаг 2: Подключитесь к серверу
```bash
ssh root@ВАШ_IP_СЕРВЕРА
```

### Шаг 3: Установите Docker
```bash
curl -fsSL https://get.docker.com | sh
```

### Шаг 4: Скопируйте файлы бота
На своём компьютере заархивируйте папку и загрузите на сервер:
```bash
scp -r "Новая папка (2)" root@ВАШ_IP:/root/vfs-bot
```

Или клонируйте с GitHub (если загрузите туда).

### Шаг 5: Запустите бота
```bash
cd /root/vfs-bot
docker-compose up -d
```

### Шаг 6: Проверьте логи
```bash
docker-compose logs -f
```

---

## Вариант 2: GitHub + Railway (проще, но может не работать с Chrome)

### Шаг 1: Создайте репозиторий на GitHub
1. Зайдите на https://github.com
2. Создайте новый репозиторий
3. Загрузите файлы бота

### Шаг 2: Подключите Railway
1. Зайдите на https://railway.app
2. Войдите через GitHub
3. Создайте новый проект из репозитория
4. Добавьте переменные окружения в Settings

---

## Добавление админов

В `config.py` добавьте список админов:
```python
ADMINS = [
    123456789,  # Ваш Telegram ID
    987654321,  # ID друга
]
```

Узнать свой ID можно у бота @userinfobot

---

## Команды Docker

```bash
# Запуск
docker-compose up -d

# Остановка
docker-compose down

# Логи
docker-compose logs -f

# Перезапуск
docker-compose restart
```

