import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_db
from app.config import settings
from app.retention import purge_expired

router = APIRouter(prefix="/cron", tags=["cron"])


def require_cron_secret(authorization: str | None = Header(default=None)) -> None:
    expected = settings.CRON_SECRET
    if not expected:
        raise HTTPException(status_code=503, detail="Cron endpoint is disabled")
    provided = (authorization or "").strip()
    if not secrets.compare_digest(provided, f"Bearer {expected}"):
        raise HTTPException(status_code=401, detail="Unauthorized")


@router.api_route("/retention", methods=["GET", "POST"])
def retention(_: None = Depends(require_cron_secret), db: Session = Depends(get_db)):
    return purge_expired(db)
