
from pydantic import BaseModel, Field, field_validator
from typing import Literal


class RegisterRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 bytes")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TripResponse(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    departure_at: str
    bus_type: str
    fare_inr: int
    seats_left: int


class BookingCreateRequest(BaseModel):
    trip_id: int
    seats: int = Field(ge=1, le=6)


class BookingResponse(BaseModel):
    id: int
    trip_id: int
    passenger_id: int
    seats: int
    amount_inr: int
    status: str
    created_at: str


class BookingPageResponse(BaseModel):
    items: list[BookingResponse]
    total: int
    page: int
    limit: int




class BookingStatusRequest(BaseModel):
    status: Literal["boarded", "completed"]


class TripPageResponse(BaseModel):
    items: list[TripResponse]
    total: int
    page: int
    limit: int


class BookingCancelResponse(BaseModel):
    id: int
    status: str
    refund_inr: int



class TripQuery(BaseModel):
    origin: str | None = None
    destination: str | None = None
    max_fare_inr: int | None = None
    bus_type: str | None = None


class AISearchRequest(BaseModel):
    query: str