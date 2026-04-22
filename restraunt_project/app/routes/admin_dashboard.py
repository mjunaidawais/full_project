from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.core.deps import require_roles
from app.models.user import Role


router = APIRouter(tags=["admin"])


@router.get("/admin", include_in_schema=False, dependencies=[Depends(require_roles([Role.admin]))])
def admin_dashboard() -> FileResponse:
    static_dir = Path(__file__).resolve().parents[1] / "static"
    return FileResponse(str(static_dir / "admin" / "index.html"))

