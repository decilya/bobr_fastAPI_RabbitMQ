from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class TaskCreate(BaseModel):
    payload: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Произвольная строка для обработки"
    )

class TaskResponse(BaseModel):
    id: str
    payload: str
    status: str
    result: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True