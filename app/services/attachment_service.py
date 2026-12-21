
import csv
import io
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ticket_attachment import TicketAttachment
from app.models.ticket_message import TicketMessage
from app.models.user import User

ALLOWED_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".csv": "text/csv",
}

SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}


def validate_attachment(
    filename: str | None,
    content_type: str | None,
    file_content: bytes,
) -> tuple[str, str]:
    settings = get_settings()

    if not filename:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A filename is required.",
        )

    safe_filename = Path(filename).name

    if (
        safe_filename != filename
        or "\\" in filename
        or "\x00" in filename
        or safe_filename in {"", ".", ".."}
        or len(safe_filename) > 255
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid filename.",
        )

    extension = Path(safe_filename).suffix.lower()
    expected_content_type = ALLOWED_CONTENT_TYPES.get(extension)

    if expected_content_type is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File type is not allowed.",
        )

    if content_type != expected_content_type:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File content type does not match its extension.",
        )

    if not file_content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Empty files are not allowed.",
        )

    if len(file_content) > settings.max_attachment_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the maximum allowed size.",
        )

    signatures = SIGNATURES.get(extension)

    if signatures and not any(
        file_content.startswith(signature) for signature in signatures
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File content does not match the declared file type.",
        )

    if extension == ".txt":
        try:
            file_content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Text files must use UTF-8 encoding.",
            ) from exc

    if extension == ".csv":
        try:
            decoded_content = file_content.decode("utf-8")
            csv.reader(io.StringIO(decoded_content)).__next__()
        except (UnicodeDecodeError, StopIteration, csv.Error) as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Invalid UTF-8 CSV file.",
            ) from exc

    return safe_filename, expected_content_type


def store_attachment(file_content: bytes) -> str:
    settings = get_settings()

    storage_path = settings.attachment_storage_path
    storage_path.mkdir(parents=True, exist_ok=True)

    stored_filename = str(uuid4())
    destination = storage_path / stored_filename
    file_created = False

    try:
        with destination.open("xb") as attachment_file:
            file_created = True
            attachment_file.write(file_content)
    except Exception:
        if file_created:
            destination.unlink(missing_ok=True)
        raise

    return stored_filename


def delete_stored_attachment(stored_filename: str) -> None:
    settings = get_settings()
    destination = settings.attachment_storage_path / stored_filename
    destination.unlink(missing_ok=True)


def create_attachment_record(
    db: Session,
    message: TicketMessage,
    uploader: User,
    original_filename: str,
    stored_filename: str,
    content_type: str,
    size_bytes: int,
) -> TicketAttachment:
    attachment = TicketAttachment(
        message_id=message.id,
        uploaded_by_id=uploader.id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        content_type=content_type,
        size_bytes=size_bytes,
    )

    try:
        db.add(attachment)
        db.commit()
        db.refresh(attachment)
    except Exception:
        db.rollback()
        raise

    return attachment


async def create_message_attachment(
    db: Session,
    message: TicketMessage,
    uploader: User,
    upload: UploadFile,
) -> TicketAttachment:
    settings = get_settings()

    try:
        file_content = await upload.read(
            settings.max_attachment_size_bytes + 1
        )

        original_filename, content_type = validate_attachment(
            upload.filename,
            upload.content_type,
            file_content,
        )

        stored_filename = store_attachment(file_content)

        try:
            return create_attachment_record(
                db=db,
                message=message,
                uploader=uploader,
                original_filename=original_filename,
                stored_filename=stored_filename,
                content_type=content_type,
                size_bytes=len(file_content),
            )
        except Exception:
            delete_stored_attachment(stored_filename)
            raise
    finally:
        await upload.close()
