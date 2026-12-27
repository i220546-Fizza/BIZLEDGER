from typing import Literal

from pydantic import BaseModel


class HealthRead(BaseModel):
    status: Literal["ok", "unavailable"]
    version: str
    environment: str
    database: Literal["connected", "disconnected"]
    migrations: Literal["current", "pending", "unknown"]
