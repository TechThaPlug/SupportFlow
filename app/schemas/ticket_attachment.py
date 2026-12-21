
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TicketAttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message_id: int
    uploaded_by_id: int
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime
