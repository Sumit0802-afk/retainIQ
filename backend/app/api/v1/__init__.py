from fastapi import APIRouter

from app.api.v1.routes import analytics, campaigns, customers, health, insights

router = APIRouter(prefix="/api/v1")
for module in (health, customers, analytics, campaigns, insights):
    router.include_router(module.router)
