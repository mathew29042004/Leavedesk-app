# Put LeaveDesk online

This gives LeaveDesk a public `https://` address you can put on your resume. It runs the same
four containers as your laptop, plus Caddy in front, which gets a free HTTPS certificate from
Let's Encrypt and renews it by itself.

```
Internet ──https──▶ Caddy :443 ──▶ web (Nginx + Angular) ──/api──▶ api (FastAPI) ──▶ db (PostgreSQL)
```

Only Caddy is reachable from outside. The database, the API and Nginx have no open ports.

## What you need

| | Example | Cost |
|---|---|---|
| A small Linux server, 2 GB RAM, Ubuntu 24.04 | Hetzner CX22, DigitalOcean Basic, AWS Lightsail | about 4 to 6 USD a month |
| A name for it | `203.0.113.7.sslip.io` (free, works with any server IP), or your own domain | free |

You create the server yourself, with your own account.

## Steps

**1. Create the server.** Pick Ubuntu 24.04 and add your SSH key. In its firewall allow only
ports 22, 80 and 443. Note its public IP address, for example `203.0.113.7`.

**2. Choose the name.** Without a domain, use `203.0.113.7.sslip.io` (your IP, then `.sslip.io`).
It points to your server with no setup. With your own domain, add an `A` record pointing to the
IP and use that name.

**3. Install Docker** on the server:

```
ssh root@203.0.113.7
curl -fsSL https://get.docker.com | sh
```

**4. Get the code and make the settings.** `make-env.sh` writes a `.env` with new random
passwords, so nothing from your laptop is reused:

```
git clone https://github.com/<you>/leavedesk.git
cd leavedesk
sh deploy/make-env.sh 203.0.113.7.sslip.io
```

**5. Start it:**

```
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

The first build takes a few minutes. Then load the holidays:

```
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec api python -m leavedesk.import_holidays 2026
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec api python -m leavedesk.import_holidays 2027
```

**6. Open** `https://203.0.113.7.sslip.io`. Sign in as `divya@example.com` or `latha@example.com`
with the demo password from `.env` (`grep DEMO .env`). Swagger is at `/api/docs`.

## Day to day

Typing the two `-f` options gets long. Save them once, in the project folder on the server:

```
echo 'COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml' >> .env
```

After that a plain `docker compose ...` uses both files.

| Task | Command |
|---|---|
| Update to the newest code | `git pull && docker compose up -d --build` |
| See the logs | `docker compose logs -f api` |
| Back up the database | `docker compose exec db pg_dump -U postgres leavedesk > backup.sql` |
| Start again with fresh demo data | `docker compose down -v && docker compose up -d` |

`down -v` deletes all data, including the holidays, so load them again afterwards.

## Things to know

- `LEAVEDESK_ENVIRONMENT=demo` creates the demo people and shows Swagger. For a real company use
  `prod`: no demo people, no Swagger.
- Everyone who knows the demo password can sign in, so visitors share the demo data.
- Right after an update the site can show `502 Bad Gateway` for a few seconds while the API starts.
  If it stays, run `docker compose restart web`.
- The certificate needs ports 80 and 443 open to the internet. If the site does not load, see
  `docker compose logs caddy`.
