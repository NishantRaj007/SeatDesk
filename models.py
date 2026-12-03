
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String
)
from sqlalchemy.orm import mapped_column, relationship

from db import Base


# 1. User table
class User(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('passenger', 'operator', 'conductor')",
            name="check_user_role"
        ),
    )

    id = mapped_column(Integer, primary_key=True)
    email = mapped_column(String(255), unique=True, nullable=False)
    password_hash = mapped_column(String(255), nullable=False)
    full_name = mapped_column(String(100), nullable=False)
    role = mapped_column(String(20), default="passenger", nullable=False)


# 2. Route table
class Route(Base):
    __tablename__ = "routes"

    id = mapped_column(Integer, primary_key=True)
    origin = mapped_column(String(50), nullable=False)
    destination = mapped_column(String(50), nullable=False)
    distance_km = mapped_column(Integer, nullable=False)


# 3. Trip table
class Trip(Base):
    __tablename__ = "trips"

    id = mapped_column(Integer, primary_key=True)
    route_id = mapped_column(Integer, ForeignKey("routes.id"), nullable=False)
    operator = mapped_column(String(50), nullable=False)
    departure_at = mapped_column(String(19), nullable=False)
    bus_type = mapped_column(String(20), nullable=False)
    fare_inr = mapped_column(Integer, nullable=False)
    total_seats = mapped_column(Integer, nullable=False)

    route = relationship("Route", back_populates="trips")


# 4. Booking table
class Booking(Base):
    __tablename__ = "bookings"

    __table_args__ = (
        CheckConstraint(
            "status IN ('held', 'confirmed', 'boarded', 'completed', 'cancelled')",
            name="check_booking_status"
        ),
    )

    id = mapped_column(Integer, primary_key=True)
    trip_id = mapped_column(Integer, ForeignKey("trips.id"), nullable=False)
    passenger_id = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    seats = mapped_column(Integer, nullable=False)
    amount_inr = mapped_column(Integer, nullable=False)
    status = mapped_column(String(20), default="held", nullable=False)
    created_at = mapped_column(String(19), nullable=False)

    trip = relationship("Trip", back_populates="bookings")


# 5. Ledger table
class Ledger(Base):
    __tablename__ = "ledger"

    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('charge', 'refund')",
            name="check_ledger_entry_type"
        ),
    )

    id = mapped_column(Integer, primary_key=True)
    booking_id = mapped_column(Integer, ForeignKey("bookings.id"), nullable=False)
    entry_type = mapped_column(String(10), nullable=False)
    amount_inr = mapped_column(Integer, nullable=False)


# Relationships
Route.trips = relationship("Trip", back_populates="route")
Trip.bookings = relationship("Booking", back_populates="trip")
