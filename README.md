<p align="center">
  <img src="https://github.com/webnix-technologygroup.png?size=160" width="96" alt="WEBNIX Technology Group" />
</p>

<h1 align="center">CakeFlow 🍰</h1>

<p align="center">
  <strong>Заказы из Telegram — в понятный рабочий процесс кондитерской.</strong><br />
  Бот для клиента, API для бизнес-логики и адаптивная панель для команды.
</p>

<p align="center">
  <a href="https://webnix-cakeflow-admin.onrender.com">
    <img src="https://img.shields.io/badge/Открыть_админку-A85D75?style=for-the-badge&logo=render&logoColor=white" alt="Live admin" />
  </a>
  <a href="https://webnix-cakeflow-api.onrender.com/docs">
    <img src="https://img.shields.io/badge/Swagger_API-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="Swagger API" />
  </a>
  <a href="https://github.com/webnix-technologygroup/cakeflow/releases/latest">
    <img src="https://img.shields.io/badge/Latest_release-181717?style=for-the-badge&logo=github&logoColor=white" alt="Latest release" />
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/github/v/release/webnix-technologygroup/cakeflow?display_name=tag&sort=semver&color=A85D75" alt="Release" />
  <img src="https://img.shields.io/github/last-commit/webnix-technologygroup/cakeflow?color=59636e" alt="Last commit" />
  <img src="https://img.shields.io/github/repo-size/webnix-technologygroup/cakeflow?color=59636e" alt="Repository size" />
</p>

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,fastapi,postgres,react,ts,vite,tailwind,docker" alt="Technology stack" />
</p>

---

## Что это

**CakeFlow** — full-stack MVP для небольшой кондитерской. Клиент оформляет заказ в Telegram, FastAPI рассчитывает стоимость и сохраняет заявку, а менеджер ведёт заказ до выдачи через React-панель.

Проект собран как портфельный кейс **WEBNIX Technology Group**: от пользовательского сценария и модели данных до Docker и облачного деплоя.

<p align="center">
  <strong>Каталог → Конфигурация → Референсы → Доставка → Предоплата → Производство → Выдача</strong>
</p>

## Три части одного продукта

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>🤖 Telegram storefront</h3>
      <ul>
        <li>13-шаговый FSM-заказ</li>
        <li>Каталог, вес и начинка</li>
        <li>Фото-референсы</li>
        <li>Доставка и контакты</li>
        <li>Статусы и повтор заказа</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h3>⚙️ Operations API</h3>
      <ul>
        <li>Асинхронный FastAPI</li>
        <li>PostgreSQL + Alembic</li>
        <li>JWT и Argon2</li>
        <li>Расчёт стоимости</li>
        <li>Swagger/OpenAPI</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h3>📊 Admin workspace</h3>
      <ul>
        <li>Очередь заказов</li>
        <li>Клиенты и каталог</li>
        <li>Роли сотрудников</li>
        <li>Предоплата и статусы</li>
        <li>Аналитика за 30 дней</li>
      </ul>
    </td>
  </tr>
</table>

## Архитектура

```mermaid
flowchart LR
    TG[Клиент в Telegram] -->|HTTPS webhook| BOT[aiogram bot]
    BOT -->|REST| API[FastAPI]

    TEAM[Владелец / менеджер] --> UI[React admin]
    UI -->|JWT REST| API

    API --> DB[(Neon PostgreSQL)]
    API -->|уведомления| TG

    classDef accent fill:#f7e8ed,stroke:#A85D75,color:#2c2c2b;
    classDef backend fill:#e7f5f2,stroke:#009688,color:#2c2c2b;
    class TG,TEAM,UI accent;
    class BOT,API,DB backend;
```

Backend остаётся единственным владельцем бизнес-правил и данных. Бот и панель работают с системой только через REST API.

## Live deployment

| Сервис | Развёртывание | Проверка |
|---|---|---|
| Admin panel | Render Static Site | [Открыть](https://webnix-cakeflow-admin.onrender.com) |
| Backend API | Render Web Service · Docker | [Swagger](https://webnix-cakeflow-api.onrender.com/docs) · [Health](https://webnix-cakeflow-api.onrender.com/health) |
| Telegram bot | Render Web Service · Webhook | [Health](https://webnix-cakeflow-bot.onrender.com/health) |
| Database | Neon PostgreSQL | Private connection |

> Free-инстансы Render могут засыпать после простоя. Первый запрос иногда занимает до минуты.

## Стек

| Слой | Технологии |
|---|---|
| Bot | Python 3.12 · aiogram 3 · aiohttp · httpx |
| API | FastAPI · SQLAlchemy 2 AsyncIO · Alembic · Pydantic |
| Frontend | React 18 · TypeScript · Vite · TanStack Query |
| UI | Tailwind CSS · Lucide React · Recharts |
| Data | PostgreSQL · Neon |
| Security | JWT · Argon2 · role-based access |
| Delivery | Docker · Docker Compose · Render |
| Quality | pytest · pytest-asyncio · Vitest |

## Быстрый запуск

```bash
git clone https://github.com/webnix-technologygroup/cakeflow.git
cd cakeflow
cp .env.example .env
# заполните .env своими значениями
docker compose up --build -d
```

| Локальный сервис | URL |
|---|---|
| Admin panel | http://localhost:3000 |
| API | http://localhost:8000/api |
| Swagger | http://localhost:8000/docs |
| Healthcheck | http://localhost:8000/health |

```bash
# логи
docker compose logs -f backend bot

# остановка
docker compose down
```

<details>
<summary><strong>Переменные окружения</strong></summary>

| Переменная | Назначение |
|---|---|
| `DATABASE_URL` | Подключение к PostgreSQL |
| `JWT_SECRET` | Подпись access token |
| `CORS_ORIGINS` | Разрешённые адреса frontend |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Первый владелец |
| `MANAGER_EMAIL` / `MANAGER_PASSWORD` | Первый менеджер |
| `TELEGRAM_BOT_TOKEN` | Токен BotFather |
| `BACKEND_URL` | Публичный URL API для бота |
| `BOT_MODE` | `polling` локально, `webhook` в Render |
| `WEBHOOK_SECRET` | Проверка Telegram webhook |
| `VITE_API_URL` | API URL для frontend build |
| `MAX_UPLOAD_MB` | Лимит изображения |

Никогда не коммитьте `.env`, токены и production-пароли.

</details>

## Структура

```text
cakeflow/
├── bot/                    # Telegram FSM + webhook/polling
├── backend/
│   ├── app/                # API, модели и бизнес-логика
│   ├── alembic/            # Миграции
│   └── tests/              # Backend-тесты
├── frontend/               # React admin workspace
├── docker-compose.yml
└── .env.example
```

## Engineering highlights

- **Один источник бизнес-логики:** Telegram и React не обращаются к БД напрямую.
- **Async end-to-end:** FastAPI, SQLAlchemy и asyncpg работают без блокирующего доступа к данным.
- **Безопасные роли:** `OWNER` и `MANAGER`, JWT с ограниченным временем жизни, Argon2 для паролей.
- **Два режима бота:** long polling для локальной разработки и webhook для production.
- **Повторяемый запуск:** Docker Compose локально, отдельные Render-сервисы в production.
- **Наблюдаемость:** health endpoints и структурированные логи каждого сервиса.

<details>
<summary><strong>Ограничения MVP</strong></summary>

- Предоплата подтверждается менеджером вручную — реальный платёжный провайдер не подключён.
- Локальные uploads на бесплатном Render не являются постоянным хранилищем.
- Telegram-фотографии сохраняются как `file_id`.
- Access token панели хранится в `localStorage`.
- Нет интеграции с курьерскими сервисами и CRM.

</details>

## Roadmap

- [ ] S3-совместимое хранилище
- [ ] Refresh tokens и HttpOnly cookies
- [ ] Реальная платёжная интеграция
- [ ] Календарь загрузки производства
- [ ] Себестоимость, промокоды и экспорт
- [ ] CI для backend и frontend

## Release

Первый стабильный портфельный релиз — **`v1.0.0`**.

[![Open latest release](https://img.shields.io/badge/Открыть_последний_релиз-181717?style=for-the-badge&logo=github)](https://github.com/webnix-technologygroup/cakeflow/releases/latest)

---

<p align="center">
  Built with care by <strong>WEBNIX Technology Group</strong><br />
  <a href="https://github.com/webnix-technologygroup">GitHub organization</a>
</p>
