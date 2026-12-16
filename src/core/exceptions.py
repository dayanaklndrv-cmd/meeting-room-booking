from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class ErrorDetail:
    field: str
    issue: str
    message: str


class DomainError(Exception):
    """Base exception for domain errors."""

    code: ClassVar[str] = "DOMAIN_ERROR"
    default_message: ClassVar[str] = "Ошибка приложения"

    def __init__(
        self,
        message: str | None = None,
        *,
        details: Sequence[ErrorDetail] | None = None,
    ) -> None:
        self.message = message if message is not None else self.default_message

        self.details = tuple(details or ())

        super().__init__(self.message)


class InvalidRequestError(DomainError):
    code = "INVALID_REQUEST"
    default_message = "Некорректный запрос"


class UnauthorizedError(DomainError):
    code = "UNAUTHORIZED"
    default_message = "Не удалось выполнить аутентификацию"


class ForbiddenError(DomainError):
    code = "FORBIDDEN"
    default_message = "Недостаточно прав для выполнения операции"


class NotFoundError(DomainError):
    code = "NOT_FOUND"
    default_message = "Объект не найден"


class SlotTakenError(DomainError):
    code = "SLOT_TAKEN"
    default_message = "Это время уже занято"


class BookingLimitReachedError(DomainError):
    code = "BOOKING_LIMIT_REACHED"
    default_message = "Достигнут лимит активных бронирований"


class ResourceInactiveError(DomainError):
    code = "RESOURCE_INACTIVE"
    default_message = "Переговорка неактивна"


class NonWorkingDayError(DomainError):
    code = "NON_WORKING_DAY"
    default_message = "Бронирование возможно только в рабочий день"


class IdempotencyMismatchError(DomainError):
    code = "IDEMPOTENCY_MISMATCH"
    default_message = "Ключ идемпотентности уже использован с другими данными"


class InvalidStateError(DomainError):
    code = "INVALID_STATE"
    default_message = "Операция недоступна в текущем состоянии"


class DomainValidationError(DomainError):
    code = "VALIDATION_ERROR"
    default_message = "Некорректные данные запроса"
