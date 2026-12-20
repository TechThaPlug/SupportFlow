
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_message import TicketMessage
from app.models.user import User


def create_ticket_message(
    db: Session,
    ticket: Ticket,
    author: User,
    body: str,
) -> TicketMessage:
    message = TicketMessage(
        ticket_id=ticket.id,
        author_id=author.id,
        body=body,
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def get_ticket_messages(
    db: Session,
    ticket_id: int,
) -> list[TicketMessage]:
    statement = (
        select(TicketMessage)
        .where(TicketMessage.ticket_id == ticket_id)
        .order_by(TicketMessage.created_at.asc(), TicketMessage.id.asc())
    )

    return list(db.scalars(statement).all())
