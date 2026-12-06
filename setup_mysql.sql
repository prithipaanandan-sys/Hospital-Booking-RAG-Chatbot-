-- Run once in MySQL Workbench (or: mysql -u root -p < setup_mysql.sql)
-- Then use the same user / password in your .env file.

CREATE DATABASE IF NOT EXISTS hospital_booking CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'hbuser'@'localhost'  IDENTIFIED BY 'ChangeThisPassword123';
CREATE USER IF NOT EXISTS 'hbuser'@'127.0.0.1' IDENTIFIED BY 'ChangeThisPassword123';
ALTER USER 'hbuser'@'localhost'  IDENTIFIED BY 'ChangeThisPassword123';
ALTER USER 'hbuser'@'127.0.0.1' IDENTIFIED BY 'ChangeThisPassword123';

GRANT ALL PRIVILEGES ON hospital_booking.* TO 'hbuser'@'localhost';
GRANT ALL PRIVILEGES ON hospital_booking.* TO 'hbuser'@'127.0.0.1';
FLUSH PRIVILEGES;
