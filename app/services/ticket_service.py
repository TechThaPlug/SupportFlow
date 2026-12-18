
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.user import User, UserRole
from app.schemas.ticket import TicketCreate, TicketUpdate


def create_ticket(
    db: Session,
    ticket_data: TicketCreate,
    customer: User,
) -> Ticket:
    ticket = Ticket(
        subject=ticket_data.subject.strip(),
        description=ticket_data.description.strip(),
        category=ticket_data.category,
        priority=ticket_data.priority,
        customer_id=customer.id,
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return ticket


def get_ticket_by_id(
    db: Session,
    ticket_id: int,
) -> Ticket | None:
    return db.get(Ticket, ticket_id)


def get_user_tickets(
    db: Session,
    user: User,
) -> list[Ticket]:
    statement = select(Ticket).order_by(Ticket.created_at.desc())

    if user.role == UserRole.CUSTOMER:
        statement = statement.where(
            Ticket.customer_id == user.id
        )
    elif user.role == UserRole.AGENT:
        statement = statement.where(
            Ticket.assigned_agent_id == user.id
        )

    return list(db.scalars(statement).all())


def update_ticket(
    db: Session,
    ticket: Ticket,
    ticket_data: TicketUpdate,
) -> Ticket:
    update_data = ticket_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(ticket, field, value)

    db.commit()
    db.refresh(ticket)

    return ticket
