from typing import Literal
from pydantic import BaseModel, Field

class RequestClassification(BaseModel):
    category: Literal[
        "calculator",
        "notes",
        "date_time",
        "general"
    ]

    requires_tool: bool

    reason: str= Field(
        min_length=3,
        max_length=200
    )

