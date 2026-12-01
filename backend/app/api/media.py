import os
import io
import warnings
import logging
import urllib.error
import urllib.request
from PIL import Image, UnidentifiedImageError
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from sqlalchemy.orm import Session

try:
    from backend.app.core.database import get_db
    from backend.app.core.config import settings
    from backend.app.core.deps import require_content_manager, get_current_user
    from backend.app.models.models import Media, ActivityLog, User
    from backend.app.schemas.schemas import MediaResponse
except ImportError:
    from app.core.database import get_db
    from app.core.config import settings
    from app.core.deps import require_content_manager, get_current_user
    from app.models.models import Media, ActivityLog, User
    from app.schemas.schemas import MediaResponse

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}

router = APIRouter(prefix="/media", tags=["Media"])
logger = logging.getLogger(__name__)


def storage_headers(mime: Optional[str] = None) -> dict[str, str]:
    """New Supabase secret keys go only in apikey; legacy JWT keys also need bearer auth."""
    key = settings.SUPABASE_KEY
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if mime:
        headers["Content-Type"] = mime
    return headers

@router.get("", response_model=List[MediaResponse])
def get_media_items(
    search: Optional[str] = None,
    category: Optional[str] = None,
    current_admin: User = Depends(require_content_manager),
    db: Session = Depends(get_db)
):
    """Retrieve media gallery assets with optional category filtering and search."""
    query = db.query(Media)
    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            (Media.original_name.ilike(search_filter)) |
            (Media.filename.ilike(search_filter))
        )
    if category and category != "all":
        query = query.filter(Media.category == category)

    return query.order_by(Media.created_at.desc()).all()

@router.post("/upload", response_model=MediaResponse, status_code=status.HTTP_201_CREATED)
async def upload_media(
    file: UploadFile = File(...),
    category: str = Form("general"),
    current_admin: User = Depends(require_content_manager),
    db: Session = Depends(get_db)
):
    """Upload media asset to Supabase cloud storage or local disk (Content Manager / Super Admin only)."""
    # Validate extension and mime type
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS or not (file.content_type and file.content_type.startswith("image/")):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format '{ext}'. Only images ({', '.join(sorted(ALLOWED_EXTENSIONS))}) are accepted."
        )

    # Validate file size
    file_bytes = await file.read(MAX_FILE_SIZE + 1)
    file_size = len(file_bytes)
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed upload size of 10MB ({file_size / (1024 * 1024):.1f}MB uploaded)."
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(file_bytes)) as image:
                if image.format != Image.registered_extensions().get(ext):
                    raise ValueError("Format mismatch")
                mime = Image.MIME[image.format]
                image.verify()
            with Image.open(io.BytesIO(file_bytes)) as image:
                image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(400, "Invalid or unsupported image.")
    unique_filename = uuid.uuid4().hex + ext
    file_url = None

    # Option A: Cloud persistent upload to Supabase Storage
    if not settings.LOCAL_STORAGE and (not settings.SUPABASE_URL or not settings.SUPABASE_KEY):
        raise HTTPException(503, "Media storage is not configured. Set SUPABASE_URL and SUPABASE_SECRET_KEY in Vercel Production, then redeploy.")
    if settings.SUPABASE_KEY.startswith("sb_publishable_"):
        raise HTTPException(503, "Media upload needs a server-side Supabase secret key, not a publishable key.")

    if settings.SUPABASE_URL and settings.SUPABASE_KEY:
        try:
            bucket = settings.SUPABASE_STORAGE_BUCKET or "media"
            upload_endpoint = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{bucket}/{unique_filename}"
            req = urllib.request.Request(
                upload_endpoint,
                data=file_bytes,
                headers=storage_headers(mime),
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status in (200, 201):
                    file_url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/public/{bucket}/{unique_filename}"
                else:
                    raise HTTPException(503, f"Supabase Storage returned unexpected status {resp.status}.")
        except urllib.error.HTTPError as exc:
            logger.warning("Supabase Storage upload rejected with HTTP %s", exc.code)
            if exc.code in (401, 403):
                raise HTTPException(503, "Supabase rejected the storage key. Check the Production secret key and redeploy.") from exc
            if exc.code == 404:
                raise HTTPException(503, f"Supabase Storage bucket '{bucket}' was not found. Create the public bucket or correct SUPABASE_STORAGE_BUCKET.") from exc
            if exc.code == 413:
                raise HTTPException(413, "Image exceeds the Supabase Storage bucket size limit.") from exc
            raise HTTPException(503, f"Supabase Storage rejected upload (HTTP {exc.code}). Check the bucket settings and function logs.") from exc
        except (OSError, ValueError) as exc:
            logger.warning("Supabase Storage upload could not connect: %s", type(exc).__name__)
            raise HTTPException(503, "Could not reach Supabase Storage. Check SUPABASE_URL and Vercel function logs.") from exc

    # Option B: Fallback to local /tmp or uploads directory
    if not file_url:
        if not settings.LOCAL_STORAGE or settings.SUPABASE_URL:
            raise HTTPException(503, "Media storage is not configured. Set SUPABASE_URL and SUPABASE_SECRET_KEY in Vercel Production, then redeploy.")
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        file_path = os.path.join(settings.UPLOAD_DIR, unique_filename)
        with open(file_path, "wb") as buffer:
            buffer.write(file_bytes)
        file_url = f"/uploads/{unique_filename}"

    media = Media(
        filename=unique_filename,
        original_name=file.filename,
        url=file_url,
        file_size=file_size,
        mime_type=mime,
        category=category
    )
    db.add(media)
    db.commit()
    db.refresh(media)

    log = ActivityLog(
        user_id=current_admin.id,
        user_name=current_admin.username,
        action_type="create",
        entity_type="media",
        entity_id=media.id,
        entity_name=media.original_name,
        description=f"Administrator '{current_admin.username}' uploaded asset '{media.original_name}' ({category})"
    )
    db.add(log)
    db.commit()

    return media

@router.delete("/{media_id}")
def delete_media(
    media_id: int,
    current_admin: User = Depends(require_content_manager),
    db: Session = Depends(get_db)
):
    """Delete media asset and purge from cloud Supabase Storage (Content Manager / Super Admin only)."""
    media = db.query(Media).filter(Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Media item not found")

    # 1. If stored locally, delete disk file
    if media.url.startswith("/uploads/"):
        local_path = os.path.join(settings.UPLOAD_DIR, media.filename)
        if os.path.exists(local_path):
            try:
                os.remove(local_path)
            except Exception:
                pass

    # 2. If stored in Supabase Storage, purge cloud object
    if settings.SUPABASE_URL and settings.SUPABASE_KEY and (settings.SUPABASE_URL in media.url):
        try:
            bucket = settings.SUPABASE_STORAGE_BUCKET or "media"
            delete_endpoint = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{bucket}/{media.filename}"
            req = urllib.request.Request(
                delete_endpoint,
                headers=storage_headers(),
                method="DELETE"
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                pass
        except Exception as e:
            print(f"Supabase storage cloud delete note: {e}")

    name = media.original_name
    db.delete(media)

    log = ActivityLog(
        user_id=current_admin.id,
        user_name=current_admin.username,
        action_type="delete",
        entity_type="media",
        entity_id=media_id,
        entity_name=name,
        description=f"Administrator '{current_admin.username}' deleted media asset '{name}'"
    )
    db.add(log)
    db.commit()

    return {"message": f"Asset '{name}' deleted successfully", "id": media_id}
