import pickle
from pathlib import Path

import pandas as pd


MODEL_PATH = Path(__file__).resolve().parent / "allergy_risk_model.pkl"


def predict_risk(sensor_data):
    with MODEL_PATH.open("rb") as model_file:
        saved_payload = pickle.load(model_file)

    model = saved_payload["model"]
    feature_names = saved_payload["feature_names"]
    feature_row = pd.DataFrame(
        [
            {
                "air_quality": float(sensor_data.get("air_quality", 0)),
                "humidity": float(sensor_data.get("humidity", 0)),
                "temperature": float(sensor_data.get("temperature", 0)),
                "dust": float(sensor_data.get("dust", 0)),
            }
        ]
    )[feature_names]

    return model.predict(feature_row)[0]
