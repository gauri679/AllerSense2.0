USE allersense_db;

INSERT INTO users (full_name, email, password)
VALUES
('Admin User', 'admin@allersense.com', 'hashed-password'),
('Demo User', 'user@allersense.com', 'hashed-password');

INSERT INTO sensor_readings (user_id, pollen, dust, air_quality, mold_spores, humidity, temperature)
VALUES
(2, 44, 120, 62, 34, 55, 26),
(2, 68, 220, 145, 92, 71, 29);
