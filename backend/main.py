import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from engine.better_moment import (
    calculate_weather_score,
    calculate_route_score,
    calculate_better_moment_score,
    explain_better_moment,
    calculate_confidence,
)
from services.route_service import get_route_at_time
from services.time_service import generate_time_windows
from services.weather_service import get_weather


app = FastAPI(title="Find the Better Moment API")

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TripRequest(BaseModel):
    origin: str
    destination: str
    start_time: str
    end_time: str


def duration_to_minutes(duration_text):
    """Convert common directions strings such as '1 hr 5 min' to minutes."""
    if not duration_text:
        return None

    hours = re.search(r"(\\d+)\\s*hr", duration_text)
    minutes = re.search(r"(\\d+)\\s*min", duration_text)

    total = (int(hours.group(1)) * 60 if hours else 0)
    total += int(minutes.group(1)) if minutes else 0

    return total if total > 0 else None


@app.get("/")
def home():
    return {"message": "Find the Better Moment API is running!"}


@app.post("/test-weather")
def test_weather():
    # Prototype weather location: Vimal Jyothi Engineering College area.
    latitude = 12.9667
    longitude = 75.3500
    weather = get_weather(latitude, longitude)

    if weather is None:
        raise HTTPException(status_code=502, detail="Weather API unavailable")

    return {
        "message": "Weather API connected!",
        "latitude": latitude,
        "longitude": longitude,
        "weather": weather,
    }


@app.post("/test-route")
def test_route():
    origin = "Vimal Jyothi Engineering College, Chemperi"
    destination = "Taliparamba"
    timestamp = int(datetime.now().timestamp()) + 3600

    route = get_route_at_time(origin, destination, timestamp)
    directions = (route or {}).get("directions", [])

    if not directions:
        raise HTTPException(status_code=502, detail="No route data returned")

    first_route = directions[0]
    return {
        "message": "SerpApi route connected!",
        "origin": origin,
        "destination": destination,
        "distance": first_route.get("formatted_distance"),
        "duration": first_route.get("formatted_duration"),
        "typical_duration": first_route.get("typical_duration_range"),
    }


@app.post("/find-better-moment")
def find_better_moment(request: TripRequest):
    if not request.origin.strip() or not request.destination.strip():
        raise HTTPException(status_code=422, detail="Origin and destination are required")

    try:
        windows = generate_time_windows(request.start_time, request.end_time)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Use valid 24-hour times in HH:MM format, with the end after the start.",
        )

    if not windows:
        raise HTTPException(
            status_code=422,
            detail="The selected range must contain at least one complete 30-minute window.",
        )

    # Current prototype limitation: weather is sampled at the project's fixed
    # Chemperi-area coordinates, not geocoded from the user's destination.
    weather = get_weather(12.9667, 75.3500)
    if not weather or "hourly" not in weather:
        raise HTTPException(status_code=502, detail="Weather data unavailable")

    hourly = weather["hourly"]
    required_fields = (
        "time",
        "temperature_2m",
        "precipitation_probability",
        "wind_speed_10m",
    )
    if any(field not in hourly for field in required_fields):
        raise HTTPException(status_code=502, detail="Weather response is incomplete")

    try:
        local_timezone = ZoneInfo(weather.get("timezone", "UTC"))
    except Exception:
        local_timezone = ZoneInfo("UTC")

    now = datetime.now(local_timezone)
    results = []

    for window in windows:
        target_hour = int(window["start"].split(":")[0])
        target_minute = int(window["start"].split(":")[1])
        departure = now.replace(
            hour=target_hour,
            minute=target_minute,
            second=0,
            microsecond=0,
        )

        # This endpoint currently evaluates same-day windows only.
        if departure <= now:
            continue

        weather_data = None
        for index, time_value in enumerate(hourly["time"]):
            try:
                api_time = datetime.fromisoformat(time_value)
            except (TypeError, ValueError):
                continue

            if api_time.hour == target_hour and api_time.date() == departure.date():
                weather_data = {
                    "temperature": hourly["temperature_2m"][index],
                    "rain_probability": hourly["precipitation_probability"][index],
                    "wind_speed": hourly["wind_speed_10m"][index],
                }
                break

        if weather_data is None:
            continue

        route = get_route_at_time(
            request.origin.strip(),
            request.destination.strip(),
            int(departure.timestamp()),
        )
        directions = (route or {}).get("directions", [])
        if not directions:
            continue

        first_route = directions[0]
        duration_text = first_route.get("formatted_duration")
        duration_minutes = duration_to_minutes(duration_text)
        if duration_minutes is None:
            continue

        weather_score = calculate_weather_score(
            weather_data["rain_probability"],
            weather_data["wind_speed"],
        )
        route_score = calculate_route_score(duration_minutes)
        overall_score = calculate_better_moment_score(route_score, weather_score)

        results.append({
            "start": window["start"],
            "end": window["end"],
            "temperature": weather_data["temperature"],
            "rain_probability": weather_data["rain_probability"],
            "wind_speed": weather_data["wind_speed"],
            "distance": first_route.get("formatted_distance"),
            "travel_duration": duration_text,
            "weather_score": weather_score,
            "route_score": route_score,
            "better_moment_score": overall_score,
        })

    if not results:
        raise HTTPException(
            status_code=503,
            detail=(
                "No future time windows could be evaluated. Check the selected "
                "time range and the availability of weather and route data."
            ),
        )

    best_window = max(results, key=lambda item: item["better_moment_score"])
    scores = [item["better_moment_score"] for item in results]
    reasons = explain_better_moment(
        best_window["rain_probability"],
        best_window["wind_speed"],
        best_window["route_score"],
    )

    return {
        "message": "Better Moment found!",
        "best_window": f"{best_window['start']}–{best_window['end']}",
        "score": best_window["better_moment_score"],
        "confidence": calculate_confidence(scores),
        "travel_duration": best_window["travel_duration"],
        "distance": best_window["distance"],
        "rain_probability": best_window["rain_probability"],
        "wind_speed": best_window["wind_speed"],
        "reasons": reasons,
        "all_windows": results,
    }
