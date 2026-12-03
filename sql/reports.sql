-- R1: Route-wise booking report

SELECT
    r.origin,
    r.destination,
    COUNT(b.id) AS bookings,
    SUM(b.seats) AS seats,
    SUM(b.amount_inr) AS amount_inr

FROM routes r

JOIN trips t
    ON r.id = t.route_id

JOIN bookings b
    ON t.id = b.trip_id

WHERE b.status != 'cancelled'

GROUP BY
    r.id,
    r.origin,
    r.destination

ORDER BY
    r.origin,
    r.destination;




-- R2: Bus types with total booking amount greater than 60000

SELECT
    t.bus_type,
    SUM(b.amount_inr) AS total_amount

FROM trips t

JOIN bookings b
    ON t.id = b.trip_id

WHERE b.status != 'cancelled'

GROUP BY
    t.bus_type

HAVING
    SUM(b.amount_inr) > 60000

ORDER BY
    t.bus_type;



-- R3: Find trips with no bookings
SELECT
    t.id,
    r.origin,
    r.destination,
    COUNT(b.id) AS bookings
FROM trips t
JOIN routes r
    ON r.id = t.route_id
LEFT JOIN bookings b
    ON b.trip_id = t.id
GROUP BY
    t.id,
    r.origin,
    r.destination
HAVING COUNT(b.id) = 0
ORDER BY t.id;




--R4
SELECT
    id,
    trip_id,
    passenger_id,
    seats,
    amount_inr,
    status,
    created_at
FROM bookings
WHERE status = 'held'
  AND created_at < '2026-12-01 08:45:00'
ORDER BY id;

-- R5: Ledger entry counts and total amounts

SELECT
    entry_type,
    COUNT(*) AS entry_count,
    SUM(amount_inr) AS total_amount
FROM ledger
GROUP BY entry_type
ORDER BY entry_type;