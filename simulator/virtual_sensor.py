import argparse
import random
import time

import requests


def clamp(value, minimum, maximum):
    return max(minimum, min(value, maximum))


def build_sensor_payload(user_id):
    allergy_wave = random.random()

    pollen = clamp(random.gauss(42, 18) + (18 if allergy_wave > 0.82 else 0), 8, 95)
    dust = clamp(random.gauss(26, 10) + (12 if allergy_wave > 0.82 else 0), 5, 75)
    humidity = clamp(random.gauss(58, 12), 30, 90)
    temperature = clamp(random.gauss(27, 3), 18, 38)

    irritation_level = (pollen / 100) + (dust / 100)
    heart_rate = clamp(random.gauss(76, 8) + (irritation_level * 18), 58, 125)
    respiratory_rate = clamp(random.gauss(17, 2) + (irritation_level * 5), 11, 32)
    skin_conductance = clamp(random.gauss(4.5, 1.1) + (irritation_level * 2.2), 1.5, 9.5)

    return {
        "user_id": user_id,
        "pollen": round(pollen, 2),
        "dust": round(dust, 2),
        "humidity": round(humidity, 2),
        "temperature": round(temperature, 2),
        "heart_rate": round(heart_rate, 2),
        "respiratory_rate": round(respiratory_rate, 2),
        "skin_conductance": round(skin_conductance, 2),
    }


def send_reading(endpoint, payload):
    response = requests.post(endpoint, json=payload, timeout=10)
    response.raise_for_status()
    return response.json()


def run_simulator(endpoint, user_id):
    print(f"Sending virtual sensor data to {endpoint} for user_id={user_id}")
    print("Press Ctrl+C to stop the simulator.")

    while True:
        payload = build_sensor_payload(user_id)

        try:
            result = send_reading(endpoint, payload)
            print(
                "Saved reading:",
                payload,
                "| prediction:",
                result["prediction"]["risk_label"],
                f"({result['prediction']['risk_score']})",
            )
        except requests.RequestException as error:
            print(f"Failed to send reading: {error}")

        time.sleep(random.randint(5, 10))


def parse_args():
    parser = argparse.ArgumentParser(description="AllerSense virtual IoT sensor simulator")
    parser.add_argument(
        "--endpoint",
        default="http://127.0.0.1:5000/api/sensor-data",
        help="Flask API endpoint that receives sensor readings.",
    )
    parser.add_argument(
        "--user-id",
        type=int,
        required=True,
        help="User ID that should own the generated readings.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_simulator(args.endpoint, args.user_id)
