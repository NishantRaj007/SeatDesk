
def merge_sorted(a, b, key=lambda x: x):
    result = []

    i = 0
    j = 0

    while i < len(a) and j < len(b):
        if key(a[i]) <= key(b[j]):
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1

    # Add any remaining elements from list a
    result.extend(a[i:])

    # Add any remaining elements from list b
    result.extend(b[j:])

    return result



def second_highest_fare(fares):
    highest = None
    second_highest = None

    for fare in fares:
        if highest is None or fare > highest:
            second_highest = highest
            highest = fare

        elif fare != highest and (
            second_highest is None or fare > second_highest
        ):
            second_highest = fare

    return second_highest



def duplicate_bookings(bookings):
    counts = {}

    for booking in bookings:
        pair = (booking["passenger_id"], booking["trip_id"])

        counts[pair] = counts.get(pair, 0) + 1

    duplicates = []

    for pair, count in counts.items():
        if count > 1:
            duplicates.append(pair)

    return sorted(duplicates)



def pairs_for_budget_nested(fares, budget):
    pairs = []
    comparisons = 0

    for i in range(len(fares)):
        for j in range(i + 1, len(fares)):
            comparisons += 1

            if fares[i] + fares[j] == budget:
                pairs.append((i, j))

    return pairs, comparisons


def pairs_for_budget_hashed(fares, budget):
    pairs = []
    seen = {}
    lookups = 0

    for j, fare in enumerate(fares):
        needed = budget - fare

        lookups += 1

        if needed in seen:
            for i in seen[needed]:
                pairs.append((i, j))

        if fare not in seen:
            seen[fare] = []

        seen[fare].append(j)

    pairs.sort()

    return pairs, lookups



import math


def cosine_similarity(a, b):
    dot_product = sum(x * y for x, y in zip(a, b))

    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(y * y for y in b))

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)
