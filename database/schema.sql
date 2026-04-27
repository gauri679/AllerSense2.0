CREATE DATABASE IF NOT EXISTS allersense_db;
USE allersense_db;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sensor_readings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    pollen FLOAT NOT NULL DEFAULT 0,
    dust FLOAT NOT NULL DEFAULT 0,
    air_quality FLOAT NOT NULL DEFAULT 0,
    mold_spores FLOAT NOT NULL DEFAULT 0,
    humidity FLOAT NOT NULL DEFAULT 0,
    temperature FLOAT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE user_allergy_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    allergens TEXT NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'Medium',
    air_quality_sensitive TINYINT(1) NOT NULL DEFAULT 0,
    profile_completed TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reading_id INT NOT NULL,
    alert_level VARCHAR(20) NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (reading_id) REFERENCES sensor_readings(id)
);

CREATE TABLE environment_api_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    source VARCHAR(80) NOT NULL DEFAULT 'demo-fallback',
    fetch_reason VARCHAR(40) NOT NULL DEFAULT 'manual',
    air_quality FLOAT NOT NULL DEFAULT 0,
    dust FLOAT NOT NULL DEFAULT 0,
    humidity FLOAT NOT NULL DEFAULT 0,
    temperature FLOAT NOT NULL DEFAULT 0,
    pollen FLOAT NOT NULL DEFAULT 0,
    mold_spores FLOAT NOT NULL DEFAULT 0,
    risk_score FLOAT NOT NULL DEFAULT 0,
    risk_label VARCHAR(20) NOT NULL DEFAULT 'Low',
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
