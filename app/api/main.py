from fastapi import APIRouter
from app.api.routes import task, process

api_router = APIRouter()
api_router.include_router(task.router)
api_router.include_router(process.router)