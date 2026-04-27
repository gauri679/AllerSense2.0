from flask import Flask, request, jsonify
import mysql.connector
from datetime import datetime

app = Flask(__name__)

# MySQL connection
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="yourpassword",
    database="allersense_db"
)

cursor = db.cursor()

@app.route('/api/sensor-data', methods=['POST'])
def receive_sensor_data():
    data = request.json

    device_id = data.get("device_id")
    temperature = data.get("temperature")
    humidity = data.get("humidity")
    pm25 = data.get("pm25")
    mq135 = data.get("mq135")
    heart_rate = data.get("heart_rate")
    spo2 = data.get("spo2")
    resp_rate = data.get("resp_rate")
    gsr = data.get("gsr")

    query = """
    INSERT INTO sensor_readings
    (device_id, temperature, humidity, pm25, mq135, heart_rate, spo2, resp_rate, gsr, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    values = (
        device_id, temperature, humidity, pm25, mq135,
        heart_rate, spo2, resp_rate, gsr, datetime.now()
    )

    cursor.execute(query, values)
    db.commit()

    return jsonify({"message": "Data received successfully"}), 200

@app.route('/api/latest-data', methods=['GET'])
def latest_data():
    cursor.execute("""
        SELECT * FROM sensor_readings
        ORDER BY created_at DESC
        LIMIT 1
    """)
    row = cursor.fetchone()

    if row:
        return jsonify({
            "id": row[0],
            "device_id": row[1],
            "temperature": row[2],
            "humidity": row[3],
            "pm25": row[4],
            "mq135": row[5],
            "heart_rate": row[6],
            "spo2": row[7],
            "resp_rate": row[8],
            "gsr": row[9],
            "created_at": str(row[10])
        })

    return jsonify({"message": "No data found"}), 404

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)