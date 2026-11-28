-- ProjectPulse AI - Local MySQL 8.0 Database & User Initialization Script
-- Replace <REPLACE_WITH_LOCAL_DB_PASSWORD> with the password configured in your local .env (MYSQL_PASSWORD),
-- then execute using a privileged MySQL administrator account (e.g., mysql -u root -p < scripts/init_local_db.sql).

CREATE DATABASE IF NOT EXISTS projectpulse_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'projectpulse'@'localhost' IDENTIFIED BY '<REPLACE_WITH_LOCAL_DB_PASSWORD>';
CREATE USER IF NOT EXISTS 'projectpulse'@'127.0.0.1' IDENTIFIED BY '<REPLACE_WITH_LOCAL_DB_PASSWORD>';

GRANT ALL PRIVILEGES ON projectpulse_ai.* TO 'projectpulse'@'localhost';
GRANT ALL PRIVILEGES ON projectpulse_ai.* TO 'projectpulse'@'127.0.0.1';

FLUSH PRIVILEGES;
