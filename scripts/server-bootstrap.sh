#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/club-vinodelov"

sudo apt update
sudo apt install -y git docker.io docker-compose-plugin
sudo systemctl enable docker
sudo systemctl start docker

sudo mkdir -p "$APP_DIR"
sudo chown -R "$USER":"$USER" "$APP_DIR"

if [ ! -d "$APP_DIR/.git" ]; then
  git clone "$1" "$APP_DIR"
fi

cd "$APP_DIR"
mkdir -p data

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Fill .env before first start."
fi

docker compose pull || true
docker compose up -d --build
