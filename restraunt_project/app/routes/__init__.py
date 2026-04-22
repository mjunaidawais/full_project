from app.routes.auth import router as auth_router
from app.routes.menu_items import router as menu_items_router
from app.routes.analytics import router as analytics_router
from app.routes.admin_dashboard import router as admin_dashboard_router
from app.routes.orders import router as orders_router
from app.routes.payments import router as payments_router
from app.routes.users import router as users_router
from app.routes.ws_orders import router as ws_orders_router

__all__ = [
    "auth_router",
    "users_router",
    "menu_items_router",
    "analytics_router",
    "admin_dashboard_router",
    "orders_router",
    "payments_router",
    "ws_orders_router",
]

