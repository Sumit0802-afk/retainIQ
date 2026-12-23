"""What changes when RetainIQ runs on a hosting service."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_visitor
from app.core.config import Settings, settings
from app.main import app


def online(**values) -> Settings:
    return Settings(_env_file=None, app_env="production", website_url="https://retainiq.vercel.app/", **values)


@pytest.fixture(autouse=True)
def no_saved_settings(monkeypatch):
    for name in ("API_URL", "CORS_ORIGINS", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("address", ["postgresql://u:p@host/db?sslmode=require", "postgres://u:p@host/db?sslmode=require", " postgresql+psycopg://u:p@host/db?sslmode=require\n"])
def test_database_address_can_be_pasted_as_the_host_shows_it(address):
    assert online(database_url=address).database_url == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_one_website_address_is_enough():
    chosen = online()
    assert chosen.website_url == chosen.api_url == "https://retainiq.vercel.app"
    assert "https://retainiq.vercel.app" in chosen.cors_origin_list
    assert online(api_url="https://api.example.com").api_url == "https://api.example.com"
    assert Settings(_env_file=None).api_url == "http://localhost:8000"


def test_visitor_address_behind_a_proxy(monkeypatch):
    request = SimpleNamespace(headers={"x-forwarded-for": "203.0.113.9, 10.0.0.1"}, client=SimpleNamespace(host="10.0.0.2"))
    assert get_visitor(request).ip_address == "10.0.0.2"
    monkeypatch.setattr(settings, "behind_proxy", True)
    assert get_visitor(request).ip_address == "203.0.113.9"
    request.headers = {}
    assert get_visitor(request).ip_address == "10.0.0.2"


def test_replies_are_never_cached():
    assert TestClient(app).get("/api/v1/health").headers["cache-control"] == "no-store"
