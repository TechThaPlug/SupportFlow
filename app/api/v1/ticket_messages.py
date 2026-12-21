
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.api.v1.tickets import get_accessible_ticket
from app.core.config import get_settings
from app.db.session import get_db
from app.models.ticket_attachment import TicketAttachment
from app.models.ticket_message import TicketMessage
from app.schemas.ticket_attachment import TicketAttachmentResponse
from app.schemas.ticket_message import (
    TicketMessageCreate,
    TicketMessageResponse,
)
from app.services.attachment_service import create_message_attachment
from app.services.ticket_message_service import (
    create_ticket_message,
    get_ticket_messages,
)

router = APIRouter(prefix="/tickets", tags=["Ticket Messages"])


@router.get(
    "/{ticket_id}/messages",
    response_model=list[TicketMessageResponse],
)
def list_ticket_messages(
    ticket_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> list[TicketMessage]:
    get_accessible_ticket(db, ticket_id, current_user)
    return get_ticket_messages(db, ticket_id)


@router.post(
    "/{ticket_id}/messages",
    response_model=TicketMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_ticket_message(
    ticket_id: int,
    message_data: TicketMessageCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> TicketMessage:
    ticket = get_accessible_ticket(db, ticket_id, current_user)

    return create_ticket_message(
        db,
        ticket,
        current_user,
        message_data.body,
    )


@router.post(
    "/{ticket_id}/messages/{message_id}/attachments",
    response_model=TicketAttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_message_attachment(
    ticket_id: int,
    message_id: int,
    current_user: CurrentUser,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    get_accessible_ticket(db, ticket_id, current_user)

    message = db.get(TicketMessage, message_id)

    if message is None or message.ticket_id != ticket_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket message not found.",
        )

    return await create_message_attachment(
        db=db,
        message=message,
        uploader=current_user,
        upload=file,
    )
@router.get(
    "/{ticket_id}/attachments/{attachment_id}/download",
)
def download_ticket_attachment(
    ticket_id: int,
    attachment_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    get_accessible_ticket(db, ticket_id, current_user)

    statement = (
        select(TicketAttachment)
        .join(
            TicketMessage,
            TicketAttachment.message_id == TicketMessage.id,
        )
        .where(
            TicketAttachment.id == attachment_id,
            TicketMessage.ticket_id == ticket_id,
        )
    )

    attachment = db.scalar(statement)

    if attachment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    settings = get_settings()
    storage_path = settings.attachment_storage_path.resolve()
    file_path = (storage_path / attachment.stored_filename).resolve()

    if (
        file_path.parent != storage_path
        or not file_path.is_file()
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment file not found.",
        )

    return FileResponse(
        path=file_path,
        media_type=attachment.content_type,
        filename=attachment.original_filename,
        headers={"X-Content-Type-Options": "nosniff"},
    )