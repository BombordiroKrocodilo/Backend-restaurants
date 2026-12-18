from fastapi import FastAPI
from pydantic import BaseModel
import uuid
import time

app = FastAPI(title="Reports service")

REPORTS: list[dict] = []


class ReportIn(BaseModel):
    restaurant_id: int


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/report", status_code=201)
def create_report(payload: ReportIn):
    item = {
        "id": str(uuid.uuid4()),
        "restaurant_id": payload.restaurant_id,
        "created_at": time.time(),
    }
    REPORTS.append(item)
    print(f"REPORT restaurant_id={payload.restaurant_id} id={item['id']}")
    return item


@app.get("/reports")
def list_reports():
    return REPORTS