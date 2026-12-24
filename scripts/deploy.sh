#!/bin/bash
# ============================================
# ResellingAgent - Deploy Script
# ============================================

set -e

echo "🚀 Deploying ResellingAgent..."
echo ""

# Pull latest changes (if using git)
if [ -d .git ]; then
    echo "📥 Pulling latest changes..."
    git pull origin main
fi

# Rebuild and restart
echo "🐳 Rebuilding containers..."
docker-compose down
docker-compose up -d --build

echo ""
echo "✅ Deployment complete!"
echo ""
echo "📊 System status:"
docker-compose ps
echo ""
echo "📝 Recent logs:"
docker-compose logs --tail=20 backend
