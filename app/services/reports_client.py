import os, time, httpx

REPORTS_URL = os.getenv("REPORTS_URL", "http://reports:8001")

class ReportsUnavailable(Exception):
    pass

def notify_report(restaurant_id: int) -> None:
    t0 = time.monotonic()
    timeout = httpx.Timeout(connect=1.0, read=1.0, write=1.0, pool=1.0)
    try:
        r = httpx.post(f"{REPORTS_URL}/report", json={"restaurant_id": restaurant_id}, timeout=timeout)
        r.raise_for_status()
        print(f"notify_report ok in {time.monotonic()-t0:.2f}s", flush=True)
    except Exception as exc:
        print(f"notify_report fail in {time.monotonic()-t0:.2f}s: {exc}", flush=True)
        raise ReportsUnavailable(str(exc)) from exc