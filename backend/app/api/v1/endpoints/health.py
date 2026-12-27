from fastapi import APIRouter, Response

from app.core.config import get_settings
from app.db.session import get_engine
from app.schemas.health import HealthRead
from app.services.health import check_health

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", responses={503: {"model": HealthRead}})
def read_health(response: Response) -> HealthRead:
    """Report the API, database and migration state. 503 when it cannot serve requests."""
    health = check_health(get_engine(), get_settings())
    if health.status != "ok":
        response.status_code = 503
    return health


@router.get("/live")
def read_liveness() -> dict[str, str]:
    """Report only that the process is running."""
    return {"status": "ok"}
