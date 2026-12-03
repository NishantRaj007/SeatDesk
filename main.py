from fastapi import FastAPI, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func

from algo import merge_sorted, cosine_similarity
from mock_llm import mock_embed
from advisories import ADVISORIES

from fastapi.middleware.cors import CORSMiddleware

from llm_client import extract_trip_query
from pydantic import BaseModel, Field

from db import get_db
from models import User, Trip, Route, Booking, Ledger
from schemas import (RegisterRequest, UserResponse, LoginRequest, TokenResponse, TripResponse, BookingCreateRequest, 
BookingResponse, BookingStatusRequest, BookingPageResponse, TripPageResponse, BookingCancelResponse, TripQuery, AISearchRequest)
from security import hash_password, verify_password, create_access_token, decode_access_token

import jwt

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from datetime import datetime, timedelta

import time

DESK_NOW = "2026-12-01 09:00:00"



def calculate_refund_percentage(departure_at: str) -> int:
    desk_time = datetime.strptime(
        DESK_NOW, "%Y-%m-%d %H:%M:%S"
    )

    departure_time = datetime.strptime(
        departure_at, "%Y-%m-%d %H:%M:%S"
    )

    hours_remaining = (
        departure_time - desk_time
    ).total_seconds() / 3600

    if hours_remaining >= 24:
        return 90
    elif hours_remaining >= 12:
        return 50
    else:
        return 0

bearer_scheme = HTTPBearer()

app = FastAPI(
    title="SeatDesk API",
    description="A secured seat-booking API for intercity bus travel",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.middleware("http")
async def add_process_time_header(request, call_next):
    start_time = time.perf_counter()

    response = await call_next(request)

    process_time = time.perf_counter() - start_time
    response.headers["X-Process-Time"] = str(process_time)

    print(
        f"{request.method} {request.url.path} "
        f"completed with status {response.status_code} "
        f"in {process_time:.4f}s"
    )

    return response

def send_booking_notification(booking_id: int, passenger_id: int):
    with open("notifications.log", "a") as file:
        file.write(
            f"booking {booking_id}: created for passenger {passenger_id}\n"
        )

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: RegisterRequest,
    db: Session = Depends(get_db)
):
    # Check whether the email already exists
    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # Hash the password
    hashed_password = hash_password(user_data.password)

    # Create the user
    new_user = User(
        email=user_data.email,
        password_hash=hashed_password,
        full_name=user_data.full_name,
        role="passenger"
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    access_token = create_access_token(
    user_id=new_user.id,
    role=new_user.role
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }



@app.post("/auth/login", response_model=TokenResponse)
def login_user(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    # Find user by email
    user = db.query(User).filter(
        User.email == login_data.email
    ).first()

    # Verify email and password
    if not user or not verify_password(
        login_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Wrong email or password"
        )

    # Generate JWT token
    access_token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    try:
        payload = decode_access_token(token)

        user_id = int(payload.get("sub"))
        token_role = payload.get("role")

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.query(User).filter(User.id == user_id).first()

    if not user or user.role != token_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return user


@app.get("/auth/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user


@app.get("/trips", response_model=TripPageResponse)
def get_trips(
    origin: str | None = None,
    destination: str | None = None,
    bus_type: str | None = None,
    max_fare: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    # Calculate occupied seats for each trip
    occupied_seats = (
        db.query(
            Booking.trip_id.label("trip_id"),
            func.sum(Booking.seats).label("occupied_seats")
        )
        .filter(
            Booking.status.in_([
                "held",
                "confirmed",
                "boarded",
                "completed"
            ])
        )
        .group_by(Booking.trip_id)
        .subquery()
    )

    # Main trip query
    query = (
        db.query(
            Trip,
            Route.origin,
            Route.destination,
            func.coalesce(
                occupied_seats.c.occupied_seats, 0
            ).label("occupied_seats")
        )
        .join(Route, Trip.route_id == Route.id)
        .outerjoin(
            occupied_seats,
            Trip.id == occupied_seats.c.trip_id
        )
        .filter(Trip.departure_at >= DESK_NOW)
    )

    # Apply optional filters
    if origin:
        query = query.filter(
            func.lower(Route.origin) == origin.lower()
        )

    if destination:
        query = query.filter(
            func.lower(Route.destination) == destination.lower()
        )

    if bus_type:
        query = query.filter(
            func.lower(Trip.bus_type) == bus_type.lower()
        )

    if max_fare is not None:
        query = query.filter(Trip.fare_inr <= max_fare)

    # Count matching trips before pagination
    total = query.count()

    # Sort and paginate
    trips = (
        query
        .order_by(Trip.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    # Prepare API response
    results = []

    for trip, trip_origin, trip_destination, occupied in trips:
        results.append({
            "id": trip.id,
            "origin": trip_origin,
            "destination": trip_destination,
            "operator": trip.operator,
            "departure_at": trip.departure_at,
            "bus_type": trip.bus_type,
            "fare_inr": trip.fare_inr,
            "seats_left": trip.total_seats - occupied
        })

    return {
        "items": results,
        "total": total,
        "page": page,
        "limit": limit
    }


@app.get("/trips/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: int,
    db: Session = Depends(get_db)
):
    # Find the trip and its route
    trip_data = (
        db.query(Trip, Route)
        .join(Route, Trip.route_id == Route.id)
        .filter(Trip.id == trip_id)
        .first()
    )

    # Check whether the trip exists
    if not trip_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    trip, route = trip_data

    # Calculate occupied seats
    occupied = (
        db.query(
            func.coalesce(func.sum(Booking.seats), 0)
        )
        .filter(
            Booking.trip_id == trip_id,
            Booking.status.in_([
                "held",
                "confirmed",
                "boarded",
                "completed"
            ])
        )
        .scalar()
    )

    return {
        "id": trip.id,
        "origin": route.origin,
        "destination": route.destination,
        "operator": trip.operator,
        "departure_at": trip.departure_at,
        "bus_type": trip.bus_type,
        "fare_inr": trip.fare_inr,
        "seats_left": trip.total_seats - occupied
    }


@app.post("/ai/search")
def ai_search(
    request: AISearchRequest,
    db: Session = Depends(get_db)
):
    # Convert the user's sentence into validated filters
    try:
        parsed = extract_trip_query(request.query)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to understand or validate the trip query"
        ) from exc

    # Start with trips departing at or after DESK_NOW
    query = (
        db.query(Trip, Route)
        .join(Route, Trip.route_id == Route.id)
        .filter(Trip.departure_at >= DESK_NOW)
    )

    # Apply origin filter
    if parsed.origin is not None:
        query = query.filter(
            func.lower(Route.origin) == parsed.origin.lower()
        )

    # Apply destination filter
    if parsed.destination is not None:
        query = query.filter(
            func.lower(Route.destination) == parsed.destination.lower()
        )

    # Apply maximum fare filter
    if parsed.max_fare_inr is not None:
        query = query.filter(
            Trip.fare_inr <= parsed.max_fare_inr
        )

    # Apply bus type filter
    if parsed.bus_type is not None:
        query = query.filter(
            func.lower(Trip.bus_type) == parsed.bus_type.lower()
        )

    # Count all matching trips before limiting results
    total = query.count()

    # Get the first five matches ordered by trip ID
    matches = query.order_by(Trip.id.asc()).limit(5).all()

    trips = []

    for trip, route in matches:
        occupied_seats = (
            db.query(func.coalesce(func.sum(Booking.seats), 0))
            .filter(
                Booking.trip_id == trip.id,
                Booking.status.in_(
                    ["held", "confirmed", "boarded", "completed"]
                )
            )
            .scalar()
        )

        trips.append({
            "id": trip.id,
            "origin": route.origin,
            "destination": route.destination,
            "operator": trip.operator,
            "departure_at": trip.departure_at,
            "bus_type": trip.bus_type,
            "fare_inr": trip.fare_inr,
            "seats_left": trip.total_seats - occupied_seats
        })

    return {
        "parsed": parsed.model_dump(),
        "total": total,
        "trips": trips
    }



@app.get("/advisories/search")
def search_advisories(
    q: str = Query(..., min_length=3),
    top_k: int = Query(3, ge=1, le=8)
):
    # Convert the user's query into a vector
    query_vector = mock_embed(q)

    results = []

    # Compare the query with every advisory
    for advisory in ADVISORIES:
        advisory_text = advisory["title"] + " " + advisory["text"]

        advisory_vector = mock_embed(advisory_text)

        score = cosine_similarity(query_vector, advisory_vector)

        results.append({
            "id": advisory["id"],
            "title": advisory["title"],
            "score": round(score, 4)
        })

    # Sort by similarity (descending), then ID (ascending)
    results.sort(key=lambda item: (-item["score"], item["id"]))

    # Return only the requested number of results
    return results[:top_k]




@app.post(
    "/bookings",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED
)
def create_booking(
    booking_data: BookingCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Only passengers can create bookings
    if current_user.role != "passenger":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only passengers can create bookings"
        )

    # 2. Check whether the trip exists
    trip = db.query(Trip).filter(
        Trip.id == booking_data.trip_id
    ).first()

    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    # Reject trips that have already departed
    if trip.departure_at < DESK_NOW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book a trip that has already departed"
        )

    # 3. Calculate occupied seats
    occupied_seats = (
        db.query(func.coalesce(func.sum(Booking.seats), 0))
        .filter(
            Booking.trip_id == trip.id,
            Booking.status.in_(
                ["held", "confirmed", "boarded", "completed"]
            )
        )
        .scalar()
    )

    # 4. Calculate available seats
    seats_left = trip.total_seats - occupied_seats

    if booking_data.seats > seats_left:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only {seats_left} seats are available"
    )

    # 5. Calculate amount on the backend
    amount = trip.fare_inr * booking_data.seats

    # 6. Create booking
    new_booking = Booking(
        trip_id=trip.id,
        passenger_id=current_user.id,
        seats=booking_data.seats,
        amount_inr=amount,
        status="held",
        created_at=DESK_NOW
    )

    db.add(new_booking)
    db.commit()
    db.refresh(new_booking)

    # 7. Send notification in the background
    background_tasks.add_task(
        send_booking_notification,
        new_booking.id,
        current_user.id
    )

    return new_booking



@app.get("/bookings", response_model=BookingPageResponse)
def get_my_bookings(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    booking_status: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Check user permissions
    if current_user.role == "conductor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conductors cannot view bookings"
        )

    # 2. Start building the query
    query = db.query(Booking)

    # 3. Passengers can see only their own bookings
    # Operators can see all bookings
    if current_user.role == "passenger":
        query = query.filter(
            Booking.passenger_id == current_user.id
        )

    # 4. Apply optional status filter
    if booking_status:
        query = query.filter(
            Booking.status == booking_status
        )

    # 5. Get total matching bookings before pagination
    total = query.count()

    # 6. Apply pagination and sort by ID ascending
    bookings = (
        query
        .order_by(Booking.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    # 7. Return paginated response
    return {
        "items": bookings,
        "total": total,
        "page": page,
        "limit": limit
    }



@app.post(
    "/bookings/{booking_id}/pay",
    response_model=BookingResponse
)
def pay_for_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Find the booking
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found"
        )

    if current_user.role != "passenger":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only passengers can pay for bookings"
    )

    # 2. Check booking ownership
    if booking.passenger_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot pay for another passenger's booking"
        )

    # 3. Payment is allowed only for held bookings
    if booking.status != "held":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only held bookings can be paid"
        )

    # 4. Confirm the booking
    booking.status = "confirmed"

    # 5. Create a charge entry in the ledger
    ledger_entry = Ledger(
        booking_id=booking.id,
        entry_type="charge",
        amount_inr=booking.amount_inr
    )

    db.add(ledger_entry)
    db.commit()
    db.refresh(booking)

    return booking



@app.patch(
    "/bookings/{booking_id}/status",
    response_model=BookingResponse
)
def update_booking_status(
    booking_id: int,
    status_data: BookingStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Only operators and conductors can update booking status
    if current_user.role not in ["operator", "conductor"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only operators and conductors can update booking status"
        )

    # 2. Find the booking
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found"
        )

    # 3. Check allowed status transitions
    allowed_transitions = {
        "confirmed": "boarded",
        "boarded": "completed"
    }

    next_status = allowed_transitions.get(booking.status)

    if next_status != status_data.status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid booking status transition"
        )

    # 4. Update status
    booking.status = status_data.status

    db.commit()
    db.refresh(booking)

    return booking


@app.post(
    "/bookings/{booking_id}/cancel",
    response_model=BookingCancelResponse
)
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Find booking
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found"
        )

    # 2. Check ownership
    if booking.passenger_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot cancel another passenger's booking"
        )

    # 3. Only held or confirmed bookings can be cancelled
    if booking.status not in ["held", "confirmed"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only held or confirmed bookings can be cancelled"
        )

    refund_amount = 0

    # 4. Calculate refund only for confirmed bookings
    if booking.status == "confirmed":
        trip = db.query(Trip).filter(
            Trip.id == booking.trip_id
        ).first()

        refund_percentage = calculate_refund_percentage(
            trip.departure_at
        )

        refund_amount = (
            booking.amount_inr * refund_percentage
        ) // 100

    # 5. Mark booking as cancelled
    booking.status = "cancelled"

    # 6. Add refund ledger entry only if refund is greater than zero
    if refund_amount > 0:
        refund_entry = Ledger(
            booking_id=booking.id,
            entry_type="refund",
            amount_inr=refund_amount
        )
        db.add(refund_entry)

    db.commit()
    db.refresh(booking)

    return {
        "id": booking.id,
        "status": booking.status,
        "refund_inr": refund_amount
    }



@app.get("/operator/summary")
def get_operator_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Only operators can access this endpoint
    if current_user.role != "operator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only operators can access this summary"
        )

    total_charges = (
        db.query(func.coalesce(func.sum(Ledger.amount_inr), 0))
        .filter(Ledger.entry_type == "charge")
        .scalar()
    )

    total_refunds = (
        db.query(func.coalesce(func.sum(Ledger.amount_inr), 0))
        .filter(Ledger.entry_type == "refund")
        .scalar()
    )

    total_revenue = total_charges - total_refunds

    # Count bookings by status
    booking_counts = {}

    status_counts = (
        db.query(Booking.status, func.count(Booking.id))
        .group_by(Booking.status)
        .all()
    )

    for booking_status, count in status_counts:
        booking_counts[booking_status] = count


    busiest_route = (
        db.query(
            Route.id,
            Route.origin,
            Route.destination,
            func.sum(Booking.seats).label("total_seats_booked")
        )
        .join(Trip, Trip.route_id == Route.id)
        .join(Booking, Booking.trip_id == Trip.id)
        .filter(Booking.status != "cancelled")
        .group_by(Route.id, Route.origin, Route.destination)
        .order_by(
            func.sum(Booking.seats).desc(),
            Route.id.asc()
        )
        .first()
    )

   

    return {
        "revenue_inr": total_revenue,
        "bookings_by_status": booking_counts,
        "busiest_route": (
            f"{busiest_route.origin} to {busiest_route.destination}"
            if busiest_route else None
        ),
        "busiest_route_seats": (
            busiest_route.total_seats_booked
            if busiest_route else 0
        )
    }


@app.post("/operator/release-stale-holds")
def release_stale_holds(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "operator":
        raise HTTPException(
            status_code=403,
            detail="Only operators can release stale holds"
        )

    desk_time = datetime.strptime(DESK_NOW, "%Y-%m-%d %H:%M:%S")
    cutoff_time = desk_time - timedelta(minutes=15)
    cutoff_string = cutoff_time.strftime("%Y-%m-%d %H:%M:%S")

    stale_bookings = (
        db.query(Booking)
        .filter(
            Booking.status == "held",
            Booking.created_at < cutoff_string
        )
        .all()
    )

    released_ids = []

    for booking in stale_bookings:
        booking.status = "cancelled"
        released_ids.append(booking.id)

    db.commit()

    return {
        "released": len(released_ids),
        "booking_ids": released_ids
    }



@app.get("/routes/{route_id}/timetable")
def get_combined_timetable(
    route_id: int,
    operator_a: str = Query(...),
    operator_b: str = Query(...),
    db: Session = Depends(get_db)
):
    # Check whether the requested route exists
    route = db.query(Route).filter(
        Route.id == route_id
    ).first()

    if route is None:
        raise HTTPException(
            status_code=404,
            detail="Route not found"
        )

    # Get future trips for this route
    trips = db.query(Trip).filter(
        Trip.route_id == route_id,
        Trip.departure_at >= DESK_NOW
    ).all()

    # Build a sorted list for each operator
    operator_a_trips = [
        {
            "trip_id": trip.id,
            "operator": trip.operator,
            "departure_at": trip.departure_at
        }
        for trip in trips
        if trip.operator.lower() == operator_a.lower()
    ]

    operator_b_trips = [
        {
            "trip_id": trip.id,
            "operator": trip.operator,
            "departure_at": trip.departure_at
        }
        for trip in trips
        if trip.operator.lower() == operator_b.lower()
    ]

    # Sort each operator's trips by departure time
    operator_a_trips.sort(key=lambda trip: trip["departure_at"])
    operator_b_trips.sort(key=lambda trip: trip["departure_at"])

    # Merge both sorted lists
    combined = merge_sorted(
        operator_a_trips,
        operator_b_trips,
        key=lambda trip: trip["departure_at"]
    )

    return combined
