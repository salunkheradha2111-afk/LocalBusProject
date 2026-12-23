
import csv
import os
import math
from datetime import date, datetime, timedelta
from flask import Flask, render_template, request

app = Flask(__name__)

DATA_FOLDER = os.path.join(os.path.dirname(__file__), "data")


def read_csv(filename):
    path = os.path.join(DATA_FOLDER, filename)

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


# Read the GTFS files
routes_data = read_csv("routes.txt")
trips_data = read_csv("trips.txt")
stop_times_data = read_csv("stop_times.txt")
stops_data = read_csv("stops.txt")
calendar_data = read_csv("calendar.txt")


# Store bus stops and their coordinates
stops = {}
stop_coordinates = {}

for stop in stops_data:
    stop_id = stop["stop_id"]
    stop_name = stop["stop_name"]

    stops[stop_id] = stop_name

    stop_coordinates[stop_name] = [
        float(stop["stop_lat"]),
        float(stop["stop_lon"])
    ]


# Find services operating on today's date
today = date.today()
active_services = set()

day_names = [
    "monday", "tuesday", "wednesday",
    "thursday", "friday", "saturday", "sunday"
]

today_name = day_names[today.weekday()]

for service in calendar_data:
    start_date = datetime.strptime(
        service["start_date"], "%Y%m%d"
    ).date()

    end_date = datetime.strptime(
        service["end_date"], "%Y%m%d"
    ).date()

    if (start_date <= today <= end_date
            and service[today_name] == "1"):
        active_services.add(service["service_id"])


# Connect trips with their routes
route_lookup = {
    route["route_id"]: route
    for route in routes_data
}

trip_lookup = {}

for trip in trips_data:
    if trip["service_id"] in active_services:
        trip_lookup[trip["trip_id"]] = trip


# Group stop times by trip
trip_stops = {}

for item in stop_times_data:
    trip_id = item["trip_id"]

    if trip_id in trip_lookup:
        trip_stops.setdefault(trip_id, []).append(item)


# Sort stops in their correct order
for trip_id in trip_stops:
    trip_stops[trip_id].sort(
        key=lambda x: int(x["stop_sequence"])
    )


def time_to_seconds(value):
    hours, minutes, seconds = map(int, value.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def display_time(value):
    seconds = time_to_seconds(value)
    days = seconds // 86400
    seconds = seconds % 86400

    time_value = (
        datetime.min + timedelta(seconds=seconds)
    ).strftime("%I:%M %p")

    if days:
        return time_value + " (+1 day)"

    return time_value


def calculate_distance(route):
    distance = 0

    for i in range(len(route) - 1):
        lat1, lon1 = stop_coordinates[route[i]]
        lat2, lon2 = stop_coordinates[route[i + 1]]

        lat1, lat2 = math.radians(lat1), math.radians(lat2)
        lon1, lon2 = math.radians(lon1), math.radians(lon2)

        a = (
            math.sin((lat2 - lat1) / 2) ** 2
            + math.cos(lat1) * math.cos(lat2)
            * math.sin((lon2 - lon1) / 2) ** 2
        )

        distance += 6371 * 2 * math.atan2(
            math.sqrt(a), math.sqrt(1 - a)
        )

    return round(distance, 2)


@app.route("/")
def home():
    stop_names = sorted(set(stops.values()))
    return render_template("index.html", stop_names=stop_names)


@app.route("/search", methods=["POST"])
def search():
    source = request.form.get("source", "").strip()
    destination = request.form.get("destination", "").strip()

    results = []

    source_ids = {
        stop_id for stop_id, name in stops.items()
        if name.lower() == source.lower()
    }

    destination_ids = {
        stop_id for stop_id, name in stops.items()
        if name.lower() == destination.lower()
    }

    if source_ids and destination_ids and source.lower() != destination.lower():

        for trip_id, trip in trip_lookup.items():

            journey = trip_stops.get(trip_id, [])

            for i, start in enumerate(journey):

                if start["stop_id"] not in source_ids:
                    continue

                for j in range(i + 1, len(journey)):

                    end = journey[j]

                    if end["stop_id"] not in destination_ids:
                        continue

                    segment = journey[i:j + 1]

                    route_names = [
                        stops[item["stop_id"]]
                        for item in segment
                    ]

                    departure = start["departure_time"]
                    arrival = end["arrival_time"]

                    duration = (
                        time_to_seconds(arrival)
                        - time_to_seconds(departure)
                    ) // 60

                    if duration < 0:
                        continue

                    route_info = route_lookup.get(
                        trip["route_id"], {}
                    )

                    results.append({
                        "number": route_info.get(
                            "route_short_name", "N/A"
                        ),
                        "name": route_info.get(
                            "route_long_name", "Bus Route"
                        ),
                        "time": display_time(departure),
                        "arrival": display_time(arrival),
                        "route": route_names,
                        "distance": calculate_distance(route_names),
                        "duration": duration
                    })

    results.sort(
       key=lambda x: x["time"]
    )

    return render_template(
        "results.html",
        source=source,
        destination=destination,
        results=results,
        stop_coordinates=stop_coordinates
    )


if __name__ == "__main__":
    app.run(debug=True)


