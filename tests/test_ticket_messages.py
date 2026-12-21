
from types import SimpleNamespace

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


def create_test_user(role: UserRole, email: str) -> User:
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


def test_customer_can_send_and_list_ticket_messages(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "messagecustomer@example.com",
    )
    ticket = create_test_ticket(customer)

    send_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "I need help with my account."},
    )

    assert send_response.status_code == 201

    sent_message = send_response.json()

    assert sent_message["body"] == "I need help with my account."
    assert sent_message["ticket_id"] == ticket.id
    assert sent_message["author_id"] == customer.id

    list_response = client.get(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
    )

    assert list_response.status_code == 200

    messages = list_response.json()

    assert len(messages) == 1
    assert messages[0]["id"] == sent_message["id"]


def test_customer_cannot_access_another_customers_messages(
    client: TestClient,
):
    customer_one = create_test_user(
        UserRole.CUSTOMER,
        "messagecustomerone@example.com",
    )
    customer_two = create_test_user(
        UserRole.CUSTOMER,
        "messagecustomertwo@example.com",
    )

    ticket = create_test_ticket(customer_two)

    send_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer_one),
        json={"body": "Unauthorized message."},
    )

    list_response = client.get(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer_one),
    )

    assert send_response.status_code == 404
    assert list_response.status_code == 404


def test_assigned_agent_can_send_and_list_messages(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "agentmessagecustomer@example.com",
    )
    agent = create_test_user(
        UserRole.AGENT,
        "assignedmessageagent@example.com",
    )

    ticket = create_test_ticket(customer, agent)

    send_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(agent),
        json={"body": "I am investigating your issue."},
    )

    assert send_response.status_code == 201
    assert send_response.json()["author_id"] == agent.id

    list_response = client.get(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(agent),
    )

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1


def test_unassigned_agent_cannot_access_ticket_messages(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "unassignedmessagecustomer@example.com",
    )
    agent = create_test_user(
        UserRole.AGENT,
        "unassignedmessageagent@example.com",
    )

    ticket = create_test_ticket(customer)

    send_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(agent),
        json={"body": "Unauthorized agent message."},
    )

    list_response = client.get(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(agent),
    )

    assert send_response.status_code == 404
    assert list_response.status_code == 404


def test_admin_can_access_any_ticket_messages(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "adminmessagecustomer@example.com",
    )
    admin = create_test_user(
        UserRole.ADMIN,
        "messageadmin@example.com",
    )

    ticket = create_test_ticket(customer)

    send_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(admin),
        json={"body": "Admin support response."},
    )

    assert send_response.status_code == 201
    assert send_response.json()["author_id"] == admin.id

    list_response = client.get(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(admin),
    )

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1


def test_listing_messages_requires_authentication(
    client: TestClient,
):
    response = client.get(
        "/api/v1/tickets/1/messages",
    )

    assert response.status_code == 401


def test_sending_messages_requires_authentication(
    client: TestClient,
):
    response = client.post(
        "/api/v1/tickets/1/messages",
        json={"body": "Unauthenticated message."},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        "",
        "   ",
    ],
)
def test_message_rejects_empty_or_whitespace_body(
    client: TestClient,
    body: str,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "emptymessagecustomer@example.com",
    )
    ticket = create_test_ticket(customer)

    response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": body},
    )

    assert response.status_code == 422


def test_message_rejects_body_longer_than_10000_characters(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "longmessagecustomer@example.com",
    )
    ticket = create_test_ticket(customer)

    response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "a" * 10001},
    )

    assert response.status_code == 422


def test_message_body_is_trimmed(client: TestClient):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "trimmessagecustomer@example.com",
    )
    ticket = create_test_ticket(customer)

    response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "  Please help me.  "},
    )

    assert response.status_code == 201
    assert response.json()["body"] == "Please help me."


def test_message_author_cannot_be_supplied_by_client(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "authorcustomer@example.com",
    )
    other_customer = create_test_user(
        UserRole.CUSTOMER,
        "otherauthorcustomer@example.com",
    )

    ticket = create_test_ticket(customer)

    response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={
            "body": "My message.",
            "author_id": other_customer.id,
        },
    )

    assert response.status_code == 201
    assert response.json()["author_id"] == customer.id


def test_ticket_messages_are_returned_in_chronological_order(
    client: TestClient,
):
    customer = create_test_user(
        UserRole.CUSTOMER,
        "chronologicalmessagecustomer@example.com",
    )
    ticket = create_test_ticket(customer)

    first_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "First message."},
    )

    second_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "Second message."},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    list_response = client.get(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
    )

    assert list_response.status_code == 200

    messages = list_response.json()

    assert [message["body"] for message in messages] == [
        "First message.",
        "Second message.",
    ]

def test_customer_can_upload_and_download_ticket_attachment(
    client: TestClient,
    tmp_path,
    monkeypatch,
):
    settings = SimpleNamespace(
        attachment_storage_path=tmp_path,
        max_attachment_size_bytes=1024,
    )

    monkeypatch.setattr(
        "app.services.attachment_service.get_settings",
        lambda: settings,
    )
    monkeypatch.setattr(
        "app.api.v1.ticket_messages.get_settings",
        lambda: settings,
    )

    customer = create_test_user(
        UserRole.CUSTOMER,
        "attachmentcustomer@example.com",
    )
    ticket = create_test_ticket(customer)

    message_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "Please see the attached file."},
    )

    assert message_response.status_code == 201
    message_id = message_response.json()["id"]

    upload_response = client.post(
        (
            f"/api/v1/tickets/{ticket.id}/messages/"
            f"{message_id}/attachments"
        ),
        headers=get_auth_headers(customer),
        files={"file": ("notes.txt", b"Hello SupportFlow!", "text/plain")},
    )

    assert upload_response.status_code == 201

    attachment = upload_response.json()

    assert attachment["original_filename"] == "notes.txt"
    assert attachment["content_type"] == "text/plain"
    assert attachment["size_bytes"] == len(b"Hello SupportFlow!")
    assert len(list(tmp_path.iterdir())) == 1

    download_response = client.get(
        (
            f"/api/v1/tickets/{ticket.id}/attachments/"
            f"{attachment['id']}/download"
        ),
        headers=get_auth_headers(customer),
    )

    assert download_response.status_code == 200
    assert download_response.content == b"Hello SupportFlow!"
    assert download_response.headers["x-content-type-options"] == "nosniff"


def test_customer_cannot_upload_attachment_to_another_customers_ticket(
    client: TestClient,
):
    owner = create_test_user(
        UserRole.CUSTOMER,
        "attachmentowner@example.com",
    )
    other_customer = create_test_user(
        UserRole.CUSTOMER,
        "attachmentother@example.com",
    )
    ticket = create_test_ticket(owner)

    message_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(owner),
        json={"body": "Private message."},
    )

    assert message_response.status_code == 201
    message_id = message_response.json()["id"]

    response = client.post(
        (
            f"/api/v1/tickets/{ticket.id}/messages/"
            f"{message_id}/attachments"
        ),
        headers=get_auth_headers(other_customer),
        files={"file": ("notes.txt", b"Unauthorized", "text/plain")},
    )

    assert response.status_code == 404


def test_attachment_upload_rejects_unsupported_file_type(
    client: TestClient,
    tmp_path,
    monkeypatch,
):
    settings = SimpleNamespace(
        attachment_storage_path=tmp_path,
        max_attachment_size_bytes=1024,
    )

    monkeypatch.setattr(
        "app.services.attachment_service.get_settings",
        lambda: settings,
    )

    customer = create_test_user(
        UserRole.CUSTOMER,
        "invalidattachment@example.com",
    )
    ticket = create_test_ticket(customer)

    message_response = client.post(
        f"/api/v1/tickets/{ticket.id}/messages",
        headers=get_auth_headers(customer),
        json={"body": "Testing invalid attachment."},
    )

    message_id = message_response.json()["id"]

    response = client.post(
        (
            f"/api/v1/tickets/{ticket.id}/messages/"
            f"{message_id}/attachments"
        ),
        headers=get_auth_headers(customer),
        files={"file": ("malware.exe", b"not allowed", "application/octet-stream")},
    )

    assert response.status_code == 415
    assert list(tmp_path.iterdir()) == []
