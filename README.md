# SeatDesk — Secured Seat-Booking Desk

## Project Overview

SeatDesk is a secured seat-booking system for intercity bus travel. It provides seat availability, booking management, payment, cancellation, refund handling, role-based access, and trip search.

## Run

### Prerequisites

- Python 3.11 or later
- Git
- A modern web browser

### 1. Clone the repository

```powershell
git clone <your-github-repository-url>
cd SeatDesk
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

```powershell
Copy-Item .env.example .env
```

### 5. Initialize the database

```powershell
python load_seed.py
```

The seed loader creates the database tables and inserts the deterministic dataset.

Expected output:

```text
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

### 6. Start the backend

```powershell
uvicorn main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### 7. Start the frontend

Open a second terminal from the project root:

```powershell
cd web
python -m http.server 5500
```

Open the browser at:

```text
http://localhost:5500
```

Keep both the backend and frontend servers running while using SeatDesk.

## Configuration

SeatDesk reads configuration from the `.env` file.

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Database connection URL | `sqlite:///./seatdesk.db` |
| `JWT_SECRET` | Secret used to sign JWT tokens | Development placeholder |
| `JWT_EXPIRE_MINUTES` | JWT token expiration time | `60` |
| `LLM_MODE` | AI query parsing mode | `mock` |
| `GEMINI_API_KEY` | API key placeholder for future hosted-model integration | Empty |

### Configuration notes

- SQLite is the default database and requires no separate database server.
- Replace the development JWT secret with a strong secret before deploying.
- Keep `.env` private. It must never be committed to Git.
- The current AI search implementation uses mock mode. Keep `LLM_MODE=mock` for the working application.
- `.env.example` contains the configuration keys and safe development defaults.
- For a hosted database, configure `DATABASE_URL` with the appropriate SQLAlchemy connection URL and install the required database driver. Hosted database deployment has not been verified as part of this project.


## Endpoint Table

The following table describes the REST API endpoints provided by SeatDesk.

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/health` | Public | Check API health |
| POST | `/auth/register` | Public | Register a new passenger |
| POST | `/auth/login` | Public | Authenticate a user and generate JWT |
| GET | `/auth/me` | Authenticated | Get the currently logged-in user's details |
| GET | `/trips` | Public | List available trips with filters and pagination |
| GET | `/trips/{trip_id}` | Public | Get details of a specific trip |
| POST | `/bookings` | Passenger | Create a seat booking and hold seats |
| GET | `/bookings` | Passenger / Operator | List bookings with pagination and status filters |
| POST | `/bookings/{booking_id}/pay` | Booking owner | Pay for a held booking and confirm it |
| PATCH | `/bookings/{booking_id}/status` | Operator / Conductor | Update booking status |
| POST | `/bookings/{booking_id}/cancel` | Booking owner | Cancel a booking and process an eligible refund |
| GET | `/operator/summary` | Operator | View revenue, booking statistics and busiest route |
| POST | `/operator/release-stale-holds` | Operator | Release expired seat holds |
| GET | `/routes/{route_id}/timetable` | Public | View merged timetable for two bus operators |
| POST | `/ai/search` | Public | Search trips using natural-language queries |
| GET | `/advisories/search` | Public | Search travel advisories using similarity matching |

### Authentication and Authorization

- JWT bearer tokens are used to authenticate protected endpoints.
- Passwords are securely hashed using bcrypt.
- Passenger users can access their own bookings.
- Operators can access booking summaries and manage stale holds.
- Conductors can update permitted booking statuses.
- Unauthorized requests return `401 Unauthorized`.
- Authenticated users without the required role or ownership return `403 Forbidden`.

### Common Response Codes

| Status Code | Meaning |
|---|---|
| 200 | Request successful |
| 201 | Resource created successfully |
| 400 | Invalid operation or business rule violation |
| 401 | Authentication required or invalid credentials |
| 403 | Insufficient permissions |
| 404 | Requested resource not found |
| 422 | Request validation failed |
| 502 | AI query parsing failed or unsupported query |


## Algorithms

SeatDesk includes an algorithms toolkit and assistant layer to support efficient trip processing, timetable generation, natural-language search and travel advisory retrieval.

### C1. Algorithms Toolkit (`algo.py`)

| Function | Purpose | Time Complexity |
|---|---|---|
| `merge_sorted(a, b)` | Merges two sorted collections using a two-pointer approach | O(n + m) |
| `second_highest_fare(fares)` | Finds the second-highest distinct fare | O(n) |
| `duplicate_bookings(bookings)` | Finds duplicate passenger and trip combinations | O(n) |
| `pairs_for_budget_nested(fares, budget)` | Finds fare pairs within a budget using nested loops | O(n²) |
| `pairs_for_budget_hashed(fares, budget)` | Finds fare pairs using a hash-based lookup | O(n + k log k), including result sorting |

The nested-loop and hash-based budget-pair implementations produce the same matching pairs while demonstrating the difference between quadratic and hash-based approaches.

**Budget pair test results:**

| Budget | Matching Pairs (Indices) | Nested Comparisons | Hash Lookups |
|---|---|---:|---:|
| 1000 | (0,25), (2,24), (23,42), (27,42) | 1225 | 50 |
| 1500 | (0,34), (2,33), (17,29), (20,30), (20,43), (25,40), (35,45), (35,47), (42,44), (45,46), (46,47) | 1225 | 50 |

Additional test results:

- Second-highest distinct fare: `1500`
- Duplicate passenger-trip pairs: `(6,15)`, `(15,48)`, `(18,47)`, `(20,43)`

### C2. Operator Timetable (`GET /routes/{route_id}/timetable`)

- Retrieves future trips for a specified route.
- Separates trips by two bus operators.
- Sorts each operator's trips chronologically.
- Uses the `merge_sorted()` algorithm to combine both lists.
- Returns `404` when the requested route does not exist.

**Test results:**

| Test | Result |
|---|---|
| Route 1: Coastline Express + Highway Kings | Trip IDs: 2, 3, 4, 5 |
| Swapped operator order | Same chronological result |
| Highway Kings + Nobody | Trip IDs: 2, 4 |
| Unknown route 999 | 404 Not Found |

### C3. Natural-Language AI Trip Search (`POST /ai/search`)

The AI search layer converts supported natural-language requests into structured trip filters using the mock language-model implementation.

Supported filters include:

- Origin
- Destination
- Maximum fare
- Bus type

The API searches future trips, calculates available seats, sorts results and returns a maximum of five trips.

**Test results:**

| Query | Result |
|---|---|
| Pune to Goa under 800 | 2 matches: trip IDs 42, 43 |
| Mumbai to Goa, AC Sleeper under 1200 | 0 matches |
| Hyderabad to Pune, Non-AC Seater | 2 matches: trip IDs 47, 48 |
| Anything leaving Chennai | 4 matches: trip IDs 7–10 |
| Cheap bus to Bengaluru within 600 | 3 matches: trip IDs 8–10 |
| Hello there | 502 Bad Gateway |
| Delhi to Jaipur under 500 | 502 Bad Gateway |

### C4. Travel Advisory Search (`GET /advisories/search`)

The advisory search uses mock embeddings and cosine similarity to retrieve relevant travel advisories.

- Converts the search query into an embedding.
- Calculates cosine similarity against advisory embeddings.
- Sorts results by similarity score in descending order.
- Uses advisory ID as a tie-breaker.
- Returns the requested top results.

**Test results:**

| Search Query | Top Advisory IDs and Similarity Scores |
|---|---|
| Refund cancelling ticket | 1: 0.4042, 3: 0.3397, 8: 0.2981 |
| Luggage kg allowance | 2: 0.6236, 6: 0.2722, 3: 0.2265 |
| Pay seat hold within minutes | 5: 0.6025, 7: 0.2683, 3: 0.2631 |
| Child ticket | 7: 0.4243, 3: 0.2774, 8: 0.1826 |

The `cosine_similarity()` helper returns `0` when either vector has zero magnitude.

## Verification Log

This section records the database, API, algorithm and frontend testing performed during SeatDesk development.

### Part A — Database and SQL Verification

**Seed data verification**

Command:

```powershell
python load_seed.py
```

Result:

```text
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

The database contains five tables:

- users
- routes
- trips
- bookings
- ledger

**SQL Report Results**

**R1 — Booking summary by route**

| Route | Bookings | Seats | Revenue (INR) |
|---|---:|---:|---:|
| Bengaluru → Chennai | 6 | 24 | 16,440 |
| Bengaluru → Hyderabad | 11 | 27 | 33,070 |
| Chennai → Bengaluru | 9 | 21 | 12,230 |
| Goa → Mumbai | 16 | 38 | 37,440 |
| Hyderabad → Bengaluru | 7 | 21 | 27,900 |
| Hyderabad → Pune | 10 | 18 | 14,220 |
| Mumbai → Goa | 7 | 17 | 15,450 |
| Mumbai → Pune | 10 | 29 | 9,730 |
| Pune → Goa | 8 | 24 | 22,100 |
| Pune → Mumbai | 8 | 21 | 6,620 |

**R2 — Revenue by bus type**

| Bus Type | Revenue (INR) |
|---|---:|
| AC Seater | 67,750 |
| AC Sleeper | 70,000 |

**R3 — Trips without bookings**

Trip IDs: `13, 17, 20, 50`

A LEFT JOIN preserves trips even when they have no matching bookings. `COUNT(b.id)` returns zero for these trips, whereas `COUNT(*)` counts the joined row.

**R4 — Stale held bookings**

Held booking IDs older than the 08:45 cutoff:

`8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107`

**R5 — Ledger summary**

| Transaction Type | Entries | Amount (INR) |
|---|---:|---:|
| Charges | 90 | 195,670 |
| Refunds | 12 | 12,965 |
| Net Revenue | — | 182,705 |



### Part B — Secured API Verification

The following checkpoints were completed while testing the SeatDesk REST API.

| Test ID | Request | Expected Status | Key Result |
|---|---|---:|---|
| W01 | `GET /health` | 200 | `{"status":"ok"}` |
| W02 | `POST /auth/login` with incorrect password | 401 | `Wrong email or password` |
| W03 | `GET /auth/me` with Aarav's token | 200 | User ID 5, `aarav@mail.test`, role `passenger`; password hash not exposed |
| W04 | `GET /auth/me` without token | 401 | Authentication required |
| W05 | `POST /auth/register` with valid details | 201 | User registered and JWT returned |
| W06 | Register the same email again | 400 | Duplicate email rejected |
| W07 | Register with a short password | 422 | Request validation failed |
| W08 | `GET /trips` | 200 | 40 trips total; first page contains 10 trips; process-time header present |
| W09 | `GET /trips?origin=Pune&destination=Goa` | 200 | 4 matching trips: IDs 42–45 |
| W10 | `GET /trips?max_fare=600` | 200 | 12 matching trips; first page contains 10 items |

**W08 — First trip details**

- Trip ID: 2
- Route: Bengaluru → Chennai
- Operator: Highway Kings
- Departure: `2026-12-01 18:00:00`
- Bus type: AC Sleeper
- Fare: INR 920
- Available seats: 26

**W03 — Security verification**

The authenticated user response contains user details but does not expose the `password_hash` field.

#### API Verification — W11 to W20

| Test ID | Request | Expected Status | Key Result |
|---|---|---:|---|
| W11 | `GET /trips?origin=pune&destination=goa&max_fare=800` | 200 | 2 matching trips: IDs 42, 43 |
| W12 | `GET /trips?page=2&limit=15` | 200 | 40 total trips; page 2 contains 15 items |
| W13 | `GET /trips?max_fare=0` and `GET /trips?limit=51` | 422 | Invalid query parameters rejected |
| W14 | `GET /trips/22` | 200 | Trip 22 returned; unknown trip 999 returned 404 |
| W15 | `GET /operator/summary` as passenger Aarav | 403 | Passenger cannot access operator summary |
| W16 | `GET /operator/summary` as operator | 200 | Revenue INR 182,705; busiest route Goa → Mumbai |
| W17 | `POST /operator/release-stale-holds` | 200 | 12 stale holds released; repeated request released 0 |
| W18 | `GET /operator/summary` after stale-hold release | 200 | 12 bookings moved from held to cancelled |
| W19 | `POST /bookings` with trip 22 and 3 seats | 201 | Booking #111 created; amount INR 840; status held |
| W20 | Invalid booking requests | 422 / 404 / 400 / 403 / 401 | Invalid seats, unknown trip, departed trip, wrong role and missing token rejected |

**W14 — Trip 22 details**

- Route: Pune → Mumbai
- Departure: `2026-12-01 18:00:00`
- Bus type: AC Seater
- Fare: INR 280
- Available seats before new booking: 35

**W17 — Stale hold release**

Released booking IDs:

`8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107`

A second release request returned zero released bookings, confirming idempotent behavior.

**W19 — Booking creation**

- Booking ID: 111
- Passenger ID: 5
- Trip ID: 22
- Seats: 3
- Amount: INR 840
- Status: `held`
- Notification entry generated in `notifications.log`

After booking creation, available seats on trip 22 decreased from 35 to 32.

#### API Verification — W21 to W28

| Test ID | Request | Expected Status | Key Result |
|---|---|---:|---|
| W21 | Create four bookings for trip 15, each with 6 seats | 201 | Bookings #112–#115 created; trip 15 became fully booked |
| W22 | Pay for booking #111 as another passenger, then as its owner | 403 / 200 / 400 | Wrong owner rejected; valid payment confirmed; repeat payment rejected |
| W23 | `GET /operator/summary` after payment | 200 | Revenue INR 183,545; confirmed bookings increased |
| W24 | Update booking #111 status through conductor/operator | 403 / 400 / 422 / 200 | Role checks and valid status transitions enforced |
| W25 | Cancel confirmed and held bookings | 200 / 400 / 403 | Refund rules applied; repeated cancellation and wrong-owner cancellation rejected |
| W26 | `GET /bookings?status=held` as operator | 200 | 5 held bookings returned |
| W27 | `GET /bookings` with passenger, conductor and operator roles | 200 / 403 | Passengers see their own bookings; conductor access denied; operator sees all bookings |
| W28 | Final `GET /operator/summary` | 200 | Revenue INR 180,771; confirmed 59, cancelled 34, completed 17, held 5 |

**W21 — Seat inventory verification**

Four bookings were created for trip 15:

- Booking IDs: 112, 113, 114 and 115
- Seats per booking: 6
- Amount per booking: INR 8,940
- Available seats after booking: 0

A further booking attempt was rejected because no seats remained.

**W22 — Payment verification**

Booking #111 was paid by its owner, changing its status from `held` to `confirmed`. A second payment attempt was rejected.

**W24 — Booking status transitions**

The following checks were performed:

- Passenger attempting to mark a booking as boarded: 403 Forbidden.
- Conductor attempting an invalid transition from confirmed to completed: 400 Bad Request.
- Invalid status value `held`: 422 Unprocessable Entity.
- Conductor successfully changed confirmed → boarded → completed.
- Repeating an already completed transition was rejected.
- Cancelling the completed booking was rejected.

**W25 — Cancellation and refund verification**

| Booking ID | Initial Status | Refund (INR) | Result |
|---|---|---:|---|
| 3 | Confirmed | 740 | 50% refund |
| 18 | Confirmed | 2,034 | 90% refund |
| 1 | Confirmed | 0 | No refund |
| 6 | Held | 0 | Cancelled without a refund ledger entry |

Repeated cancellation and cancellation by a non-owner were rejected.

**W27 — Booking access verification**

- Passenger Aarav received only their own bookings.
- Conductor access to the booking list was rejected with 403.
- Operator access returned all bookings.

**W28 — Final operator summary**

| Metric | Final Value |
|---|---:|
| Revenue | INR 180,771 |
| Confirmed bookings | 59 |
| Cancelled bookings | 34 |
| Completed bookings | 17 |
| Held bookings | 5 |
| Busiest route | Bengaluru → Hyderabad |
| Seats booked on busiest route | 45 |

After W28, the ledger contained 105 entries, including 14 refunds.


### Additional Security Verification

**CORS verification**

The backend was tested using preflight OPTIONS requests.

| Test | Origin | Result |
|---|---|---|
| Allowed origin | `http://localhost:5500` | `Access-Control-Allow-Origin` header returned |
| Disallowed origin | `http://evil.test` | No `Access-Control-Allow-Origin` header returned |

Only the configured frontend origin is allowed to access the API through browser CORS.

**JWT verification**

- Valid JWT token successfully accessed protected endpoints.
- Requests without a token returned `401 Unauthorized`.
- Altered JWT tokens were rejected with `401 Unauthorized`.
- Role-based authorization prevented passengers from accessing operator-only endpoints.


### Part D — Browser Client Verification

The SeatDesk frontend was tested using a local browser server at `http://localhost:5500` and the FastAPI backend at `http://127.0.0.1:8000`.

| Test ID | Test Scenario | Result |
|---|---|---|
| F1 | Open frontend and load available trips | Passed — 40 trips found; 10 cards displayed |
| F2 | Search Pune to Goa | Passed — 4 matching trips displayed |
| F3 | Enter invalid maximum fare values (`abc` and `0`) | Passed — validation message displayed |
| F4 | Search trips with maximum fare of INR 600 | Passed — 12 matching trips found |
| F5 | Search for an unavailable route from Delhi | Passed — 0 trips found and empty state displayed |
| F6 | Attempt booking without logging in | Passed — login required message displayed |
| F7 | Login using an incorrect password | Passed — `Wrong email or password` displayed |
| F8 | Login using valid passenger credentials | Passed — JWT stored in browser local storage |
| F9 | Book a seat on a Pune–Goa trip | Passed — booking #111 created for INR 620 |
| F10 | Verify updated trip availability and booking confirmation | Passed — remaining seat count updated and confirmation displayed |

**Frontend implementation checks**

- Used plain HTML, CSS and JavaScript without a frontend framework.
- Used Fetch API for backend communication.
- Used DOM creation methods and `textContent` to render trip cards.
- Used event delegation for booking buttons.
- Stored the JWT token in browser local storage after successful login.
- Prevented booking requests when the user was not logged in.
- Displayed validation messages, API errors and empty search results.