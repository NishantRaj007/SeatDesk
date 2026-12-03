
// Get HTML elements
const loginForm = document.getElementById("login-form");
const searchForm = document.getElementById("search-form");
const tripList = document.getElementById("trip-list");
const message = document.getElementById("message");

// Load trips from the backend
function loadTrips(updateMessage = true) {
    const origin = document.getElementById("origin").value.trim();
    const destination = document.getElementById("destination").value.trim();
    const maxFare = document.getElementById("max-fare").value.trim();

    // Validate maximum fare before sending a request
    if (maxFare !== "" &&
        (!Number.isInteger(Number(maxFare)) || Number(maxFare) <= 0)) {
        message.textContent = "Max fare must be a positive whole number";
        return Promise.resolve();
    }

    // Build query parameters in the required order
    const params = [];

    if (origin !== "") {
        params.push(`origin=${encodeURIComponent(origin)}`);
    }

    if (destination !== "") {
        params.push(`destination=${encodeURIComponent(destination)}`);
    }

    if (maxFare !== "") {
        params.push(`max_fare=${encodeURIComponent(maxFare)}`);
    }

    const queryString = params.length > 0
        ? `?${params.join("&")}`
        : "";

    return getTrips(queryString)
        .then(data => {
            // Clear old trip cards
            tripList.replaceChildren();

            // Render each trip
            data.items.forEach(trip => {
                const card = document.createElement("article");
                card.className = "trip-card";

                const title = document.createElement("h3");
                title.textContent = `${trip.origin} to ${trip.destination}`;

                const operator = document.createElement("p");
                operator.textContent = `${trip.operator} - ${trip.bus_type}`;

                const departure = document.createElement("p");
                departure.textContent = `Departure: ${trip.departure_at}`;

                const fare = document.createElement("p");
                fare.textContent = `INR ${trip.fare_inr}`;

                const seats = document.createElement("p");
                seats.textContent = `${trip.seats_left} seats left`;

                const bookButton = document.createElement("button");
                bookButton.className = "book-btn";
                bookButton.textContent = "Book Seat";
                bookButton.setAttribute("data-trip-id", trip.id);

                card.appendChild(title);
                card.appendChild(operator);
                card.appendChild(departure);
                card.appendChild(fare);
                card.appendChild(seats);
                card.appendChild(bookButton);

                tripList.appendChild(card);
            });

            // Show empty state when no trips are found
            if (data.items.length === 0) {
                const emptyMessage = document.createElement("p");
                emptyMessage.className = "empty";
                emptyMessage.textContent = "No trips found";
                tripList.appendChild(emptyMessage);
            }

            if (updateMessage) {
                message.textContent = `${data.total} trips found`;
            }
        })
        .catch(error => {
            console.error("Trip search failed:", error);
            message.textContent = "Could not reach SeatDesk";
        });
}

// Search trips when the page loads
document.addEventListener("DOMContentLoaded", () => {
    loadTrips();
});

// Search form submission
searchForm.addEventListener("submit", event => {
    event.preventDefault();
    loadTrips();
});

// Login form submission
loginForm.addEventListener("submit", event => {
    event.preventDefault();

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    loginUser(email, password)
        .then(result => {
            if (result.status === 200) {
                localStorage.setItem(
                    "seatdesk_token",
                    result.data.access_token
                );

                message.textContent = `Logged in as ${email}`;
            } else {
                message.textContent = result.data.detail;
            }
        })
        .catch(error => {
            console.error("Login failed:", error);
            message.textContent = "Could not reach SeatDesk";
        });
});

// One delegated click listener for all booking buttons
tripList.addEventListener("click", event => {
    if (!event.target.classList.contains("book-btn")) {
        return;
    }

    const tripId = event.target.getAttribute("data-trip-id");
    const token = localStorage.getItem("seatdesk_token");

    if (!token) {
        message.textContent = "Please log in first";
        return;
    }

    createBooking(tripId, token)
        .then(result => {
            if (result.status === 201) {
                const bookingMessage =
                    `Seat held: booking #${result.data.id}, INR ${result.data.amount_inr}`;

                // Reload cards without replacing the booking message
                loadTrips(false).then(() => {
                    message.textContent = bookingMessage;
                });
            } else {
                message.textContent =
                    typeof result.data.detail === "string"
                        ? result.data.detail
                        : "Booking failed";
            }
        })
        .catch(error => {
            console.error("Booking failed:", error);
            message.textContent = "Could not reach SeatDesk";
        });
});
