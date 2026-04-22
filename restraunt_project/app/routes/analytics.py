from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_roles
from app.models.user import Role
from app.services.analytics_service import AnalyticsService


router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/revenue", dependencies=[Depends(require_roles([Role.admin]))])
def revenue_summary(db: Session = Depends(get_db)) -> dict:
    return AnalyticsService.revenue_summary(db)


@router.get("/sales-by-hour", dependencies=[Depends(require_roles([Role.admin]))])
def sales_by_hour(days: int = Query(default=7, ge=1, le=90), db: Session = Depends(get_db)) -> list[dict]:
    return AnalyticsService.sales_by_hour(db, days=days)


@router.get("/sales-by-weekday", dependencies=[Depends(require_roles([Role.admin]))])
def sales_by_weekday(weeks: int = Query(default=8, ge=1, le=52), db: Session = Depends(get_db)) -> list[dict]:
    return AnalyticsService.sales_by_weekday(db, weeks=weeks)


@router.get("/top-items", dependencies=[Depends(require_roles([Role.admin]))])
def top_items(
    limit: int = Query(default=10, ge=1, le=50),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService.top_items(db, limit=limit, days=days, least=False)


@router.get("/least-items", dependencies=[Depends(require_roles([Role.admin]))])
def least_items(
    limit: int = Query(default=10, ge=1, le=50),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AnalyticsService.top_items(db, limit=limit, days=days, least=True)


@router.get("/orders", dependencies=[Depends(require_roles([Role.admin]))])
def order_intelligence(days: int = Query(default=30, ge=1, le=365), db: Session = Depends(get_db)) -> dict:
    return AnalyticsService.order_intelligence(db, days=days)


@router.get("/payments", dependencies=[Depends(require_roles([Role.admin]))])
def payment_insights(days: int = Query(default=30, ge=1, le=365), db: Session = Depends(get_db)) -> dict:
    return AnalyticsService.payment_insights(db, days=days)


@router.get("/insights", dependencies=[Depends(require_roles([Role.admin]))])
def smart_insights(db: Session = Depends(get_db)) -> list[dict]:
    return AnalyticsService.smart_insights(db)

