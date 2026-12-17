# SupportFlow

An AI-assisted customer support platform built with Python and FastAPI.

SupportFlow is designed to help businesses manage customer support requests through a secure, scalable API, with plans for AI-powered assistance and intelligent ticket management.

## Tech Stack

- **Backend:** Python, FastAPI
- **Database:** PostgreSQL
- **ORM:** SQLAlchemy
- **Migrations:** Alembic
- **Authentication:** JWT (JSON Web Tokens)
- **Password Security:** Argon2
- **Validation:** Pydantic
- **Testing:** Pytest, HTTPX

## Current Features

- User registration
- Secure password hashing with Argon2
- User login and JWT authentication
- Protected user profile endpoint
- Account activation checks
- PostgreSQL database integration
- Database migrations with Alembic
- Automated API and security tests

## Getting Started

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd supportflow
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -e ".[dev]"
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Update `.env` with your local PostgreSQL credentials and a secure JWT secret.

Never commit your `.env` file.

### 5. Run database migrations

```bash
alembic upgrade head
```

### 6. Start the development server

```bash
uvicorn app.main:app --reload
```

API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## Running Tests

```bash
pytest -v
```

## Project Structure

```text
supportflow/
├── alembic/
│   └── versions/
├── app/
│   ├── api/
│   │   └── v1/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   └── services/
├── tests/
├── .env.example
├── alembic.ini
├── pyproject.toml
└── requirements.txt
```

## Roadmap

- [ ] Customer support ticket management
- [ ] Ticket assignment and status tracking
- [ ] Ticket comments and conversation history
- [ ] Role-based access control
- [ ] AI-powered response suggestions
- [ ] AI-assisted ticket classification
- [ ] API rate limiting and enhanced security
- [ ] Production deployment

## License

This project is currently under development.
