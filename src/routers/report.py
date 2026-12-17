from typing import Annotated

from fastapi import APIRouter, Path, Response

from src.core.config import get_settings
from src.core.dependencies import CurrentAdminDep, ReportServiceDep
from src.schemas.error import ErrorResponse
from src.schemas.report import CreateReportRequest, ReportResponse

router = APIRouter(
    prefix="/utilization-reports",
    tags=["reports"],
)

ERRORS = {code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422)}


@router.post(
    "",
    status_code=201,
    response_model=ReportResponse,
    operation_id="createUtilizationReport",
    responses={
        **ERRORS,
        201: {"headers": {"Location": {"schema": {"type": "string"}}}},
    },
)
async def create_report(
    payload: CreateReportRequest,
    response: Response,
    user: CurrentAdminDep,
    service: ReportServiceDep,
):
    report = await service.create(payload)

    response.headers["Location"] = (
        f"{get_settings().api_prefix}/utilization-reports/{report.id}"
    )

    return report


@router.get(
    "/{report_id}",
    response_model=ReportResponse,
    operation_id="getUtilizationReport",
    responses=ERRORS,
)
async def get_report(
    report_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    user: CurrentAdminDep,
    service: ReportServiceDep,
):
    return await service.get(report_id)
