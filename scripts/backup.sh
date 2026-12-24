#!/bin/bash
# ============================================
# ResellingAgent - Backup Script
# ============================================

set -e

BACKUP_DIR="./backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

echo "💾 Creating database backup..."

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup PostgreSQL
docker-compose exec -T postgres pg_dump -U reselling reselling_agent | gzip > $BACKUP_DIR/db_$TIMESTAMP.sql.gz

echo "✅ Backup created: $BACKUP_DIR/db_$TIMESTAMP.sql.gz"

# Keep only last 7 days of backups
find $BACKUP_DIR -name "db_*.sql.gz" -mtime +7 -delete

echo "🗑️  Old backups cleaned (keeping last 7 days)"
echo ""
echo "📦 Backup size: $(du -h $BACKUP_DIR/db_$TIMESTAMP.sql.gz | cut -f1)"
