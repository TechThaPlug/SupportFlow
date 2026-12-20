
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.api.v1.tickets import get_accessible_ticket
from app.db.session import get_db
from app.models.ticket_message import TicketMessage
from app.schemas.ticket_message import (
    TicketMessageCreate,
    TicketMessageResponse,
)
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
