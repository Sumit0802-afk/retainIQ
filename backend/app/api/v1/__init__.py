from fastapi import APIRouter

from app.api.v1.routes import account, analytics, auth, campaigns, customers, health, imports, insights

router = APIRouter(prefix="/api/v1")
for module in (health, auth, account, customers, analytics, campaigns, imports, insights):
    router.include_router(module.router)
