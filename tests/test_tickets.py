import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.ticket import Ticket
from app.models.user import User, UserRole
from app.services.auth_service import create_user_access_token

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


@pytest.fixture
def client():
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)


def create_test_user(
    role: UserRole,
    email: str,
) -> User:
    db: Session = TestingSessionLocal()

    try:
        user = User(
            email=email,
            full_name=f"Test {role.value.title()}",
            hashed_password=hash_password("StrongTestPassword123!"),
            role=role,
            is_active=True,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user
    finally:
        db.close()


def get_auth_headers(user: User) -> dict[str, str]:
    token = create_user_access_token(user)

    return {"Authorization": f"Bearer {token}"}


def create_test_ticket(
    customer: User,
    assigned_agent: User | None = None,
) -> Ticket:
    db: Session = TestingSessionLocal()

    try:
        ticket = Ticket(
            subject="Test support ticket",
            description="This is a test support ticket description.",
            customer_id=customer.id,
            assigned_agent_id=(
                assigned_agent.id if assigned_agent else None
            ),
        )

        db.add(ticket)
        db.commit()
        db.refresh(ticket)

        return ticket
    finally:
        db.close()


def test_create_ticket_successfully(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "ticketcustomer@example.com",
    )

    response = client.post(
        "/api/v1/tickets/",
        headers=get_auth_headers(customer),
        json={
            "subject": "Cannot access my account",
            "description": "I cannot access my account after resetting my password.",
            "category": "account",
            "priority": "high",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["subject"] == "Cannot access my account"
    assert data["category"] == "account"
    assert data["priority"] == "high"
    assert data["status"] == "open"
    assert data["customer_id"] == customer.id
    assert data["assigned_agent_id"] is None


def test_create_ticket_requires_authentication(client: TestClient):
    response = client.post(
        "/api/v1/tickets/",
        json={
            "subject": "Cannot access my account",
            "description": "I cannot access my account after resetting my password.",
        },
    )

    assert response.status_code == 401


def test_agent_cannot_create_ticket(client: TestClient):
    agent = create_test_user(
        UserRole.AGENT,
        "ticketagent@example.com",
    )

    response = client.post(
        "/api/v1/tickets/",
        headers=get_auth_headers(agent),
        json={
            "subject": "Cannot access my account",
            "description": "I cannot access my account after resetting my password.",
        },
    )

    assert response.status_code == 403


def test_customer_can_only_view_own_tickets(client: TestClient):
    customer_one = create_test_user(
        UserRole.CUSTOMER,
        "customerone@example.com",
    )
    customer_two = create_test_user(
        UserRole.CUSTOMER,
        "customertwo@example.com",
    )

    own_ticket = create_test_ticket(customer_one)
    create_test_ticket(customer_two)

    response = client.get(
        "/api/v1/tickets/",
        headers=get_auth_headers(customer_one),
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == own_ticket.id


def test_customer_cannot_view_another_customers_ticket(
    client: TestClient,
):
    customer_one = create_test_user(
        UserRole.CUSTOMER,
        "customerthree@example.com",
    )
    customer_two = create_test_user(
        UserRole.CUSTOMER,
        "customerfour@example.com",
    )

    other_ticket = create_test_ticket(customer_two)

    response = client.get(
        f"/api/v1/tickets/{other_ticket.id}",
        headers=get_auth_headers(customer_one),
    )

    assert response.status_code == 404


def test_agent_can_only_view_assigned_tickets(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "agentcustomer@example.com",
    )
    agent_one = create_test_user(
        UserRole.AGENT,
        "agentone@example.com",
    )
    agent_two = create_test_user(
        UserRole.AGENT,
        "agenttwo@example.com",
    )

    assigned_ticket = create_test_ticket(customer, agent_one)
    create_test_ticket(customer, agent_two)

    response = client.get(
        "/api/v1/tickets/",
        headers=get_auth_headers(agent_one),
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == assigned_ticket.id


def test_agent_cannot_view_unassigned_ticket(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "unassignedcustomer@example.com",
    )
    agent = create_test_user(
        UserRole.AGENT,
        "unassignedagent@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.get(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(agent),
    )

    assert response.status_code == 404


def test_admin_can_view_all_tickets(client: TestClient):
    customer_one = create_test_user(
        UserRole.CUSTOMER,
        "admincustomerone@example.com",
    )
    customer_two = create_test_user(
        UserRole.CUSTOMER,
        "admincustomertwo@example.com",
    )
    admin = create_test_user(
        UserRole.ADMIN,
        "ticketadmin@example.com",
    )

    create_test_ticket(customer_one)
    create_test_ticket(customer_two)

    response = client.get(
        "/api/v1/tickets/",
        headers=get_auth_headers(admin),
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_customer_cannot_change_ticket_priority(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "prioritycustomer@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(customer),
        json={"priority": "urgent"},
    )

    assert response.status_code == 403


def test_agent_can_update_assigned_ticket_status(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "statuscustomer@example.com",
    )
    agent = create_test_user(
        UserRole.AGENT,
        "statusagent@example.com",
    )

    ticket = create_test_ticket(customer, agent)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(agent),
        json={"status": "in_progress"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"


def test_admin_can_assign_ticket_to_agent(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "assignmentcustomer@example.com",
    )
    agent = create_test_user(
        UserRole.AGENT,
        "assignmentagent@example.com",
    )
    admin = create_test_user(
        UserRole.ADMIN,
        "assignmentadmin@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(admin),
        json={"assigned_agent_id": agent.id},
    )

    assert response.status_code == 200
    assert response.json()["assigned_agent_id"] == agent.id


def test_admin_cannot_assign_ticket_to_customer(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "invalidassignmentcustomer@example.com",
    )
    admin = create_test_user(
        UserRole.ADMIN,
        "invalidassignmentadmin@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(admin),
        json={"assigned_agent_id": customer.id},
    )

    assert response.status_code == 422


def test_ticket_not_found_returns_404(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "missingticketcustomer@example.com",
    )

    response = client.get(
        "/api/v1/tickets/99999",
        headers=get_auth_headers(customer),
    )

    assert response.status_code == 404


def test_invalid_ticket_data_returns_validation_error(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "invalidticketcustomer@example.com",
    )

    response = client.post(
        "/api/v1/tickets/",
        headers=get_auth_headers(customer),
        json={
            "subject": "Bad",
            "description": "Short",
        },
    )

    assert response.status_code == 422
def test_empty_ticket_update_returns_validation_error(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "emptyupdatecustomer@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(customer),
        json={},
    )

    assert response.status_code == 422


def test_ticket_update_rejects_null_subject(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "nullsubjectcustomer@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=get_auth_headers(customer),
        json={"subject": None},
    )

    assert response.status_code == 422