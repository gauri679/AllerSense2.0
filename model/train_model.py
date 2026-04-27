import pickle
import random
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split


FEATURE_NAMES = ["air_quality", "humidity", "temperature", "dust"]
MODEL_PATH = Path(__file__).resolve().parent / "allergy_risk_model.pkl"


def determine_risk_label(air_quality, humidity, temperature, dust):
    score = 0

    if air_quality >= 180:
        score += 3
    elif air_quality >= 110:
        score += 2
    elif air_quality >= 70:
        score += 1

    if dust >= 180:
        score += 3
    elif dust >= 110:
        score += 2
    elif dust >= 60:
        score += 1

    if humidity >= 78 or humidity <= 30:
        score += 2
    elif humidity >= 68 or humidity <= 38:
        score += 1

    if temperature >= 35 or temperature <= 14:
        score += 2
    elif temperature >= 31 or temperature <= 18:
        score += 1

    if score >= 7:
        return "High"
    if score >= 4:
        return "Moderate"
    return "Low"


def build_synthetic_dataset(size=900, seed=42):
    generator = random.Random(seed)
    rows = []

    for _ in range(size):
        air_quality = round(generator.uniform(20, 260), 2)
        humidity = round(generator.uniform(20, 90), 2)
        temperature = round(generator.uniform(12, 40), 2)
        dust = round(generator.uniform(10, 220), 2)

        risk_label = determine_risk_label(
            air_quality=air_quality,
            humidity=humidity,
            temperature=temperature,
            dust=dust,
        )

        rows.append(
            {
                "air_quality": air_quality,
                "humidity": humidity,
                "temperature": temperature,
                "dust": dust,
                "risk_label": risk_label,
            }
        )

    return pd.DataFrame(rows)


def train_and_save_model():
    dataset = build_synthetic_dataset()
    features = dataset[FEATURE_NAMES]
    target = dataset["risk_label"]

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        target,
        test_size=0.2,
        random_state=42,
        stratify=target,
    )

    model = RandomForestClassifier(
        n_estimators=120,
        max_depth=8,
        random_state=42,
    )
    model.fit(x_train, y_train)

    predictions = model.predict(x_test)
    report = classification_report(y_test, predictions)

    with MODEL_PATH.open("wb") as model_file:
        pickle.dump(
            {
                "model": model,
                "feature_names": FEATURE_NAMES,
                "labels": ["Low", "Moderate", "High"],
            },
            model_file,
        )

    print(f"Saved trained model to {MODEL_PATH}")
    print("Synthetic dataset rows:", len(dataset))
    print(report)


if __name__ == "__main__":
    train_and_save_model()
