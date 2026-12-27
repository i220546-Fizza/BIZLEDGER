import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import CallerDep, CanViewPayments, CanViewReports
from app.api.pdf import pdf_response
from app.core.errors import AppError
from app.core.permissions import Perm
from app.db.session import SessionDep
from app.documents import report as files
from app.schemas.payment import CustomerBalance
from app.schemas.report import Format, Report, ReportName
from app.services import access, doc_settings, payments, reports
from app.services.reports import Period

router = APIRouter(tags=["reports"])


def _period(date_from: date | None = None, date_to: date | None = None) -> Period:
    return Period(date_from, date_to)


PeriodDep = Annotated[Period, Depends(_period)]
FormatParam = Annotated[Format, Query(alias="format")]


def _respond(report: Report, output: Format, accent: str) -> Report | Response:
    name = report.title.lower().replace(" ", "-")
    if output == "csv":
        return Response(
            files.to_csv(report),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
        )
    if output == "pdf":
        return pdf_response(files.to_pdf(report, accent), name)
    return report


@router.get("/reports/company-sales", response_model=Report)
def read_company_sales(
    session: SessionDep, caller: CallerDep, period: PeriodDep, output: FormatParam = "json"
):
    """Side by side, for the companies whose reports the caller may see."""
    companies = [
        company
        for company, _, permissions in access.list_company_access(session, caller.user)
        if Perm.REPORTS_VIEW in permissions
    ]
    if not companies:
        raise AppError(403, "forbidden", "Your role does not allow this.")
    report = reports.by_company(session, companies, period)
    return _respond(report, output, doc_settings.DEFAULTS.accent_color)


@router.get("/companies/{company_id}/reports/{report_name}", response_model=Report)
def read_report(
    report_name: ReportName,
    session: SessionDep,
    allowed: CanViewReports,
    period: PeriodDep,
    output: FormatParam = "json",
):
    report = reports.build(session, allowed.company, report_name, period)
    return _respond(report, output, doc_settings.read(session, allowed.company).accent_color)


@router.get("/companies/{company_id}/customers/{customer_id}/ledger", response_model=Report)
def read_ledger(
    customer_id: uuid.UUID,
    session: SessionDep,
    allowed: CanViewPayments,
    period: PeriodDep,
    output: FormatParam = "json",
):
    report = reports.ledger(session, allowed.company, customer_id, period)
    return _respond(report, output, doc_settings.read(session, allowed.company).accent_color)


@router.get("/companies/{company_id}/customers/{customer_id}/balance")
def read_balance(
    customer_id: uuid.UUID, session: SessionDep, allowed: CanViewPayments
) -> CustomerBalance:
    return payments.balance_of(session, allowed.company, customer_id)
