# CakeFlow MVP

CakeFlow — monorepo для небольшой кондитерской: Telegram-бот принимает заказы, FastAPI обслуживает бизнес-логику и REST API, а адаптивная React-панель помогает менеджерам обрабатывать заявки.

## Возможности

- Полный FSM-заказ в Telegram: каталог → продукт → вес → начинка → дизайн → фото → дата → доставка/самовывоз → контакты → подтверждение.
- Просмотр собственных заказов, повтор последнего заказа, связь с менеджером.
- Уведомления служебного Telegram-чата о новых заказах и клиента об изменениях статуса.
- JWT-вход в веб-панель; роли `OWNER` и `MANAGER`.
- Заказы: поиск, статусы, менеджеры, пагинация, карточка, итоговая цена, комментарии и история.
- Клиенты, каталог, сотрудники, аналитика и график по дням.
- Argon2-хеширование, CORS, Pydantic-валидация, ограничение фото по MIME и размеру.
- Swagger/OpenAPI, Alembic, seed и pytest.

## Архитектура

```text
Telegram client
      │ aiogram 3
      ▼
bot ──REST──► FastAPI ──SQLAlchemy async──► PostgreSQL
                 ▲
                 │ JWT REST
          React admin panel
```

Backend — единственный владелец бизнес-правил и БД. Бот не обращается к PostgreSQL напрямую. Фотографии из Telegram сохраняются как безопасные Telegram file ID; загрузки из панели — в volume `uploads`. Платёжный и delivery-провайдеры сознательно не подключены.

## Стек

- Python 3.12, FastAPI, SQLAlchemy 2 async, Alembic, PostgreSQL 16, Pydantic, JWT, Argon2.
- aiogram 3, long polling.
- React 18, TypeScript, Vite, React Router, TanStack Query, Tailwind CSS, Recharts.
- Docker Compose и Nginx.

## Структура

```text
cakeflow/
├── backend/
│   ├── alembic/versions/0001_initial.py
│   ├── app/{main,api,models,schemas,services,security,seed}.py
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── bot/
│   ├── main.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/{App,api,index}.tsx
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── Makefile
└── .env.example
```

## Быстрый запуск через Docker

Требуются Docker 24+ и Docker Compose v2.

```bash
cp .env.example .env
# Обязательно замените JWT_SECRET и пароли в .env
docker compose up --build -d
# или
make up
```

Backend при старте автоматически применяет миграции и идемпотентно запускает seed. Проверка:

```bash
docker compose ps
docker compose logs -f backend
```

Остановка:

```bash
make down
# удалить также БД и uploads:
make reset
```

## Адреса

- Веб-панель: http://localhost:3000
- API: http://localhost:8000/api
- Swagger: http://localhost:8000/docs
- OpenAPI JSON: http://localhost:8000/openapi.json
- Healthcheck: http://localhost:8000/health
- PostgreSQL: `localhost:5432`

## Переменные окружения

| Переменная | Назначение |
|---|---|
| `POSTGRES_DB/USER/PASSWORD` | PostgreSQL |
| `DATABASE_URL` | async SQLAlchemy URL |
| `JWT_SECRET` | секрет подписи JWT, минимум 32 случайных символа |
| `JWT_EXPIRE_MINUTES` | срок access token |
| `CORS_ORIGINS` | разрешённые origins через запятую |
| `ADMIN_NAME/EMAIL/PASSWORD` | первый владелец |
| `MANAGER_EMAIL/PASSWORD` | демонстрационный менеджер |
| `TELEGRAM_BOT_TOKEN` | токен BotFather |
| `TELEGRAM_MANAGER_CHAT_ID` | ID служебного чата |
| `TELEGRAM_MANAGER_USERNAME` | username для кнопки связи |
| `VITE_API_URL` | публичный URL API для браузера |
| `MAX_UPLOAD_MB` | предел размера загружаемого изображения |

В репозитории только `.env.example`; реальный `.env` исключён через `.gitignore`.

## Telegram-бот

1. Откройте `@BotFather`, выполните `/newbot`, задайте имя и username.
2. Скопируйте токен в `TELEGRAM_BOT_TOKEN` файла `.env`.
3. Создайте служебную группу, добавьте бота и отправьте сообщение.
4. Получите chat ID через `https://api.telegram.org/bot<TOKEN>/getUpdates` и укажите `TELEGRAM_MANAGER_CHAT_ID` (ID группы обычно отрицательный).
5. Укажите username менеджера без `@` в `TELEGRAM_MANAGER_USERNAME`.
6. Перезапустите: `docker compose up -d --build bot backend`.

Без токена контейнер бота корректно завершается с сообщением о необходимости настройки; остальные сервисы работают.

## Миграции и seed

```bash
make migrate
make seed
```

Создать новую миграцию после изменения моделей:

```bash
docker compose run --rm backend alembic revision --autogenerate -m "change"
docker compose run --rm backend alembic upgrade head
```

Seed создаёт владельца, менеджера, 3 категории, 6 товаров, 5 начинок, 2 клиентов и 6 заказов в разных статусах.

### Демо-доступ

- Владелец: `owner@example.com` / `Owner123!`
- Менеджер: `manager@example.com` / `Manager123!`

Замените эти данные перед использованием вне локального демо.

## Тесты

```bash
make test
# только локально в backend venv:
cd backend
pip install -r requirements.txt
pytest -q
```

Проверяются хеширование, обязательные поля, запрет прошлой даты, обязательный адрес доставки, статусы и базовая модель ролей.

Frontend build/typecheck:

```bash
cd frontend
npm install
npm run build
```

## Основные API-маршруты

- `POST /api/auth/login`, `GET /api/auth/me`
- `GET/POST /api/orders`, `GET/PATCH /api/orders/{id}`
- `POST /api/orders/{id}/status`, `/assign`, `/comments`, `/attachments`
- `GET /api/orders/{id}/history`, `/comments`
- `GET /api/customers`, `GET /api/customers/{id}`
- `GET /api/catalog`; CRUD `/api/catalog/categories|products|fillings`
- `GET/POST/PATCH /api/users`
- `GET /api/analytics`

Полная актуальная документация находится в Swagger.

## Команды

```bash
make up       # собрать и запустить
make logs     # логи
make migrate  # миграции
make seed     # демо-данные
make test     # backend tests
make down     # остановить
make reset    # удалить контейнеры и volumes
```

## Безопасность

- Пароли хешируются Argon2 и никогда не возвращаются API.
- JWT имеет ограниченный срок; роли проверяются dependency-функциями.
- ORM использует параметры вместо конкатенации пользовательского SQL.
- Каталог, заказы и сотрудники изменяются только авторизованными сотрудниками.
- Клиентский контур доступен только через сценарии бота; бот всегда подставляет Telegram ID текущего пользователя.
- Веб-загрузки разрешают только JPG, PNG и WebP до заданного размера; дисковое имя генерируется случайно.
- Для production добавьте reverse proxy с TLS, rate limiting, секрет-хранилище, refresh tokens/revocation и отдельный приватный bot API key.

## Ограничения MVP

- Нет онлайн-оплаты: статусы предоплаты меняет менеджер вручную; это не имитация платёжной интеграции.
- Нет CRM, курьерских API, программы лояльности, рассылок и филиалов.
- Telegram-фото хранятся как file ID и показываются в панели как вложения; production-версия может скачивать их в S3-compatible storage и выдавать подписанные URL.
- Long polling выбран для локального запуска; production можно перевести на webhook.
- Access token хранится в `localStorage`; production-рекомендуется BFF/HttpOnly cookie и CSRF-защита.

## Дальнейшее развитие

Платёжный adapter interface, delivery provider interface, S3/MinIO, refresh tokens, webhooks, Redis FSM, фоновые задачи, календарь загрузки производства, себестоимость, промокоды, аудит полей заказа, экспорт и наблюдаемость.
