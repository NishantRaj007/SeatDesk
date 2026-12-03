
const API_BASE_URL = "http://127.0.0.1:8000";

// Fetch available trips
function getTrips(queryString = "") {
    return fetch(`${API_BASE_URL}/trips${queryString}`)
        .then(response => response.json());
}

// Login user
function loginUser(email, password) {
    return fetch(`${API_BASE_URL}/auth/login`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            email: email,
            password: password
        })
    }).then(response =>
        response.json().then(data => ({
            status: response.status,
            data: data
        }))
    );
}

// Create a booking
function createBooking(tripId, token) {
    return fetch(`${API_BASE_URL}/bookings`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({
            trip_id: Number(tripId),
            seats: 1
        })
    }).then(response =>
        response.json().then(data => ({
            status: response.status,
            data: data
        }))
    );
}
