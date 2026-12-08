
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path

import pandas as pd
import numpy as np
import joblib
import xgboost as xgb

from scipy.sparse import hstack, csr_matrix
from datetime import date

# --------------------------------------------------
# PATHS AND MODEL LOADING
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "krishivaani_portable_model"

DATASET_PATH = BASE_DIR / "Agriculture_price_dataset.csv"
METADATA_PATH = MODEL_DIR / "krishivaani_metadata.joblib"
MODEL_PATH = MODEL_DIR / "krishivaani_price_change_xgb.json"

metadata = joblib.load(METADATA_PATH)

model = xgb.XGBRegressor()
model.load_model(str(MODEL_PATH))

encoder = metadata["encoder"]

GROUP_COLUMNS = metadata["group_columns"]
CATEGORICAL_COLUMNS = metadata["categorical_columns"]
NUMERIC_COLUMNS = metadata["numeric_columns"]
MIN_HISTORY = metadata["minimum_history_observations"]
SUPPORTED_COMMODITIES = metadata["supported_commodities"]

# --------------------------------------------------
# DATASET LOADING AND CLEANING
# --------------------------------------------------

df = pd.read_csv(DATASET_PATH)

df["Price Date"] = pd.to_datetime(
    df["Price Date"], errors="coerce"
)

df["Modal_Price"] = pd.to_numeric(
    df["Modal_Price"], errors="coerce"
)

df = df.dropna(
    subset=["Price Date", "Modal_Price"] + GROUP_COLUMNS
)

df = df[df["Modal_Price"] > 0].copy()

# Keep only commodities supported by the model
df = df[
    df["Commodity"].isin(SUPPORTED_COMMODITIES)
].copy()

# Exclude the five suspicious records used in model cleaning
anomaly = (
    df["STATE"].astype(str).str.strip().str.lower().eq("bihar")
    & df["District Name"].astype(str).str.strip().str.lower().eq("jehanabad")
    & df["Commodity"].astype(str).str.strip().str.lower().eq("onion")
    & df["Variety"].astype(str).str.strip().str.lower().eq("white")
)

df = df[~anomaly].copy()

df = df.sort_values("Price Date").reset_index(drop=True)

print("Dataset loaded:", len(df), "records")
print("Supported commodities:", SUPPORTED_COMMODITIES)
print("Minimum history required:", MIN_HISTORY)

# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(title="KrishiVaani Price Prediction API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class PredictionRequest(BaseModel):
    state: str
    district: str
    market: str
    commodity: str
    variety: str
    grade: str


# --------------------------------------------------
# HELPER: GET HISTORICAL RECORDS
# --------------------------------------------------

def get_history(request):
    mask = (
        (df["STATE"] == request.state)
        & (df["District Name"] == request.district)
        & (df["Market Name"] == request.market)
        & (df["Commodity"] == request.commodity)
        & (df["Variety"] == request.variety)
        & (df["Grade"] == request.grade)
    )

    history = df.loc[mask].sort_values("Price Date").copy()

    return history


# --------------------------------------------------
# GET MARKET OPTIONS
# --------------------------------------------------

@app.get("/api/prediction/options")
def get_options(commodity: str):

    if commodity not in SUPPORTED_COMMODITIES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported commodity"
        )

    crop_data = df[df["Commodity"] == commodity]

    combinations = (
        crop_data.groupby(GROUP_COLUMNS, dropna=False)
        .size()
        .reset_index(name="observations")
    )

    combinations = combinations[
        combinations["observations"] >= MIN_HISTORY
    ]

    combinations = combinations.sort_values(
        ["STATE", "District Name", "Market Name"]
    )

    records = combinations[
        ["STATE", "District Name", "Market Name", "Variety", "Grade"]
    ].to_dict(orient="records")

    return {
        "matching_market_combinations": records
    }


# --------------------------------------------------
# PRICE PREDICTION
# --------------------------------------------------

@app.post("/api/prediction/predict")
def predict_price(request: PredictionRequest):

    if request.commodity not in SUPPORTED_COMMODITIES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported commodity"
        )

    history = get_history(request)

    if len(history) < MIN_HISTORY:
        raise HTTPException(
            status_code=400,
            detail=f"At least {MIN_HISTORY} historical observations are required."
        )

    prices = history["Modal_Price"].astype(float).to_numpy()

    # Historical features
    lag_1 = prices[-1]
    lag_7 = prices[-7]
    lag_30 = prices[-30]

    rolling_mean_7 = np.mean(prices[-7:])
    rolling_mean_30 = np.mean(prices[-30:])

    # Prediction date
    prediction_date = pd.Timestamp(date.today())

    # Prepare one input record
    input_data = {
        "STATE": request.state,
        "District Name": request.district,
        "Market Name": request.market,
        "Commodity": request.commodity,
        "Variety": request.variety,
        "Grade": request.grade,
        "Month": prediction_date.month,
        "DayOfWeek": prediction_date.dayofweek,
        "Year": prediction_date.year,
        "Lag_1": lag_1,
        "Lag_7": lag_7,
        "Lag_30": lag_30,
        "Rolling_Mean_7": rolling_mean_7,
        "Rolling_Mean_30": rolling_mean_30
    }

    input_df = pd.DataFrame(
        [input_data],
        columns=CATEGORICAL_COLUMNS + NUMERIC_COLUMNS
    )

    # Encode categorical features
    encoded = encoder.transform(
        input_df[CATEGORICAL_COLUMNS]
    )

    # Add numerical features in the trained order
    numeric = csr_matrix(
        input_df[NUMERIC_COLUMNS].astype(float).to_numpy()
    )

    features = hstack(
        [encoded, numeric],
        format="csr"
    )

    # Predict price change
    predicted_change = float(
        model.predict(features)[0]
    )

    # Calculate predicted modal price
    predicted_price = lag_1 + predicted_change

    return {
        "predicted_modal_price": round(float(predicted_price), 2),
        "previous_modal_price": round(float(lag_1), 2),
        "predicted_price_change": round(float(predicted_change), 2),
        "historical_observations_used": int(len(history)),
        "target_date": prediction_date.strftime("%Y-%m-%d")
    }


# --------------------------------------------------
# ROOT ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "KrishiVaani Price Prediction API is running"
    }
