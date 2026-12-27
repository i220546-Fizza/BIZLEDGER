"""Query parameters shared by the record lists."""

from typing import Annotated

from fastapi import Query

SearchText = Annotated[str, Query(max_length=200, description="Words to look for")]
PageNumber = Annotated[int, Query(ge=1, le=100_000)]
