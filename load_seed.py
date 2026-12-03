
import bcrypt

import seed_data
from db import Base, engine, SessionLocal
from models import User, Route, Trip, Booking, Ledger


def load():
    # 1. Remove existing tables and recreate them
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    # 2. Generate the supplied deterministic seed data
    data = seed_data.build()

    # 3. Create a database session
    db = SessionLocal()

    try:
        # 4. Insert users with hashed passwords
        password_hash = bcrypt.hashpw(
            seed_data.DEMO_PASSWORD.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        users = [
            User(
                id=user["id"],
                email=user["email"],
                password_hash=password_hash,
                full_name=user["full_name"],
                role=user["role"]
            )
            for user in data["users"]
        ]

        db.add_all(users)
        db.flush()

        # 5. Insert routes
        routes = [
            Route(**route)
            for route in data["routes"]
        ]

        db.add_all(routes)
        db.flush()

        # 6. Insert trips
        trips = [
            Trip(**trip)
            for trip in data["trips"]
        ]

        db.add_all(trips)
        db.flush()

        # 7. Insert bookings
        bookings = [
            Booking(**booking)
            for booking in data["bookings"]
        ]

        db.add_all(bookings)
        db.flush()

        # 8. Insert ledger entries
        ledger_entries = [
            Ledger(**entry)
            for entry in data["ledger"]
        ]

        db.add_all(ledger_entries)

        # 9. Save all changes
        db.commit()

        # 10. Print the required output
        print(
            f"loaded: users={len(users)} "
            f"routes={len(routes)} "
            f"trips={len(trips)} "
            f"bookings={len(bookings)} "
            f"ledger={len(ledger_entries)}"
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    load()
