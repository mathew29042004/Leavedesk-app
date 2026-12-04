#!/bin/sh
# Makes a .env with new random passwords for the live server. Never overwrites one.
# Usage, from the project folder: sh deploy/make-env.sh 203.0.113.7.sslip.io
set -e
domain="$1"
if [ -z "$domain" ]; then
  echo "usage: sh deploy/make-env.sh <domain>" >&2
  exit 1
fi
if [ -e .env ]; then
  echo ".env already exists, nothing changed" >&2
  exit 1
fi
random() {
  # letters and digits only: the passwords are part of a database URL
  LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$1"
}
umask 077
cat >.env <<END
POSTGRES_PASSWORD=$(random 32)
MIGRATOR_PASSWORD=$(random 32)
APP_PASSWORD=$(random 32)
LEAVEDESK_ENVIRONMENT=demo
LEAVEDESK_JWT_SECRET=$(random 64)
LEAVEDESK_DEMO_PASSWORD=$(random 12)
LEAVEDESK_DOMAIN=$domain
END
echo "made .env for $domain"
echo "the demo password is in .env (LEAVEDESK_DEMO_PASSWORD)"
