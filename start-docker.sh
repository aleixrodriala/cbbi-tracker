#!/bin/bash
# Quick start script for Docker deployment

echo "================================"
echo "BTC Tracker - Docker Quick Start"
echo "================================"
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed!"
    echo "Please install Docker from https://docs.docker.com/get-docker/"
    exit 1
fi

# Check if docker-compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed!"
    echo "Please install Docker Compose from https://docs.docker.com/compose/install/"
    exit 1
fi

echo "✅ Docker and Docker Compose found"
echo ""

# Check if config.yaml exists
if [ ! -f config.yaml ]; then
    echo "⚠️  config.yaml not found. Creating from template..."
    cp config.example.yaml config.yaml
    echo ""
    echo "📝 IMPORTANT: Edit config.yaml and add your Telegram credentials!"
    echo "   1. Get bot token from @BotFather on Telegram"
    echo "   2. Get chat ID from @userinfobot"
    echo "   3. Edit config.yaml with these values"
    echo ""
    read -p "Press Enter after editing config.yaml..."
fi

# Create data directory
if [ ! -d data ]; then
    echo "📁 Creating data directory..."
    mkdir -p data
fi

echo ""
echo "🐳 Starting Docker container..."
docker-compose up -d

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ Container started successfully!"
    echo ""
    echo "📊 View logs:"
    echo "   docker-compose logs -f"
    echo ""
    echo "📈 Check status:"
    echo "   docker-compose ps"
    echo ""
    echo "🛑 Stop tracker:"
    echo "   docker-compose down"
    echo ""
    echo "The tracker is now running in the background! 🚀"
else
    echo ""
    echo "❌ Failed to start container"
    echo "Check logs with: docker-compose logs"
fi

