import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from main import Patient, app

SEED = [
    {
        "id": "P001",
        "name": "Seed Normal",
        "city": "Mumbai",
        "age": 30,
        "gender": "male",
        "height": 170.0,
        "weight": 60.0,
    },
    {
        "id": "P002",
        "name": "Seed Under",
        "city": "Delhi",
        "age": 24,
        "gender": "female",
        "height": 175.0,
        "weight": 50.0,
    },
    {
        "id": "P003",
        "name": "Seed Obese",
        "city": "Mumbai",
        "age": 45,
        "gender": "other",
        "height": 165.0,
        "weight": 85.0,
    },
]


@pytest.fixture
def client(tmp_path, monkeypatch):
    data = {}
    for record in SEED:
        patient = Patient(**record)
        data[patient.id] = patient.model_dump(exclude={"id"})

    (tmp_path / "data.json").write_text(json.dumps(data, indent=4))
    monkeypatch.chdir(tmp_path)
    return TestClient(app)


@pytest.fixture
def data_path(client, tmp_path):
    return tmp_path / "data.json"
