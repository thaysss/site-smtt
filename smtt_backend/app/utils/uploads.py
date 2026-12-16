"""Validation and storage helpers for user-controlled uploads."""
import mimetypes
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import boto3
from botocore.config import Config
from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}


def validate_upload(storage, allowed_extensions=None):
    """Validate filename extension, magic bytes and size without consuming the stream."""
    if not storage or not storage.filename:
        return False
    extension = Path(storage.filename).suffix.lower()
    allowed = set(allowed_extensions or _SIGNATURES)
    if extension not in allowed or extension not in _SIGNATURES:
        return False

    stream = storage.stream
    position = stream.tell()
    try:
        header = stream.read(12)
        if not any(header.startswith(signature) for signature in _SIGNATURES[extension]):
            return False
        stream.seek(0, 2)
        size = stream.tell()
        return 0 < size <= current_app.config["UPLOAD_MAX_FILE_SIZE"]
    finally:
        stream.seek(position)


@lru_cache(maxsize=8)
def _cached_s3_client(region, endpoint_url):
    return boto3.client(
        "s3",
        region_name=region,
        endpoint_url=endpoint_url,
        config=Config(retries={"total_max_attempts": 3, "mode": "adaptive"}, connect_timeout=5, read_timeout=30),
    )


def _s3_client():
    return _cached_s3_client(current_app.config["S3_REGION"], current_app.config.get("S3_ENDPOINT_URL"))


def _object_key(relative_path):
    relative_path = str(relative_path).replace("\\", "/").lstrip("/")
    prefix = current_app.config.get("S3_PREFIX", "uploads").strip("/")
    return f"{prefix}/{relative_path}" if prefix else relative_path


def save_upload(storage, relative_path, content_type=None):
    """Save a FileStorage object and return its persistent application URL."""
    relative_path = str(relative_path).replace("\\", "/").lstrip("/")
    if current_app.config.get("STORAGE_BACKEND") == "s3":
        storage.stream.seek(0)
        _s3_client().upload_fileobj(
            storage.stream,
            current_app.config["S3_BUCKET"],
            _object_key(relative_path),
            ExtraArgs={
                "ContentType": content_type or storage.mimetype or mimetypes.guess_type(relative_path)[0] or "application/octet-stream",
                "ServerSideEncryption": "AES256",
            },
        )
        return f"/api/uploads/{relative_path}"
    destination = Path(current_app.root_path) / "static" / "uploads" / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    storage.save(destination)
    return f"/static/uploads/{relative_path}"


def save_upload_bytes(content, relative_path, content_type=None):
    class MemoryUpload:
        def __init__(self):
            self.stream = BytesIO(content)
            self.mimetype = content_type

        def save(self, destination):
            Path(destination).write_bytes(content)

    return save_upload(MemoryUpload(), relative_path, content_type)


def delete_upload(url):
    """Delete an upload referenced by either a local or S3 application URL."""
    if not url:
        return
    s3_prefix = "/api/uploads/"
    local_prefix = "/static/uploads/"
    if url.startswith(s3_prefix):
        _s3_client().delete_object(Bucket=current_app.config["S3_BUCKET"], Key=_object_key(url[len(s3_prefix):]))
    elif url.startswith(local_prefix):
        if current_app.config.get("STORAGE_BACKEND") == "s3":
            _s3_client().delete_object(Bucket=current_app.config["S3_BUCKET"], Key=_object_key(url[len(local_prefix):]))
            return
        path = Path(current_app.root_path) / "static" / "uploads" / url[len(local_prefix):]
        path.unlink(missing_ok=True)


def presigned_download_url(relative_path):
    return _s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": current_app.config["S3_BUCKET"], "Key": _object_key(relative_path)},
        ExpiresIn=current_app.config["S3_PRESIGNED_URL_EXPIRES"],
    )


# ---------------------------------------------------------------------------
# Autorização de downloads
# ---------------------------------------------------------------------------
# Apenas mídia publicada no portal pode ser baixada sem autorização. Todo o
# resto (documentos de cidadãos, requerimentos, respostas e alvarás) só é
# entregue com um token assinado e de curta duração, emitido pela API apenas
# para quem já está autorizado a ver o registro que referencia o arquivo.
PUBLIC_UPLOAD_PREFIXES = ("noticias/", "popup/")
UPLOAD_URL_PREFIXES = ("/api/uploads/", "/static/uploads/")
_DOWNLOAD_TOKEN_SALT = "smtt-upload-download-v1"


def normalize_upload_path(relative_path):
    """Normalize a stored relative path, rejecting traversal and empty segments."""
    path = str(relative_path or "").replace("\\", "/").lstrip("/")
    parts = path.split("/")
    if not path or any(part in ("", ".", "..") for part in parts):
        return None
    return path


def is_public_upload(relative_path):
    path = normalize_upload_path(relative_path)
    return bool(path) and path.startswith(PUBLIC_UPLOAD_PREFIXES)


def _download_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=_DOWNLOAD_TOKEN_SALT)


def create_download_token(relative_path):
    return _download_serializer().dumps(normalize_upload_path(relative_path))


def download_token_is_valid(relative_path, token):
    path = normalize_upload_path(relative_path)
    if not path or not token:
        return False
    try:
        signed_path = _download_serializer().loads(
            token, max_age=current_app.config.get("UPLOAD_DOWNLOAD_TOKEN_EXPIRES", 4 * 3600)
        )
    except (BadSignature, SignatureExpired):
        return False
    return signed_path == path


def sign_upload_url(url):
    """Return the URL with a download token when it points to a private upload."""
    if not isinstance(url, str):
        return url
    for prefix in UPLOAD_URL_PREFIXES:
        if url.startswith(prefix):
            relative_path = url[len(prefix):].split("?", 1)[0]
            path = normalize_upload_path(relative_path)
            if not path or is_public_upload(path):
                return url
            return f"{prefix}{path}?token={create_download_token(path)}"
    return url


def sign_upload_urls(value):
    """Recursively sign private upload URLs inside JSON-compatible data.

    Returns ``(new_value, changed)``.
    """
    if isinstance(value, str):
        signed = sign_upload_url(value)
        return signed, signed != value
    if isinstance(value, list):
        changed = False
        result = []
        for item in value:
            new_item, item_changed = sign_upload_urls(item)
            result.append(new_item)
            changed = changed or item_changed
        return result, changed
    if isinstance(value, dict):
        changed = False
        result = {}
        for key, item in value.items():
            new_item, item_changed = sign_upload_urls(item)
            result[key] = new_item
            changed = changed or item_changed
        return result, changed
    return value, False
