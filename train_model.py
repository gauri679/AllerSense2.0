import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import joblib

# -----------------------------
# 1. CREATE DATASET
# -----------------------------
data = []

for _ in range(3000):
    pm25 = np.random.randint(10, 300)
    gas = np.random.randint(50, 300)
    humidity = np.random.randint(20, 90)
    temp = np.random.randint(15, 40)

    # Labels (still simulated but explainable scientifically)
    pollen = 2 if temp > 28 and humidity < 65 else 1 if temp > 22 else 0
    smoke = 2 if pm25 > 180 else 1 if pm25 > 100 else 0
    chemical = 2 if gas > 200 and humidity < 50 else 1 if gas > 120 else 0

    data.append([pm25, gas, humidity, temp, pollen, smoke, chemical])

df = pd.DataFrame(data, columns=[
    "pm25", "gas", "humidity", "temp",
    "pollen", "smoke", "chemical"
])

# -----------------------------
# 2. FEATURES & LABELS
# -----------------------------
X = df[["pm25", "gas", "humidity", "temp"]]

y = df[["pollen", "smoke", "chemical"]]

# -----------------------------
# 3. TRAIN TEST SPLIT
# -----------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# -----------------------------
# 4. MODEL (MULTI OUTPUT)
# -----------------------------
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# -----------------------------
# 5. ACCURACY CHECK
# -----------------------------
pred = model.predict(X_test)

print("Model Accuracy:")
print("Pollen:", accuracy_score(y_test["pollen"], pred[:,0]))
print("Smoke:", accuracy_score(y_test["smoke"], pred[:,1]))
print("Chemical:", accuracy_score(y_test["chemical"], pred[:,2]))

# -----------------------------
# 6. SAVE MODEL
# -----------------------------
joblib.dump(model, "allersense_ml_model.pkl")

print("Model trained and saved successfully!")