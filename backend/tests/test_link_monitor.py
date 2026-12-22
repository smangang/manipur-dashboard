import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.main import app
from ingestion import link_monitor
from ingestion.http import PoliteClient
from ingestion.registry import load_registry
from ingestion.seed import seed

SLUG = "chief-minister-gi-hakshelgi-tengbang-cmht"
PAGE = "https://cmdashboard.mn.gov.in/?p=1656"


@pytest.fixture
def source(engine):
    registry = load_registry()
    with engine.begin() as conn:
        seed(conn, registry)
    return registry["cm_dashboard_schemes"].model_copy(
        update={"enabled": True, "robots_status": "allowed", "tos_status": "allowed"}
    )


def check(engine, source, body="Same", status=200):
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(
            status if str(request.url) == PAGE else 200,
            html=f"<script>token = {id(request)}</script><p>{body}</p>",
        )

    client = PoliteClient(Settings(), httpx.MockTransport(handler), sleep=lambda _: None)
    with client:
        return link_monitor.monitor_source(source, engine, client)


def changed():
    return TestClient(app).get(f"/api/v1/schemes/{SLUG}").json()["source_changed"]


def test_only_a_real_text_change_flags_a_scheme(engine, source):
    assert check(engine, source) == "success"
    assert check(engine, source) == "success"
    assert not changed()
    assert check(engine, source, body="New limit") == "success"
    assert changed()


def test_verifying_the_scheme_again_clears_the_flag(engine, source):
    check(engine, source)
    check(engine, source, body="New limit")
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE core.schemes SET last_verified = (now() + interval '1 day')::date")
        )
    assert not changed()


def test_an_outage_is_a_problem_but_not_a_change(engine, source):
    check(engine, source)
    assert check(engine, source, body="Error", status=503) == "partial"
    assert check(engine, source) == "success"
    assert not changed()


def test_nothing_runs_while_all_sources_are_disabled(engine, source, capsys):
    assert link_monitor.main() == 0
    assert "0 of 7 scheme sources" in capsys.readouterr().out
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM ops.ingestion_runs")).scalar_one() == 0
