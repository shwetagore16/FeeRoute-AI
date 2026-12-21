from datetime import date
import httpx
from sqlalchemy import update
from server import schema_v1 as s
from server.database import engine
from test_workspace import account, body


def test_reference_rate_cache_and_outage(environment, monkeypatch):
    client, _ = account(environment, "fx-reader", "student")

    def feed(url, params, timeout):
        assert url == "https://api.frankfurter.dev/v2/rates"
        assert params["quotes"] == "INR" and params["base"] == "USD"
        return httpx.Response(
            200,
            json=[
                {
                    "base": "USD",
                    "quote": "INR",
                    "date": date.today().isoformat(),
                    "rate": "81.25",
                }
            ],
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", feed)
    data = body(client.get("/api/v1/fx/USD"))
    assert (
        data["status"] == "refreshed"
        and float(data["observations"][0]["rate"]) == 81.25
    )

    def outage(*args, **kwargs):
        raise httpx.ConnectError("test transport offline")

    monkeypatch.setattr(httpx, "get", outage)
    assert body(client.get("/api/v1/fx/USD"))["status"] == "cached"
    with engine().begin() as db:
        db.execute(update(s.rates).values(created=s.now() - 7200))
    assert body(client.get("/api/v1/fx/USD"))["status"] == "offline cache"
    assert client.get("/api/v1/fx/EUR").status_code == 503
