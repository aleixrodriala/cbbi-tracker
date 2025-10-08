@echo off
REM Quick start script for Docker deployment (Windows)

echo ================================
echo BTC Tracker - Docker Quick Start
echo ================================
echo.

REM Check if Docker is running
docker ps >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker is not running or not installed
    echo Please start Docker Desktop or install Docker
    pause
    exit /b 1
)

echo OK Docker is running
echo.

REM Check if config.yaml exists
if not exist config.yaml (
    echo WARNING config.yaml not found. Creating from template...
    copy config.example.yaml config.yaml
    echo.
    echo IMPORTANT: Edit config.yaml and add your Telegram credentials!
    echo    1. Get bot token from @BotFather on Telegram
    echo    2. Get chat ID from @userinfobot
    echo    3. Edit config.yaml with these values
    echo.
    pause
)

REM Create data directory
if not exist data (
    echo Creating data directory...
    mkdir data
)

echo.
echo Starting Docker container...
docker-compose up -d

if errorlevel 1 (
    echo.
    echo ERROR: Failed to start container
    echo Check logs with: docker-compose logs
    pause
    exit /b 1
)

echo.
echo OK Container started successfully!
echo.
echo View logs:
echo    docker-compose logs -f
echo.
echo Check status:
echo    docker-compose ps
echo.
echo Stop tracker:
echo    docker-compose down
echo.
echo The tracker is now running in the background!
pause

