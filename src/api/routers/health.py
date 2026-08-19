"""Health API router."""

from fastapi import APIRouter

router = APIRouter(
    prefix="/health",
    tags=["Health"],
)
