import os

import requests
from dotenv import load_dotenv

load_dotenv()


def get_route_at_time(origin, destination, departure_timestamp):
    api_key = os.getenv("SERPAPI_KEY")
    if not api_key:
        print("SerpApi configuration error: SERPAPI_KEY is not set")
        return None

    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google_maps_directions",
        "start_addr": origin,
        "end_addr": destination,
        "travel_mode": "0",
        "time": f"depart_at:{departure_timestamp}",
        "api_key": api_key,
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        if data.get("error"):
            print("SerpApi response error:", data["error"])
            return None
        return data
    except (requests.RequestException, ValueError) as error:
        print("SerpApi request failed:", error)
        return None
