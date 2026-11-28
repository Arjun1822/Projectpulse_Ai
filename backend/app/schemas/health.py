"""Pydantic response schemas for health and root endpoints."""

from pydantic import BaseModel


class RootResponse(BaseModel):
    service: str
    version: str
    docs: str
    health: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: str


class DatabaseHealthResponse(BaseModel):
    status: str
    timestamp: str
    connected: bool
    dialect: str
    server_version: str | None
    database: str | None
    error: str | None = None


class ErrorResponse(BaseModel):
    detail: str
    request_id: str | None = None
