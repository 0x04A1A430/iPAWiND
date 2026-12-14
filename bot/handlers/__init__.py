from .cert_handlers import router as cert_router
from .check_handlers import router as check_router
from .main_handlers import router as main_router
from .sign_handlers import router as sign_router

routers = [main_router, cert_router, sign_router, check_router]

__all__ = ["routers", "main_router", "cert_router", "sign_router", "check_router"]
