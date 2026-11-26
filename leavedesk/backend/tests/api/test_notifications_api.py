import asyncio

import pytest

from leavedesk.api.stream import Broker, event_stream
from leavedesk.domain.models import Event


def messages(client, headers, query=""):
    return client.get(f"/notifications{query}", headers=headers).json()["items"]


def test_submit_notifies_both(client, divya, latha, arun, apply):
    apply()
    assert len(messages(client, divya)) == 1
    assert messages(client, latha)[0]["event"] == "SUBMITTED"
    assert messages(client, arun) == []


def test_unread_come_first(client, divya, latha, apply):
    request_id = apply().json()["id"]
    client.post(f"/leave-requests/{request_id}/approve", headers=latha)
    newest, oldest = messages(client, divya)
    assert newest["event"] == "APPROVED"

    response = client.post(f"/notifications/{newest['id']}/read", headers=divya)
    assert response.json()["read"] is True
    assert [n["id"] for n in messages(client, divya)] == [oldest["id"], newest["id"]]
    assert [n["id"] for n in messages(client, divya, "?unread=true")] == [oldest["id"]]


def test_pages(client, divya, apply):
    for day in ["2026-06-10", "2026-06-11", "2026-06-12"]:
        apply(day)
    first = client.get("/notifications?limit=2", headers=divya).json()
    second = client.get(
        "/notifications", params={"limit": 2, "cursor": first["next_cursor"]}, headers=divya
    ).json()
    ids = [n["id"] for n in first["items"] + second["items"]]
    assert len(set(ids)) == 3
    assert second["next_cursor"] is None
    assert client.get("/notifications?cursor=bad", headers=divya).status_code == 400


def test_cannot_read_someone_elses(client, divya, latha, apply):
    apply()
    notification_id = messages(client, latha)[0]["id"]
    assert client.post(f"/notifications/{notification_id}/read", headers=divya).status_code == 404
    assert client.post("/notifications/999/read", headers=divya).status_code == 404


def test_read_all(client, divya, apply):
    apply("2026-06-10")
    apply("2026-06-11")
    assert client.post("/notifications/read-all", headers=divya).json()["count"] == 2
    assert messages(client, divya, "?unread=true") == []


def test_actions_queue_the_notifier(client, divya, latha, apply, mock_delivery):
    def sent():
        notifications = mock_delivery.send.call_args.args[0]
        return [(n.event, n.recipient_id) for n in notifications]

    first = apply("2026-06-10").json()["id"]
    assert sent() == [(Event.SUBMITTED, 3), (Event.SUBMITTED, 1)]
    client.post(f"/leave-requests/{first}/approve", headers=latha)
    assert sent() == [(Event.APPROVED, 3)]
    second = apply("2026-06-11").json()["id"]
    client.post(f"/leave-requests/{second}/reject", json={"reason": "No"}, headers=latha)
    assert sent() == [(Event.REJECTED, 3)]
    third = apply("2026-06-12").json()["id"]
    client.delete(f"/leave-requests/{third}", headers=divya)
    assert sent() == [(Event.CANCELLED, 3), (Event.CANCELLED, 1)]


def test_failed_action_queues_nothing(client, latha, apply, mock_delivery):
    apply("2026-06-12", "2026-06-10")
    client.post("/leave-requests/999/approve", headers=latha)
    mock_delivery.send.assert_not_called()


def test_stream_sends_only_your_own():
    async def run():
        broker = Broker()
        events = event_stream(broker, 3, keepalive=5)
        assert await anext(events) == ": connected\n\n"
        broker.publish(1, {"message": "for Latha"})
        broker.publish(3, {"message": "for Divya"})
        text = await anext(events)
        await events.aclose()
        return text, broker

    text, broker = asyncio.run(run())
    assert text.startswith("event: notification")
    assert "for Divya" in text
    assert broker.queues[3] == []


def test_stream_keeps_the_line_open():
    async def run():
        events = event_stream(Broker(), 3, keepalive=0.01)
        await anext(events)
        text = await anext(events)
        await events.aclose()
        return text

    assert asyncio.run(run()) == ": still here\n\n"


@pytest.mark.parametrize("query", ["", "?access_token=wrong"])
def test_stream_needs_a_token(client, query):
    assert client.get(f"/notifications/stream{query}").status_code == 401
