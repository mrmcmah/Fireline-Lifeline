## Software Stack

## OpenTAK config
Container Management
# Start all services in the background
docker compose up -d

# Stop all services
docker compose down

# View real-time logs
docker compose logs -f opentakserver

# Restart only OpenTAKServer
docker compose restart opentakserver
Updating to the Latest Version
# Pull updated images and restart
docker compose pull
docker compose up -d --force-recreate