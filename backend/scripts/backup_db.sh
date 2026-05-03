#!/bin/bash

# Database Backup Script for FraudSense_ZM
# Usage: Run via cron or manually

# Configuration
BACKUP_DIR="/app/backups"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/fraudsense_db_${TIMESTAMP}.sql.gz"
RETENTION_DAYS=7

# Ensure backup directory exists
mkdir -p "${BACKUP_DIR}"

echo "Starting database backup at ${TIMESTAMP}..."

# Execute pg_dump
# We use pg_isready to wait for DB if needed
pg_dump "${DATABASE_URL}" | gzip > "${BACKUP_FILE}"

if [ $? -eq 0 ]; then
    echo "Backup successful: ${BACKUP_FILE}"
else
    echo "Backup failed!"
    exit 1
fi

# Retention policy: Remove backups older than X days
echo "Applying retention policy (older than ${RETENTION_DAYS} days)..."
find "${BACKUP_DIR}" -name "fraudsense_db_*.sql.gz" -mtime +${RETENTION_DAYS} -exec rm {} \;

echo "Cleanup complete."
