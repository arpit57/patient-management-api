import json

import pytest


def test_home_returns_up_message(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()


def test_health_reports_healthy(client):
    response = client.get("/health")
    assert response.json() == {"status": "healthy"}


def test_view_returns_all_seed_records(client):
    response = client.get("/view")
    assert response.status_code == 200
    assert set(response.json()) == {"P001", "P002", "P003"}


def test_view_stats_returns_aggregates_not_a_patient(client):
    response = client.get("/view/stats")
    body = response.json()
    assert response.status_code == 200
    assert body["total_patients"] == 3


def test_view_stats_counts_verdicts(client):
    body = client.get("/view/stats").json()
    assert body["verdict_counts"] == {
        "Normal weight": 1,
        "Underweight": 1,
        "Obese": 1,
    }


def test_view_patient_returns_record(client):
    response = client.get("/view/P001")
    assert response.status_code == 200
    assert response.json()["name"] == "Seed Normal"


def test_view_unknown_patient_returns_404(client):
    response = client.get("/view/NOPE")
    assert response.status_code == 404


def test_sort_by_age_desc_returns_oldest_first(client):
    response = client.get("/sort", params={"sort_by": "age", "order": "desc"})
    ages = [record["age"] for record in response.json()]
    assert ages == sorted(ages, reverse=True)


def test_sort_by_bmi_asc_uses_stored_bmi(client):
    response = client.get("/sort", params={"sort_by": "bmi", "order": "asc"})
    bmis = [record["bmi"] for record in response.json()]
    assert bmis == sorted(bmis)


def test_sort_rejects_unknown_field_with_400(client):
    response = client.get("/sort", params={"sort_by": "name", "order": "asc"})
    assert response.status_code == 400


def test_sort_rejects_unknown_order_with_400(client):
    response = client.get("/sort", params={"sort_by": "age", "order": "up"})
    assert response.status_code == 400


def test_create_patient_returns_201(client):
    payload = {
        "id": "P100",
        "name": "New Person",
        "city": "Pune",
        "age": 28,
        "gender": "female",
        "height": 160.0,
        "weight": 55.0,
    }
    response = client.post("/create", json=payload)
    assert response.status_code == 201


def test_create_patient_is_saved_and_bmi_computed(client, data_path):
    payload = {
        "id": "P100",
        "name": "New Person",
        "city": "Pune",
        "age": 28,
        "gender": "female",
        "height": 160.0,
        "weight": 55.0,
    }
    client.post("/create", json=payload)
    saved = json.loads(data_path.read_text())["P100"]
    assert saved["bmi"] == pytest.approx(round(55.0 / (160.0 / 100) ** 2, 2))


def test_create_duplicate_id_returns_400(client):
    payload = {
        "id": "P001",
        "name": "Duplicate",
        "city": "Delhi",
        "age": 30,
        "gender": "male",
        "height": 170.0,
        "weight": 60.0,
    }
    response = client.post("/create", json=payload)
    assert response.status_code == 400


def test_create_invalid_gender_returns_422(client):
    payload = {
        "id": "P200",
        "name": "Bad Gender",
        "city": "Delhi",
        "age": 30,
        "gender": "alien",
        "height": 170.0,
        "weight": 60.0,
    }
    response = client.post("/create", json=payload)
    assert response.status_code == 422


def test_create_missing_field_returns_422(client):
    payload = {
        "id": "P201",
        "name": "Missing Weight",
        "city": "Delhi",
        "age": 30,
        "gender": "male",
        "height": 170.0,
    }
    response = client.post("/create", json=payload)
    assert response.status_code == 422


def test_update_recomputes_bmi_when_weight_changes(client, data_path):
    response = client.put("/update/P001", json={"weight": 90.0})
    assert response.status_code == 200
    saved = json.loads(data_path.read_text())["P001"]
    assert saved["bmi"] == pytest.approx(round(90.0 / (170.0 / 100) ** 2, 2))


def test_update_only_touches_provided_fields(client, data_path):
    original_name = json.loads(data_path.read_text())["P001"]["name"]
    client.put("/update/P001", json={"city": "Pune"})
    saved = json.loads(data_path.read_text())["P001"]
    assert saved["name"] == original_name


def test_update_unknown_patient_returns_404(client):
    response = client.put("/update/NOPE", json={"weight": 70.0})
    assert response.status_code == 404


def test_delete_patient_returns_200(client):
    response = client.delete("/delete/P002")
    assert response.status_code == 200


def test_delete_patient_removes_record(client, data_path):
    client.delete("/delete/P002")
    assert "P002" not in json.loads(data_path.read_text())


def test_delete_unknown_patient_returns_404(client):
    response = client.delete("/delete/NOPE")
    assert response.status_code == 404
