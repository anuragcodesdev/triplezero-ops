import random
import math
from datetime import datetime, timedelta

from psycopg2.extras import execute_values

from app.db import get_connection
from app.seed import INCIDENTS, INCIDENT_TYPES

TOTAL_ROWS = 100000
BATCH_SIZE = 5000


TOWNS = {
    # "Town name": {
    #   "latitude": 0.0, 
    #   "longitude": 0.0, 
    #   "weight": 0.0, 
    #   "spread_km": 0.0,
    # },

    # Melbourne metropolitan area (40%)
    "Melbourne CBD": {
        "latitude": -37.8136,
        "longitude": 144.9631,
        "weight": 0.04,
        "spread_km": 1.0,
    },
    "Dandenong": {
        "latitude": -37.9870,
        "longitude": 145.2148,
        "weight": 0.035,
        "spread_km": 1.5,
    },
    "Frankston": {
        "latitude": -38.1420,
        "longitude": 145.1237,
        "weight": 0.025,
        "spread_km": 1.5,
    },
    "Mornington": {
        "latitude": -38.2179,
        "longitude": 145.0388,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Cranbourne": {
        "latitude": -38.0996,
        "longitude": 145.2834,
        "weight": 0.025,
        "spread_km": 1.5,
    },
    "Pakenham": {
        "latitude": -38.0719,
        "longitude": 145.4740,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Berwick": {
        "latitude": -38.0307,
        "longitude": 145.3444,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Narre Warren": {
        "latitude": -38.0264,
        "longitude": 145.3040,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Ringwood": {
        "latitude": -37.8150,
        "longitude": 145.2280,
        "weight": 0.025,
        "spread_km": 1.5,
    },
    "Box Hill": {
        "latitude": -37.8189,
        "longitude": 145.1250,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Sunshine": {
        "latitude": -37.7880,
        "longitude": 144.8320,
        "weight": 0.025,
        "spread_km": 1.5,
    },
    "Werribee": {
        "latitude": -37.9000,
        "longitude": 144.6610,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Melton": {
        "latitude": -37.6833,
        "longitude": 144.5833,
        "weight": 0.015,
        "spread_km": 1.5,
    },
    "Craigieburn": {
        "latitude": -37.6000,
        "longitude": 144.9430,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Epping": {
        "latitude": -37.6500,
        "longitude": 145.0230,
        "weight": 0.02,
        "spread_km": 1.5,
    },
    "Heidelberg": {
        "latitude": -37.7560,
        "longitude": 145.0670,
        "weight": 0.015,
        "spread_km": 1.5,
    },
    "Rosebud": {
        "latitude": -38.3550,
        "longitude": 144.9060,
        "weight": 0.015,
        "spread_km": 1.5,
    },

    # Regional Victoria (60%)
    "Geelong": {
        "latitude": -38.1499,
        "longitude": 144.3617,
        "weight": 0.08,
        "spread_km": 2.0,
    },
    "Ballarat": {
        "latitude": -37.5622,
        "longitude": 143.8503,
        "weight": 0.07,
        "spread_km": 2.0,
    },
    "Bendigo": {
        "latitude": -36.7570,
        "longitude": 144.2794,
        "weight": 0.07,
        "spread_km": 2.0,
    },
    "Shepparton": {
        "latitude": -36.3833,
        "longitude": 145.4000,
        "weight": 0.05,
        "spread_km": 2.0,
    },
    "Wodonga": {
        "latitude": -36.1218,
        "longitude": 146.8881,
        "weight": 0.04,
        "spread_km": 2.0,
    },
    "Mildura": {
        "latitude": -34.1855,
        "longitude": 142.1625,
        "weight": 0.04,
        "spread_km": 2.0,
    },
    "Warrnambool": {
        "latitude": -38.3833,
        "longitude": 142.4833,
        "weight": 0.035,
        "spread_km": 2.0,
    },
    "Traralgon": {
        "latitude": -38.1950,
        "longitude": 146.5400,
        "weight": 0.035,
        "spread_km": 2.0,
    },
    "Wangaratta": {
        "latitude": -36.3584,
        "longitude": 146.3206,
        "weight": 0.03,
        "spread_km": 2.0,
    },
    "Horsham": {
        "latitude": -36.7113,
        "longitude": 142.1998,
        "weight": 0.025,
        "spread_km": 2.0,
    },
    "Sale": {
        "latitude": -38.1100,
        "longitude": 147.0680,
        "weight": 0.025,
        "spread_km": 2.0,
    },
    "Bairnsdale": {
        "latitude": -37.8300,
        "longitude": 147.6300,
        "weight": 0.02,
        "spread_km": 2.0,
    },
    "Echuca": {
        "latitude": -36.1280,
        "longitude": 144.7500,
        "weight": 0.02,
        "spread_km": 2.0,
    },
    "Warragul": {
        "latitude": -38.1630,
        "longitude": 145.9320,
        "weight": 0.02,
        "spread_km": 2.0,
    },
    "Swan Hill": {
        "latitude": -35.3378,
        "longitude": 143.5544,
        "weight": 0.02,
        "spread_km": 2.0,
    },
    "Colac": {
        "latitude": -38.3390,
        "longitude": 143.5840,
        "weight": 0.015,
        "spread_km": 2.0,
    },
}
# --- Time and status settings ---
# A fixed "now" so the data comes out the same whenever the loader runs.
# random.seed(42) fixes the random choices. REFERENCE_NOW fixes the clock they are measured from.
REFERENCE_NOW = datetime(2026, 8, 28, 12, 0)
RECENT_HOURS = 6     # "recent" means reported within this many hours of NOW
LOOKBACK_DAYS = 30   # the oldest incident is this many days before NOW

# Buckets: (recent or old, active or closed) and the share of rows in each.
RECENT_ACTIVE_SHARE = 0.05  # share of rows that are recent AND still active
BUCKETS = {
    ("recent", "active"): RECENT_ACTIVE_SHARE,
    ("recent", "closed"): 0.03,
    ("old", "closed"): 0.90,
    ("old", "active"): 0.02,
}

# Active incidents are not closed yet. A flat split for now (a simplification).
ACTIVE_STATUSES = {"reported": 0.1, "dispatched": 0.1, "contained": 0.8}

# How long a closed incident stays open, in hours: (min, max) by severity.
DURATION_HOURS = {1: (0.25, 2), 2: (0.25, 10), 3: (0.25, 15), 4: (0.25, 48)}


def pick_town():
    """TODO: return a town name, chosen according to each town's share."""
    town = random.choices(
        population= list(TOWNS.keys()),
        weights=[town["weight"] for town in TOWNS.values()],
                 k=1,
    )[0]

    return town


def make_coords(town):
    """Return (lat, lon) for one incident, scattered around the town centre.

    The order is (latitude, longitude). The scatter is a normal distribution
    whose standard deviation is the town's spread_km.
    """
    data = TOWNS[town]
    latitude = data['latitude']
    longitude = data['longitude']
    spread_km = data['spread_km']

    # Coordinates are stored in degrees but the spread is in km, so must convert.
    lat_spread_deg = spread_km / 111

    # A degree of longitude covers less ground away from the equator
    # (111 km * cos(latitude)), so the same distance needs more degrees.
    lon_spread_deg = spread_km / (111 * math.cos(math.radians(latitude)))

    # gauss(centre, sd): about 68% of points land within 1 sd of the centre,
    # about 95% within 2 sd, and a few land further out. (sd is the spread)
    moved_latitude = random.gauss(latitude, lat_spread_deg)
    moved_longitude = random.gauss(longitude, lon_spread_deg)

    return (moved_latitude, moved_longitude)


def pick_incident_type(town):
    """TODO: random, or does it depend on the town? Your W1-2 decision."""
    return random.choice(INCIDENT_TYPES)


def make_times_and_status(severity):
    """Return (status, reported_at, closed_at), consistent with each other.

    Rules: reported_at <= closed_at <= REFERENCE_NOW, and closed_at is None
    exactly when the status is not "closed".
    """
    # 1. Pick the bucket: recent or old, active or closed.
    age, state = random.choices(
        population=list(BUCKETS.keys()),
        weights=list(BUCKETS.values()),
        k=1,
    )[0]

    # 2. Pick reported_at, measured back from NOW.
    if age == "recent" and state == "closed":
        # At least 1 hour back, so a 15-minute minimum duration always fits.
        hours_ago = random.uniform(1, RECENT_HOURS)
    elif age == "recent":
        hours_ago = random.uniform(0, RECENT_HOURS)
    else:
        hours_ago = random.uniform(RECENT_HOURS, LOOKBACK_DAYS * 24)
    reported_at = REFERENCE_NOW - timedelta(hours=hours_ago)

    # 3. Active: pick a status that is not closed. closed_at stays empty.
    if state == "active":
        status = random.choices(
            population=list(ACTIVE_STATUSES.keys()),
            weights=list(ACTIVE_STATUSES.values()),
            k=1,
        )[0]
        return status, reported_at, None

    # 4. Closed: pick a duration within the allowed range.
    # The upper bound is the smaller of the severity's maximum and the hours until NOW,
    # so closed_at is never in the future. hours_ago is the room until NOW.
    min_hours, max_hours = DURATION_HOURS[severity]
    duration = random.uniform(min_hours, min(max_hours, hours_ago))
    closed_at = reported_at + timedelta(hours=duration)
    return "closed", reported_at, closed_at


def make_row():
    town = pick_town()
    lat, lon = make_coords(town)
    incident_type = pick_incident_type(town)
    description, severity = random.choice(INCIDENTS[incident_type])
    status, reported_at, closed_at = make_times_and_status(severity)
    return (incident_type, lat, lon, description, severity, status, reported_at, closed_at)


SQL = """
    INSERT INTO incidents
        (incident_type, latitude, longitude, description,
         severity, status, reported_at, closed_at)
    VALUES %s
"""


def load():
    random.seed(42)
    conn = get_connection()
    cur = conn.cursor()
    try:
        for start in range(0, TOTAL_ROWS, BATCH_SIZE):
            rows = [make_row() for _ in range(BATCH_SIZE)]
            execute_values(cur, SQL, rows)
            conn.commit()
            print(f"inserted {start + BATCH_SIZE}")
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    load()