# Put BizLedger on the internet

Nothing has been deployed. These are the files and steps for when you have chosen
where to host it. For use on one computer you do not need this page.

## What you need

- A Linux server with 2 GB of memory or more, such as a small virtual server from
  any provider, with [Docker Engine](https://docs.docker.com/engine/install/) and
  Docker Compose 2.24.4 or later.
- A domain name, or a name under one you own, such as `billing.your-domain.com`.
  Its DNS `A` record must point to the server's IPv4 address. Leave out an `AAAA`
  (IPv6) record, because Docker can then hide the visitor's real address.
- Ports 80 and 443 open in the provider's firewall, and port 22 for your own access.

## How it fits together

```
Browser --https--> proxy (Caddy) --> frontend (nginx) --> backend --> db
                                                          worker  --> db
                                                          backup  --> db
```

`docker-compose.production.yml` is added to `docker-compose.yml`. It

- adds Caddy, which gets a free certificate for your domain, renews it, and sends
  `http` visitors to `https`;
- publishes only ports 80 and 443. The database and the API cannot be reached from outside;
- sets `ENVIRONMENT=production` and the `https` address, so the sign-in cookie
  travels over HTTPS only and the API documentation is hidden;
- runs the application without root rights and with a read-only file system, and
  keeps log files from filling the disk.

## First installation

Copy the zip to the server, or clone the repository. Then, in the `BizLedger` folder
on the server:

**1. Create `.env`.** Replace the domain in the first line.

```bash
DOMAIN=billing.your-domain.com
sed -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 32)/" \
    -e "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" \
    -e "s/^ENCRYPTION_KEY=.*/ENCRYPTION_KEY=$(openssl rand -hex 32)/" \
    -e "s/^# COMPOSE_/COMPOSE_/" \
    -e "s/^# DOMAIN=.*/DOMAIN=$DOMAIN/" .env.example > .env
chmod 600 .env
sudo chown 1000 storage
```

**2. Start it and create your account.**

```bash
docker compose up --build -d --wait
docker compose exec backend python -m app.cli create-super-admin
```

The Register page opens only after this, because otherwise a stranger could become the
owner. From then on, anyone who can open the address can register. They see no company
until an administrator adds them.

**3. Check it.** Open `https://` and your domain. The browser should show a normal
padlock. `docker compose ps` should list every service as running, with `backend`,
`db` and `backup` healthy. If there is no certificate, `docker compose logs proxy`
says why. Usually the DNS record or port 80 is not ready.

**4. Keep a copy of `.env`** in a password manager, and arrange that backups are
copied off the server. See [backups](backups.md).

**5. Set up email** for password links with the `SMTP_` lines in `.env`, then
`docker compose up -d --wait`. Without it, administrators see the links themselves.

## Move your data from your own computer

Make a backup on the computer, copy it to the server's `backups` folder, and
restore it there. Use the computer's `ENCRYPTION_KEY` in the server's `.env`, or
enter the mailbox passwords again. The steps are in [backups](backups.md).

## Install a new version

```bash
docker compose exec backup sh /backup.sh now
```

Replace the program files with the new version (`git pull`, or unpack the new zip
over the folder). `.env`, `storage` and `backups` are not part of either. Then:

```bash
docker compose build --pull
docker compose pull db backup proxy
docker compose up -d --wait
```

Run the last three commands every month as well, to get security updates for
PostgreSQL, nginx, Caddy and Python.

## Settings worth knowing

| In `.env` | Meaning |
| --- | --- |
| `DOMAIN` | The address, without `https://` |
| `ALLOW_PRIVATE_MAIL_SERVERS` | `true` only if a company's mail server is on the server's own network |
| `BACKUP_KEEP_DAYS` | How long daily backups are kept |

`deploy/Caddyfile` tells browsers to use only HTTPS for this address for a year.
Remove that line before the first start if you may go back to plain HTTP.

## What was tested

Tested in a Linux container with a certificate from Caddy's own local authority:
the redirect to HTTPS, TLS 1.2 and 1.3 only, secure cookies, the browser
protections, request limits, that a visitor cannot fake their address, every page
in Chrome, and creating a cash memo, its PDF and a payment.

Not tested, because it needs a real server and domain: getting a public
certificate from Let's Encrypt and renewing it.
