from datetime import datetime, timedelta


def generate_time_windows(start_time, end_time, interval_minutes=30):
    """Return complete, non-overlapping time windows within one day."""
    if interval_minutes <= 0:
        raise ValueError("interval_minutes must be greater than zero")

    start = datetime.strptime(start_time, "%H:%M")
    end = datetime.strptime(end_time, "%H:%M")

    if end <= start:
        return []

    windows = []
    current = start

    while current + timedelta(minutes=interval_minutes) <= end:
        next_time = current + timedelta(minutes=interval_minutes)
        windows.append({
            "start": current.strftime("%H:%M"),
            "end": next_time.strftime("%H:%M"),
        })
        current = next_time

    return windows
