import os
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from pypdf import PdfReader


def safe_pdf_upload_path(instance, filename):
    """Generates an unpredictable UUID-based filename inside books/ to prevent path traversal."""
    ext = os.path.splitext(filename)[1].lower()
    if ext != '.pdf':
        ext = '.pdf'
    return f'books/{uuid.uuid4().hex}{ext}'


def validate_pdf_upload(uploaded_file):
    """
    Validates that an uploaded file is a genuine, non-oversized PDF:
    1. File extension must be .pdf
    2. Size must not exceed MAX_PDF_UPLOAD_SIZE
    3. Magic bytes must begin with %PDF-
    4. Content must parse as a valid PDF structure via pypdf
    """
    if not uploaded_file:
        return

    name = getattr(uploaded_file, 'name', '')
    if not name.lower().endswith('.pdf'):
        raise ValidationError('Only .pdf files are allowed.')

    max_size = getattr(settings, 'MAX_PDF_UPLOAD_SIZE', 15 * 1024 * 1024)
    if uploaded_file.size > max_size:
        max_mb = max_size / (1024 * 1024)
        raise ValidationError(f'PDF file exceeds maximum allowed size of {max_mb:.1f} MB.')

    content_type = getattr(uploaded_file, 'content_type', None)
    allowed_mimes = {'application/pdf', 'application/x-pdf', 'application/octet-stream'}
    if content_type and content_type.lower() not in allowed_mimes:
        raise ValidationError('Invalid file MIME type. Expected application/pdf.')

    pos = uploaded_file.tell() if hasattr(uploaded_file, 'tell') else 0
    try:
        uploaded_file.seek(0)
        header = uploaded_file.read(5)
        if header != b'%PDF-':
            raise ValidationError('File content is not a valid PDF document.')
        uploaded_file.seek(0)
        reader = PdfReader(uploaded_file)
        if len(reader.pages) < 1:
            raise ValidationError('Uploaded PDF contains no pages.')
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(f'Uploaded file could not be verified as a valid PDF: {exc}')
    finally:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(pos)
