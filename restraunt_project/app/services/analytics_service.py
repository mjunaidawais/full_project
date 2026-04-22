from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import case, extract, func
from sqlalchemy.orm import Session

from app.models.menu_item import MenuItem
from app.models.order import Order, OrderItem, OrderStatus, PaymentStatus
from app.models.payment import Payment, PaymentEntryStatus


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _start_of_day(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


@dataclass(frozen=True)
class Period:
    start: datetime
    end: datetime


class AnalyticsService:
    @staticmethod
    def _period_today(now: datetime) -> Period:
        s = _start_of_day(now)
        return Period(start=s, end=s + timedelta(days=1))

    @staticmethod
    def _period_week(now: datetime) -> Period:
        # Monday-start week
        s = _start_of_day(now) - timedelta(days=now.weekday())
        return Period(start=s, end=s + timedelta(days=7))

    @staticmethod
    def _period_month(now: datetime) -> Period:
        s = _start_of_day(now).replace(day=1)
        if s.month == 12:
            end = s.replace(year=s.year + 1, month=1)
        else:
            end = s.replace(month=s.month + 1)
        return Period(start=s, end=end)

    @staticmethod
    def _net_revenue_between(db: Session, *, start: datetime, end: datetime) -> Decimal:
        paid = (
            db.query(func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.status == PaymentEntryStatus.paid, Payment.created_at >= start, Payment.created_at < end)
            .scalar()
        )
        refunded = (
            db.query(func.coalesce(func.sum(Payment.amount), 0))
            .filter(
                Payment.status == PaymentEntryStatus.refunded,
                Payment.created_at >= start,
                Payment.created_at < end,
            )
            .scalar()
        )
        return Decimal(str(paid)) - Decimal(str(refunded))

    @staticmethod
    def revenue_summary(db: Session) -> dict:
        now = _utc_now()
        p_today = AnalyticsService._period_today(now)
        p_week = AnalyticsService._period_week(now)
        p_month = AnalyticsService._period_month(now)

        today_rev = AnalyticsService._net_revenue_between(db, start=p_today.start, end=p_today.end)
        week_rev = AnalyticsService._net_revenue_between(db, start=p_week.start, end=p_week.end)
        month_rev = AnalyticsService._net_revenue_between(db, start=p_month.start, end=p_month.end)

        prev_week = Period(start=p_week.start - timedelta(days=7), end=p_week.start)
        prev_week_rev = AnalyticsService._net_revenue_between(db, start=prev_week.start, end=prev_week.end)
        growth = None
        if prev_week_rev > 0:
            growth = float(((week_rev - prev_week_rev) / prev_week_rev) * Decimal("100"))

        orders_today = (
            db.query(func.count(Order.id))
            .filter(Order.created_at >= p_today.start, Order.created_at < p_today.end)
            .scalar()
        )
        paid_orders_today = (
            db.query(func.count(Order.id))
            .filter(
                Order.payment_status == PaymentStatus.paid,
                Order.created_at >= p_today.start,
                Order.created_at < p_today.end,
            )
            .scalar()
        )
        aov = None
        if paid_orders_today:
            aov = float(today_rev / Decimal(int(paid_orders_today)))

        pending_payments_amount = (
            db.query(func.coalesce(func.sum(Order.total_amount), 0))
            .filter(Order.payment_status == PaymentStatus.unpaid)
            .scalar()
        )

        return {
            "total_revenue": {
                "today": str(today_rev),
                "week": str(week_rev),
                "month": str(month_rev),
            },
            "revenue_growth_week_percent": growth,
            "orders_today": int(orders_today or 0),
            "aov_today": aov,
            "pending_payments_amount": str(Decimal(str(pending_payments_amount))),
            "timestamp": now.isoformat(),
        }

    @staticmethod
    def sales_by_hour(db: Session, *, days: int = 7) -> list[dict]:
        now = _utc_now()
        start = _start_of_day(now) - timedelta(days=days - 1)

        rows = (
            db.query(extract("hour", Payment.created_at).label("h"), func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.status == PaymentEntryStatus.paid, Payment.created_at >= start)
            .group_by("h")
            .order_by("h")
            .all()
        )
        out = [{"hour": int(h), "revenue": str(Decimal(str(v)))} for h, v in rows]
        return out

    @staticmethod
    def sales_by_weekday(db: Session, *, weeks: int = 8) -> list[dict]:
        now = _utc_now()
        start = _start_of_day(now) - timedelta(days=7 * weeks)

        dialect = (db.get_bind().dialect.name if db.get_bind() is not None else "").lower()
        if dialect == "sqlite":
            # 0=Sunday..6=Saturday
            dow_expr = func.strftime("%w", Payment.created_at)  # noqa: F821
        else:
            # Postgres: 0=Sunday..6=Saturday
            dow_expr = extract("dow", Payment.created_at)

        rows = (
            db.query(dow_expr.label("dow"), func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.status == PaymentEntryStatus.paid, Payment.created_at >= start)
            .group_by("dow")
            .order_by("dow")
            .all()
        )
        return [{"weekday": int(d), "revenue": str(Decimal(str(v)))} for d, v in rows]

    @staticmethod
    def top_items(db: Session, *, limit: int = 10, days: int = 30, least: bool = False) -> list[dict]:
        now = _utc_now()
        start = _start_of_day(now) - timedelta(days=days)

        q = (
            db.query(
                MenuItem.id.label("menu_item_id"),
                MenuItem.name.label("name"),
                func.coalesce(func.sum(OrderItem.quantity), 0).label("qty"),
                func.coalesce(func.sum(OrderItem.quantity * OrderItem.price), 0).label("revenue"),
            )
            .join(OrderItem, OrderItem.menu_item_id == MenuItem.id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.payment_status == PaymentStatus.paid, Order.created_at >= start)
            .group_by(MenuItem.id, MenuItem.name)
        )

        if least:
            q = q.order_by(func.sum(OrderItem.quantity).asc())
        else:
            q = q.order_by(func.sum(OrderItem.quantity).desc())

        rows = q.limit(limit).all()

        total_rev = (
            db.query(func.coalesce(func.sum(OrderItem.quantity * OrderItem.price), 0))
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.payment_status == PaymentStatus.paid, Order.created_at >= start)
            .scalar()
        )
        total_rev_d = Decimal(str(total_rev))

        out = []
        for mid, name, qty, revenue in rows:
            rev_d = Decimal(str(revenue))
            contrib = None
            if total_rev_d > 0:
                contrib = float((rev_d / total_rev_d) * Decimal("100"))
            out.append(
                {
                    "menu_item_id": int(mid),
                    "name": name,
                    "quantity": int(qty or 0),
                    "revenue": str(rev_d),
                    "revenue_contribution_percent": contrib,
                }
            )
        return out

    @staticmethod
    def order_intelligence(db: Session, *, days: int = 30) -> dict:
        now = _utc_now()
        start = _start_of_day(now) - timedelta(days=days)

        total_orders = db.query(func.count(Order.id)).filter(Order.created_at >= start).scalar()
        completed = db.query(func.count(Order.id)).filter(Order.created_at >= start, Order.status == OrderStatus.completed).scalar()
        pending = db.query(func.count(Order.id)).filter(Order.created_at >= start, Order.status == OrderStatus.pending).scalar()

        dialect = (db.get_bind().dialect.name if db.get_bind() is not None else "").lower()
        if dialect == "sqlite":
            # Approx prep time: avg(updated_at - created_at) for ready/completed
            avg_seconds = (
                db.query(func.avg(func.strftime("%s", Order.updated_at) - func.strftime("%s", Order.created_at)))  # noqa: F821
                .filter(Order.created_at >= start, Order.status.in_([OrderStatus.ready, OrderStatus.completed]))
                .scalar()
            )
        else:
            avg_seconds = (
                db.query(func.avg(func.extract("epoch", Order.updated_at - Order.created_at)))
                .filter(Order.created_at >= start, Order.status.in_([OrderStatus.ready, OrderStatus.completed]))
                .scalar()
            )
        avg_prep_seconds = float(avg_seconds) if avg_seconds is not None else None

        return {
            "total_orders": int(total_orders or 0),
            "completed_orders": int(completed or 0),
            "pending_orders": int(pending or 0),
            "completed_vs_pending_ratio": (float(completed) / float(pending)) if pending else None,
            "avg_preparation_time_seconds": avg_prep_seconds,
            "timestamp": now.isoformat(),
        }

    @staticmethod
    def payment_insights(db: Session, *, days: int = 30) -> dict:
        now = _utc_now()
        start = _start_of_day(now) - timedelta(days=days)

        methods = (
            db.query(Payment.method, func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.status == PaymentEntryStatus.paid, Payment.created_at >= start)
            .group_by(Payment.method)
            .all()
        )
        by_method = {m: str(Decimal(str(v))) for m, v in methods}

        pending_count = db.query(func.count(Order.id)).filter(Order.payment_status == PaymentStatus.unpaid).scalar()
        paid_count = db.query(func.count(Order.id)).filter(Order.payment_status == PaymentStatus.paid).scalar()
        refunded_count = db.query(func.count(Order.id)).filter(Order.payment_status == PaymentStatus.refunded).scalar()

        return {
            "by_method": by_method,
            "pending_vs_paid": {
                "unpaid": int(pending_count or 0),
                "paid": int(paid_count or 0),
                "refunded": int(refunded_count or 0),
            },
            "timestamp": now.isoformat(),
        }

    @staticmethod
    def smart_insights(db: Session) -> list[dict]:
        # Basic rule-based insights (fast, deterministic)
        insights: list[dict] = []

        by_hour = AnalyticsService.sales_by_hour(db, days=14)
        if by_hour:
            best = max(by_hour, key=lambda r: Decimal(r["revenue"]))
            h = int(best["hour"])
            insights.append(
                {
                    "type": "peak_hour",
                    "title": f"Peak Hour: {h:02d}:00–{(h+1)%24:02d}:00",
                    "detail": f"Highest revenue hour in last 14 days: {best['revenue']}",
                    "severity": "info",
                }
            )

        top = AnalyticsService.top_items(db, limit=1, days=30, least=False)
        if top:
            insights.append(
                {
                    "type": "top_item",
                    "title": f"Top Item: {top[0]['name']}",
                    "detail": f"{top[0]['quantity']} sold in last 30 days",
                    "severity": "success",
                }
            )

        least = AnalyticsService.top_items(db, limit=1, days=30, least=True)
        if least:
            insights.append(
                {
                    "type": "least_item",
                    "title": f"Least Selling: {least[0]['name']}",
                    "detail": f"{least[0]['quantity']} sold in last 30 days",
                    "severity": "warning",
                }
            )

        return insights

