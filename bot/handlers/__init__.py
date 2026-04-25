from aiogram import Router

from .admin import admin_router
from .customer import customer_router


def build_root_router() -> Router:
    router = Router()
    router.include_router(customer_router)
    router.include_router(admin_router)
    return router
