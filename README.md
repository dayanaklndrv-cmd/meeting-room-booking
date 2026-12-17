# Meeting Room Booking API

REST API для бронирования переговорных комнат.


## Возможности

- Аутентификация с помощью JWT.
- Разграничение прав сотрудников и администраторов.
- Создание и просмотр переговорных комнат.
- Создание, подтверждение и отмена бронирований.
- Получение свободных интервалов.
- Фильтрация, сортировка и пагинация.
- Защита от пересекающихся бронирований.
- Идемпотентность создания бронирований.
- Автоматическая отмена неподтверждённых броней.
- Интеграция с производственным календарём.
- Сохранение отчётов по загрузке переговорных.

## Технологический стек

Python 3.12, FastAPI, PostgreSQL 16, SQLAlchemy 2,
asyncpg, Alembic, Pydantic, HTTPX, JWT, Argon2,
Docker, Docker Compose, pytest, Ruff.

## Быстрый запуск

Требования: Git, Docker и Docker Compose.

Клонирование:

    git clone https://github.com/dayanaklndrv-cmd/meeting-room-booking.git
    cd meeting-room-booking

Создание локальной конфигурации:

    cp .env.example .env

Необходимо заменить POSTGRES_PASSWORD, DATABASE_URL
и JWT_SECRET_KEY в файле .env.

Пароль PostgreSQL в DATABASE_URL должен соответствовать
POSTGRES_PASSWORD. JWT_SECRET_KEY должен содержать
не менее 32 байт.

Запуск:

    docker compose up --build -d --wait

Миграции и создание демонстрационных пользователей
выполняются автоматически при запуске приложения.

## Адреса сервисов

- Swagger UI: http://localhost:8000/docs
- OpenAPI: http://localhost:8000/openapi.json
- Health: http://localhost:8000/api/v1/health
- Calendar Stub: http://localhost:9000
- PostgreSQL: localhost:5434

## Демонстрационные пользователи

| Логин | Пароль | Роль |
|---|---|---|
| alice | alice-secret | employee |
| bob | bob-secret | employee |
| admin | admin-secret | admin |

Учётные записи предназначены исключительно
для демонстрационного окружения.

## Архитектура

    HTTP Client
         |
    FastAPI Routers
         |
    Services
         |
    Repositories
         |
    SQLAlchemy Async / asyncpg
         |
    PostgreSQL

    BookingService -> CalendarClient -> Calendar API
    ExpirationWorker -> PostgreSQL

Routers отвечают за HTTP-интерфейс.
Services реализуют бизнес-правила и транзакции.
Repositories инкапсулируют обращения к базе данных.
Models описывают структуру таблиц.
Schemas определяют входные и выходные данные.
Core содержит конфигурацию, безопасность,
зависимости и обработку ошибок.

## Структура проекта

    src/
      core/
      db/
      integrations/
      models/
      repositories/
      routers/
      schemas/
      services/
      main.py
    migrations/
    tests/
      acceptance/
      integration/
      unit/
    scripts/
    stub_calendar/
    openapi.yaml
    Dockerfile
    compose.yaml
    DECISIONS.md

## API

Все основные операции доступны с префиксом /api/v1.

| Метод | Путь | Назначение |
|---|---|---|
| POST | /auth/token | Получение JWT |
| GET | /resources | Список переговорных |
| POST | /resources | Создание переговорной |
| GET | /resources/{id} | Получение переговорной |
| GET | /resources/{id}/availability | Свободные интервалы |
| POST | /bookings | Создание брони |
| GET | /bookings | Список собственных броней |
| GET | /bookings/{id} | Получение брони |
| POST | /bookings/{id}/confirm | Подтверждение |
| POST | /bookings/{id}/cancel | Отмена |
| GET | /health | Проверка доступности |
| POST | /utilization-reports | Создание отчёта |
| GET | /utilization-reports/{id} | Получение отчёта |

## Примеры запросов

Проверка сервиса:

    curl http://localhost:8000/api/v1/health

Получение токена администратора:

    curl -X POST http://localhost:8000/api/v1/auth/token \
      -H 'Content-Type: application/json' \
      -d '{"username":"admin","password":"admin-secret"}'

Создание переговорной:

    curl -X POST http://localhost:8000/api/v1/resources \
      -H 'Authorization: Bearer YOUR_TOKEN' \
      -H 'Content-Type: application/json' \
      -d '{"name":"Meeting Room A","capacity":10}'

Для создания бронирования необходимо передать
заголовок Idempotency-Key с UUID.

Полные схемы запросов, ответов и ошибок
описаны в openapi.yaml и Swagger UI.

## Бизнес-правила

- Продолжительность брони: от 15 минут до 8 часов.
- Начало брони кратно 15 минутам и находится в будущем.
- Бронирование возможно в рабочие дни.
- Не более пяти активных броней на пользователя.
- Пересекающиеся активные брони запрещены.
- Смежные интервалы разрешены.
- Неподтверждённая бронь отменяется после 15 минут
  с учётом периодичности фоновой проверки.
- Подтверждать и отменять бронь может её владелец.
- Повтор запроса с тем же ключом идемпотентности
  возвращает первоначальный результат.
- Изменение тела запроса при прежнем ключе даёт 409.

## Индивидуальное расширение

Отчёт по загрузке переговорных комнат.

Администратор выбирает переговорную и период.
Сервис рассчитывает количество подтверждённых
бронирований и суммарное занятое время в часах.

Интервалы обрезаются по границам отчётного периода.
Отменённые брони не учитываются.
Наличие неподтверждённых броней вызывает 409 INVALID_STATE.

Отчёт сохраняется в отдельной таблице utilization_reports
и доступен по идентификатору.

Максимальная продолжительность отчётного периода — 366 дней.
Отчёт является снимком состояния на момент формирования.

## Миграции

    docker compose exec app alembic current
    docker compose exec app alembic upgrade head
    docker compose exec app alembic check

## Локальная разработка и тестирование

    python3.12 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements-dev.txt
    alembic upgrade head
    python -m src.db.seed

Собственные тесты:

    python -m pytest tests/unit/ tests/integration/ -q

Проверка качества кода:

    ruff check src/ tests/unit/ tests/integration/
    ruff format --check src/ tests/unit/ tests/integration/

## Приёмочные тесты

Оригинальные файлы приёмочных тестов сохранены.

При обычном последовательном запуске тесты используют
одних и тех же пользователей и накапливают активные брони.
После достижения лимита пяти броней последующие сценарии
могут завершаться ошибкой BOOKING_LIMIT_REACHED.

Для независимого выполнения сценариев предусмотрен
отдельный тестовый контур с базой meeting_booking_test.

Однократное создание тестовой базы:

    docker compose exec -T db psql -U booking_user -d postgres \
      -c "CREATE DATABASE meeting_booking_test OWNER booking_user;"

Команда рассчитана на стандартные настройки .env.example.
Если база уже существует, повторное создание не требуется.

Запуск:

    python -m scripts.run_acceptance

Скрипт применяет миграции, создаёт демонстрационных
пользователей и изолирует состояние каждого теста.
Основная база приложения не очищается.
Тестовый API работает на порту 8001.

Приёмочные тесты используют локальный Calendar Stub,
поэтому внешний интернет для них не требуется.

Результаты проверок в ходе разработки:

- 43 из 43 оригинальных приёмочных тестов с изоляцией.
- 68 из 68 собственных тестов, включая 7 тестов расширения.

## Безопасность

Пароли пользователей хранятся в виде Argon2-хешей.
JWT подписывается секретным ключом из окружения.
Файл .env исключён из Git и Docker build context.
SQL-запросы параметризованы через SQLAlchemy.
Внутренние ошибки и конфиденциальные параметры
не возвращаются клиенту.

## Ограничения

Проект предназначен для учебного использования.
Не реализованы обновление и отзыв JWT, распределённый
кэш, полноценная система мониторинга и управление
пользователями через API.

Кэш календаря хранится в памяти процесса.
Фоновая отмена выполняется периодически, поэтому
возможна небольшая задержка относительно 15 минут.

Архитектурные решения подробно описаны в DECISIONS.md.
