import os
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_restaurant_requires_auth():
    r = client.post("/api/restaurants", json={"title": "T", "address": "A", "cuisine": "C"})
    assert r.status_code == 401


def test_missing_restaurant_404():
    r = client.get("/api/restaurants/999999")
    assert r.status_code == 404