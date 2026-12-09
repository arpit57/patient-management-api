from fastapi import FastAPI, Path, HTTPException, Query
import json
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field, computed_field
from typing import Literal

app = FastAPI()


# ---------------------------------------------------------------
# Pydantic models (the shapes of the data we accept and return)
# ---------------------------------------------------------------

class Patient(BaseModel):
    """A full patient record. Every field is required."""

    id: str = Field(description="Patient ID")
    name: str = Field(description="Patient's full name")
    city: str = Field(description="Patient's city")
    age: int = Field(gt=0, description="Patient's age")
    gender: Literal["male", "female", "other"] = Field(description="Patient's gender")
    height: float = Field(gt=0, description="Patient's height in cm")
    weight: float = Field(gt=0, description="Patient's weight in kg")

    @computed_field
    @property
    def bmi(self) -> float:
        """Body Mass Index, calculated from height (cm) and weight (kg)."""
        # height is stored in centimetres, so convert it to metres first
        height_in_meters = self.height / 100
        bmi_value = self.weight / (height_in_meters ** 2)
        return round(bmi_value, 2)

    @computed_field
    @property
    def verdict(self) -> str:
        """The BMI category as a readable word."""
        # these checks run top to bottom, so the first match wins.
        # because each range is checked in order we do not need to repeat
        # the lower bound (bmi >= 18.5) every time.
        if self.bmi < 18.5:
            return "Underweight"
        if self.bmi < 25:
            return "Normal weight"
        if self.bmi < 30:
            return "Overweight"
        return "Obese"


class PatientUpdate(BaseModel):
    """A partial patient record used for updates.

    Every field is optional, so the caller can send only what changed.
    """

    name: str | None = Field(default=None, description="Patient's full name")
    city: str | None = Field(default=None, description="Patient's city")
    age: int | None = Field(default=None, gt=0, description="Patient's age")
    gender: Literal["male", "female", "other"] | None = Field(
        default=None, description="Patient's gender"
    )
    height: float | None = Field(default=None, gt=0, description="Patient's height in cm")
    weight: float | None = Field(default=None, gt=0, description="Patient's weight in kg")


# ---------------------------------------------------------------
# Small helpers that read and write data.json
# ---------------------------------------------------------------

def load_data():
    """Read data.json and return it as a dict keyed by patient id."""
    # open the file in read mode and turn the JSON text into a Python dict
    with open("data.json", "r") as file:
        data = json.load(file)
    return data


def save_data(data):
    """Write the given dict back to data.json, nicely indented."""
    # open the file in write mode and save the dict as JSON text
    with open("data.json", "w") as file:
        json.dump(data, file, indent=4)


# ---------------------------------------------------------------
# Basic endpoints
# ---------------------------------------------------------------

@app.get("/")
def home():
    """Tell the caller the server is running."""
    return {
        "message": "Server is up, API is working fine",
        "version": "1.0.0",
    }


@app.get("/health")
def check_health():
    """A simple health check, useful on production servers."""
    return {"status": "healthy"}


@app.get("/ui", include_in_schema=False)
def ui():
    """Serve the small HTML page that talks to this API."""
    return FileResponse("ui.html")


# ---------------------------------------------------------------
# Read endpoints
# ---------------------------------------------------------------

@app.get("/view")
def view_records():
    """Return every patient record."""
    # step 1: load all patients from data.json
    data = load_data()
    return data


# a fixed path like /view/stats must be declared BEFORE /view/{patient_id},
# otherwise FastAPI treats the word "stats" as a patient id.
@app.get("/view/stats")
def view_stats():
    """Return simple summary numbers for all patients."""
    # step 1: load all patients and turn the dict into a list of records
    data = load_data()
    records = list(data.values())

    # step 2: if there are no patients, return an empty summary
    if not records:
        return {
            "total_patients": 0,
            "average_age": 0,
            "average_bmi": 0,
            "verdict_counts": {},
        }

    # step 3: calculate the totals and averages
    total = len(records)

    age_sum = 0
    bmi_sum = 0
    for patient_record in records:
        age_sum = age_sum + patient_record["age"]
        bmi_sum = bmi_sum + patient_record["bmi"]

    average_age = round(age_sum / total, 2)
    average_bmi = round(bmi_sum / total, 2)

    # step 4: count how many patients fall into each verdict
    verdict_counts = {}
    for patient_record in records:
        verdict = patient_record["verdict"]
        if verdict in verdict_counts:
            verdict_counts[verdict] = verdict_counts[verdict] + 1
        else:
            verdict_counts[verdict] = 1

    return {
        "total_patients": total,
        "average_age": average_age,
        "average_bmi": average_bmi,
        "verdict_counts": verdict_counts,
    }


@app.get("/view/{patient_id}")
def view_patient(
    patient_id: str = Path(..., description="Patient ID in DB", examples=["P001"])
):
    """Return one patient record, looked up by its id."""
    # step 1: load all patients from data.json
    data = load_data()

    # step 2: if the id is missing, stop with a 404 error
    if patient_id not in data:
        raise HTTPException(status_code=404, detail="No data found")

    # step 3: return the matching record
    return data[patient_id]


@app.get("/sort")
def sort_records(
    sort_by: str = Query(
        ..., description="Sort by age, height, weight or bmi", examples=["age"]
    ),
    order: str = Query(..., description="asc or desc", examples=["asc"]),
):
    """Return all patients sorted by one field."""
    # step 1: load all patients from data.json
    data = load_data()

    # step 2: make sure the caller asked for a field we support
    allowed_fields = ["age", "height", "bmi", "weight"]
    if sort_by not in allowed_fields:
        raise HTTPException(status_code=400, detail="Invalid sort field")

    # step 3: make sure the order is either asc or desc
    if order not in ["asc", "desc"]:
        raise HTTPException(status_code=400, detail="Invalid order")

    # step 4: turn the dict into a list of records
    records = list(data.values())

    # a small function that tells sorted() which value to compare.
    # we use a named function instead of a lambda so it is easier to read.
    def value_to_sort_by(patient_record):
        return patient_record[sort_by]

    # step 5: sort the records and return them
    reverse_order = (order == "desc")
    sorted_records = sorted(records, key=value_to_sort_by, reverse=reverse_order)
    return sorted_records


# ---------------------------------------------------------------
# Write endpoints
# ---------------------------------------------------------------

@app.post("/create")
def create_patient(patient: Patient):
    """Add a new patient record."""
    # step 1: load all patients from data.json
    data = load_data()

    # step 2: refuse if this id is already taken
    if patient.id in data:
        raise HTTPException(status_code=400, detail="Patient ID already exists")

    # step 3: save the record using the id as its dictionary key.
    # the id is the key, so we drop it from the stored record.
    data[patient.id] = patient.model_dump(exclude=["id"])

    # step 4: write the updated data back to data.json
    save_data(data)

    # step 5: tell the caller it worked
    return JSONResponse(
        content={"message": "Patient created successfully"}, status_code=201
    )


@app.put("/update/{patient_id}")
def update_patient(patient_id: str, patient_update: PatientUpdate):
    """Update only the fields the caller sends for one patient."""
    # step 1: load all patients from data.json
    data = load_data()

    # step 2: if the id is missing, stop with a 404 error
    if patient_id not in data:
        raise HTTPException(status_code=404, detail="Data not found")

    # step 3: merge the new values into the existing record.
    # exclude_unset=True means we only take fields the caller actually sent.
    existing_record = data[patient_id]
    changes = patient_update.model_dump(exclude_unset=True)
    existing_record.update(changes)

    # step 4: rebuild the full record so bmi and verdict are recalculated,
    # then store it again without the id (the id stays the dictionary key)
    patient_obj = Patient(id=patient_id, **existing_record)
    data[patient_id] = patient_obj.model_dump(exclude=["id"])

    # step 5: write the updated data back to data.json
    save_data(data)

    # step 6: tell the caller it worked
    return JSONResponse(
        status_code=200, content={"message": "Patient record updated successfully"}
    )


@app.delete("/delete/{patient_id}")
def delete_patient(patient_id: str):
    """Delete one patient record."""
    # step 1: load all patients from data.json
    data = load_data()

    # step 2: if the id is missing, stop with a 404 error
    if patient_id not in data:
        raise HTTPException(status_code=404, detail="Data not found")

    # step 3: remove the record and save the updated data
    del data[patient_id]
    save_data(data)

    # step 4: tell the caller it worked
    return JSONResponse(
        status_code=200, content={"message": "Patient record deleted successfully"}
    )
