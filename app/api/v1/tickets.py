
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.db.session import get_db
from app.models.ticket import Ticket, TicketStatus
from app.models.user import User, UserRole
from app.schemas.ticket import (
    TicketCreate,
    TicketResponse,
    TicketUpdate,
)
from app.services.ticket_service import (
    create_ticket,
    get_ticket_by_id,
    get_user_tickets,
    update_ticket,
)

router = APIRouter(prefix="/tickets", tags=["Tickets"])


def get_accessible_ticket(
    db: Session,
    ticket_id: int,
    current_user: User,
) -> Ticket:
    ticket = get_ticket_by_id(db, ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found.",
        )

    if current_user.role == UserRole.ADMIN:
        return ticket

    if current_user.role == UserRole.CUSTOMER:
        if ticket.customer_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found.",
            )
        return ticket

    if current_user.role == UserRole.AGENT:
        if ticket.assigned_agent_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found.",
            )
        return ticket

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this ticket.",
    )


@router.post(
    "/",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_ticket(
    ticket_data: TicketCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> Ticket:
    if current_user.role != UserRole.CUSTOMER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers can create tickets.",
        )

    return create_ticket(db, ticket_data, current_user)


@router.get(
    "/",
    response_model=list[TicketResponse],
)
def list_tickets(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> list[Ticket]:
    return get_user_tickets(db, current_user)


@router.get(
    "/{ticket_id}",
    response_model=TicketResponse,
)
def retrieve_ticket(
    ticket_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> Ticket:
    return get_accessible_ticket(db, ticket_id, current_user)


@router.patch(
    "/{ticket_id}",
    response_model=TicketResponse,
)
def modify_ticket(
    ticket_id: int,
    ticket_data: TicketUpdate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> Ticket:
    ticket = get_accessible_ticket(db, ticket_id, current_user)

    update_data = ticket_data.model_dump(exclude_unset=True)

    if current_user.role == UserRole.CUSTOMER:
        if ticket.status != TicketStatus.OPEN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only open tickets can be edited by customers.",
            )

        allowed_fields = {"subject", "description", "category"}
        if not set(update_data).issubset(allowed_fields):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customers cannot change ticket priority, status, or assignment.",
            )

    elif current_user.role == UserRole.AGENT:
        allowed_fields = {"status", "priority"}
        if not set(update_data).issubset(allowed_fields):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Agents can only change ticket status and priority.",
            )

    elif current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this ticket.",
        )

    if "assigned_agent_id" in update_data:
        agent_id = update_data["assigned_agent_id"]

        if agent_id is not None:
            agent = db.get(User, agent_id)

            if agent is None or agent.role != UserRole.AGENT:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Assigned user must be an existing support agent.",
                )

            if not agent.is_active:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Cannot assign a ticket to an inactive agent.",
                )

    return update_ticket(db, ticket, ticket_data)
