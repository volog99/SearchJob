from fastapi import APIRouter

from searchjob.api.routes import (
    ai_settings,
    login,
    private,
    profiles,
    tasks,
    users,
    utils,
    vault,
)
from searchjob.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(vault.router)
api_router.include_router(tasks.router)
api_router.include_router(profiles.router)
api_router.include_router(ai_settings.router)


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
