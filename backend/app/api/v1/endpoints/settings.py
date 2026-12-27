import uuid

from fastapi import APIRouter

from app.api.deps import CanManageSettings, CanViewInvoices
from app.db.session import SessionDep
from app.schemas.settings import (
    DocumentSettings,
    SequenceKind,
    SequenceRead,
    SequenceUpdate,
    TaxRateCreate,
    TaxRateRead,
)
from app.services import doc_settings

router = APIRouter(prefix="/companies/{company_id}/settings", tags=["settings"])


@router.get("/documents")
def read_document_settings(session: SessionDep, allowed: CanViewInvoices) -> DocumentSettings:
    return doc_settings.read(session, allowed.company)


@router.put("/documents")
def update_document_settings(
    data: DocumentSettings, session: SessionDep, allowed: CanManageSettings
) -> DocumentSettings:
    caller = allowed.caller
    return doc_settings.update(session, allowed.company, data, caller.user, caller.ip)


@router.get("/tax-rates")
def list_tax_rates(session: SessionDep, allowed: CanViewInvoices) -> list[TaxRateRead]:
    rates = doc_settings.list_tax_rates(session, allowed.company)
    return [TaxRateRead.model_validate(rate, from_attributes=True) for rate in rates]


@router.post("/tax-rates", status_code=201)
def add_tax_rate(
    data: TaxRateCreate, session: SessionDep, allowed: CanManageSettings
) -> TaxRateRead:
    caller = allowed.caller
    rate = doc_settings.add_tax_rate(session, allowed.company, data, caller.user, caller.ip)
    return TaxRateRead.model_validate(rate, from_attributes=True)


@router.delete("/tax-rates/{tax_rate_id}", status_code=204)
def delete_tax_rate(
    tax_rate_id: uuid.UUID, session: SessionDep, allowed: CanManageSettings
) -> None:
    caller = allowed.caller
    doc_settings.delete_tax_rate(session, allowed.company, tax_rate_id, caller.user, caller.ip)


@router.get("/numbering")
def list_numbering(session: SessionDep, allowed: CanManageSettings) -> list[SequenceRead]:
    rows = doc_settings.list_sequences(session, allowed.company)
    return [SequenceRead.model_validate(row, from_attributes=True) for row in rows]


@router.put("/numbering/{kind}")
def update_numbering(
    kind: SequenceKind, data: SequenceUpdate, session: SessionDep, allowed: CanManageSettings
) -> SequenceRead:
    caller = allowed.caller
    row = doc_settings.update_sequence(session, allowed.company, kind, data, caller.user, caller.ip)
    return SequenceRead.model_validate(row, from_attributes=True)
