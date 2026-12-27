from fastapi import APIRouter, Depends

from app.api.deps import require_pre_auth_environment
from app.db.session import SessionDep
from app.schemas.company import CompanySummary
from app.services import companies

router = APIRouter(
    prefix="/companies",
    tags=["companies"],
    dependencies=[Depends(require_pre_auth_environment)],
)


@router.get("")
def list_companies(session: SessionDep) -> list[CompanySummary]:
    return companies.list_companies(session)
