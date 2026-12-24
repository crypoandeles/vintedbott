#!/bin/bash
# ============================================
# ResellingAgent - Setup Script
# ============================================

set -e

echo "🚀 ResellingAgent - Setup Script"
echo "=================================="
echo ""

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first."
    echo "   https://docs.docker.com/get-docker/"
    exit 1
fi

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose not found. Please install Docker Compose first."
    echo "   https://docs.docker.com/compose/install/"
    exit 1
fi

echo "✅ Docker and Docker Compose found"
echo ""

# Create .env file if not exists
if [ ! -f backend/.env ]; then
    echo "📝 Creating backend/.env from template..."
    cp backend/.env.example backend/.env
    echo "✅ backend/.env created"
    echo ""
    echo "⚠️  IMPORTANT: Edit backend/.env with your credentials:"
    echo "   - GEMINI_API_KEY"
    echo "   - TELEGRAM_BOT_TOKEN"
    echo "   - TELEGRAM_CHAT_ID"
    echo "   - VINTED_ACCOUNTS"
    echo "   - WALLAPOP_ACCOUNTS"
    echo ""
    read -p "Press Enter after editing .env file..."
else
    echo "✅ backend/.env already exists"
fi

echo ""
echo "🐳 Building and starting containers..."
docker-compose up -d --build

echo ""
echo "✅ Setup complete!"
echo ""
echo "📊 Access points:"
echo "   - Dashboard: http://localhost:3000"
echo "   - API: http://localhost:8000"
echo "   - API Docs: http://localhost:8000/docs"
echo ""
echo "📝 Useful commands:"
echo "   - View logs: docker-compose logs -f"
echo "   - Stop: docker-compose down"
echo "   - Restart: docker-compose restart"
echo ""
echo "🎉 Happy flipping!"
