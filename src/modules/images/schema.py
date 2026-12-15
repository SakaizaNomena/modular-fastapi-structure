from datetime import datetime

from pydantic import BaseModel


class ImageResponse(BaseModel):
    id: int
    filename: str
    original_name: str
    content_type: str
    size: int
    user_id: int
    created_at: datetime
    updated_at: datetime
