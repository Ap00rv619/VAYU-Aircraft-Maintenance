
#!/bin/bash

# Stop execution if a command fails.
set -e

# Get the project directory.
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Define backup and log directories.
BACKUP_DIR="$PROJECT_DIR/backups"
LOG_DIR="$PROJECT_DIR/logs"

# PostgreSQL database details.
DB_NAME="aircraft_maintenance_db"
DB_USER="apoorvmalik"

# Generate a date and time for the backup filename.
TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")

# Define backup file and log file paths.
BACKUP_FILE="$BACKUP_DIR/${DB_NAME}_${TIMESTAMP}.dump"
LOG_FILE="$LOG_DIR/database_backup.log"

# Create directories if they do not exist.
mkdir -p "$BACKUP_DIR"
mkdir -p "$LOG_DIR"

# Generate the PostgreSQL backup.
if pg_dump -U "$DB_USER" -d "$DB_NAME" -F c -f "$BACKUP_FILE"; then

    echo "[$(date)] Backup successful: $BACKUP_FILE" >> "$LOG_FILE"
    echo "Database backup completed successfully."

else

    rm -f "$BACKUP_FILE"
    echo "[$(date)] Backup failed for database: $DB_NAME" >> "$LOG_FILE"
    echo "Database backup failed."
    exit 1

fi
