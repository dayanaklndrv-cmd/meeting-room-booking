from fastapi import APIRouter

from src.core.dependencies import AuthServiceDep
from src.schemas.auth import TokenRequest, TokenResponse
from src.schemas.error import ErrorResponse

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


@router.post(
    "/token",
    response_model=TokenResponse,
    status_code=200,
    operation_id="issueToken",
    summary="Получить токен доступа",
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Ошибка аутентификации",
        },
        422: {
            "model": ErrorResponse,
            "description": "Ошибка валидации",
        },
    },
)
async def issue_token(
    payload: TokenRequest,
    service: AuthServiceDep,
) -> TokenResponse:
    access_token = await service.authenticate(
        username=payload.username,
        password=payload.password,
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
    )
