import logging
import sqlite3
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

import backend
import db
from ai import AIConfigurationError, AIServiceError


logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    session_key: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("session_key", "message")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class ChatResponse(BaseModel):
    answer: str
    sources: list[str]


class ComplaintRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    category: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=2000)

    @field_validator("category", "description")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class ComplaintResponse(BaseModel):
    success: bool
    complaint_id: int
    message: str


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    db.initialize_database()
    yield


app = FastAPI(
    title="Student Campus Desk API",
    description="REST API for the Student Campus Desk demonstration application.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "application": "Student Campus Desk"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = backend.ask_question(request.session_key, request.message)
    except (AIConfigurationError, AIServiceError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (sqlite3.Error, OSError) as error:
        logger.exception("Database failure while handling chat request.")
        raise HTTPException(
            status_code=500,
            detail="The chat could not be saved. Please try again later.",
        ) from error
    return ChatResponse(
        answer=result.answer,
        sources=result.sources,
    )


@app.post(
    "/complaints",
    response_model=ComplaintResponse,
    status_code=201,
)
def create_complaint(request: ComplaintRequest) -> ComplaintResponse:
    try:
        result = backend.register_complaint(
            request.category,
            request.description,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (sqlite3.Error, OSError) as error:
        logger.exception("Database failure while registering complaint.")
        raise HTTPException(
            status_code=500,
            detail="The complaint could not be saved. Please try again later.",
        ) from error
    return ComplaintResponse(**result)
