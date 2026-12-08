# Personal research on your server

Use a host with Docker Engine and the Compose plugin, free ports 80 and 443 and a DNS name pointing at the host. Check out the preview branch. Make a private copy of [.env.example](../.env.example) as `.env`, restrict it to the deployment operator and set these four values.

| Variable | Value |
| --- | --- |
| FINRISK_SITE | Public hostname without a scheme, or localhost for a local test |
| POSTGRES_PASSWORD | Random hex string from `openssl rand -hex 32` |
| FINRISK_ACCOUNT_SECRET | A different random string from the same command |
| FINRISK_SEC_USER_AGENT | Application name and a monitored contact address |

Do not configure a model key in Compose. The user enters their key on the analysis page. This stack uses a dedicated PostgreSQL volume and the gateway imports the same Python code as Vercel. The [enterprise workspace](WORKSPACE.md) remains a separate installation.

```sh
docker compose -f docker-compose.personal.yml up -d --build --wait
docker compose -f docker-compose.personal.yml ps
```

Caddy terminates HTTPS, routes /api/account and /api/online to the internal gateway and sends other requests to Next. For localhost, trust only the root from your own Caddy container. For public DNS, allow ACME validation. Do not publish the database or gateway port. The gateway trusts proxy headers on the isolated Compose network.

The gateway applies Django migrations under an advisory lock. Check /api/online and then create a disposable account, save the recovery code, add a watchlist entry and log back in. The CI smoke script restarts services and is for disposable stacks only. A working SEC connection and a user-supplied funded key are needed to test paid review.

## Backup and recovery

Protect the environment file independently. Store backups encrypted outside the server. Example with shell output restricted to the owner:

```sh
umask 077
docker compose -f docker-compose.personal.yml exec -T db pg_dump -U finrisk -d personal -Fc > personal.dump
docker compose -f docker-compose.personal.yml exec -T db pg_restore --list < personal.dump > personal.inventory
```

Practice restoration on an isolated host with an empty database, using the same PostgreSQL major version. Start only the database, restore and check ownership before connecting the application.

```sh
docker compose -f docker-compose.personal.yml up -d --wait db
docker compose -f docker-compose.personal.yml exec -T db pg_restore -U finrisk -d personal --exit-on-error --no-owner < personal.dump
docker compose -f docker-compose.personal.yml up -d --build --wait
```

Before an upgrade, record the Git revision, back up the database, test the target commit in staging and suspend new analyses. Rebuild with the same project name, environment and volumes. For rollback use the previous commit and a compatible schema. If migrations are incompatible, restore the pre-upgrade snapshot to a fresh instance, reconcile intervening writes and switch traffic only after verifying login and reports. Never remove the records volume during a routine upgrade.
