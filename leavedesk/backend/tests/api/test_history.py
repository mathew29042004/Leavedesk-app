def history(client, headers, request_id):
    return client.get(f"/leave-requests/{request_id}/history", headers=headers)


def test_history_lists_each_step(client, divya, latha, apply):
    request_id = apply().json()["id"]
    client.post(f"/leave-requests/{request_id}/approve", headers=latha)

    steps = history(client, divya, request_id).json()
    assert [(step["action"], step["actor_name"]) for step in steps] == [
        ("SUBMITTED", "Divya Nair"),
        ("APPROVED", "Latha Menon"),
    ]
    assert steps[0]["at"] <= steps[1]["at"]
    assert history(client, latha, request_id).json() == steps


def test_history_of_a_cancelled_request(client, divya, apply):
    request_id = apply().json()["id"]
    client.delete(f"/leave-requests/{request_id}", headers=divya)
    actions = [step["action"] for step in history(client, divya, request_id).json()]
    assert actions == ["SUBMITTED", "CANCELLED"]


def test_history_is_private(client, arun, apply):
    request_id = apply().json()["id"]
    assert history(client, arun, request_id).status_code == 404
    assert history(client, arun, 999).status_code == 404
    assert client.get(f"/leave-requests/{request_id}/history").status_code == 401
