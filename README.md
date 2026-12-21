# ShopStack + ShipIt

[![Tests](https://github.com/mahadsheikh644-ui/shopstack/actions/workflows/ci.yml/badge.svg)](https://github.com/mahadsheikh644-ui/shopstack/actions/workflows/ci.yml)

**ShopStack** is a REST API for a small shop: products, stock, orders and invoices.
**ShipIt** is everything needed to run it properly: automated tests, one-command deployment,
automatic rollback, monitoring and alerts.

![Grafana dashboard](docs/dashboard.png)

*The dashboard during a local run with generated test traffic.*

## How it fits together

```
push to main -> GitHub Actions: test -> start full stack -> check Terraform -> deploy to AWS

visitor -> Nginx -> API (FastAPI) -> PostgreSQL
                     ^
                     Prometheus (collects numbers, checks alerts) -> Grafana (dashboard)
```

| Part | Where |
|---|---|
| API | `app/`, with database migrations in `migrations/` |
| Containers | `Dockerfile`, `compose.yml` |
| Nginx, Prometheus, Grafana settings | `deploy/` |
| AWS server, network and permissions | `infra/` (Terraform) |
| CI/CD pipeline | `.github/workflows/ci.yml` |
| Deployment and rollback | `scripts/deploy.sh`, `scripts/release.sh` |

## Run it

You need Docker with Compose, and Python 3. On Windows with Docker inside WSL, run these in the
Ubuntu terminal and keep it open: WSL shuts down, and stops the containers, when it is idle.

```bash
python3 scripts/init_env.py        # creates .env with random passwords
docker compose up -d --build --wait
docker compose exec api python -m app.create_admin you@example.com
```

| Page | Address | Login |
|---|---|---|
| API documentation | http://localhost:8080/docs | the admin you created |
| Grafana | http://localhost:3000/d/shopstack | `admin`, with `GRAFANA_PASSWORD` from `.env` |
| Prometheus | http://localhost:9090/alerts | none (only opens on this computer) |

Stop it with `docker compose down`. Adding `-v` also **deletes all data**.

**Dashboard empty?** Check the computer's clock. If WSL and Windows disagree about the time,
Prometheus rejects measurements. On Windows: Settings > Time & language > Sync now.

## Test it

```bash
pip install -r requirements-dev.txt
pytest
```

This uses a temporary SQLite database. Set `TEST_DATABASE_URL` to an **empty** PostgreSQL database to
also run the test that 25 simultaneous orders can't oversell 10 items. The tests delete all rows in
that database. CI always uses PostgreSQL.

`scripts/smoke.py` checks a running test stack from login to invoice to monitoring. It adds test
data, so don't run it against a real shop.

## Deploy to AWS

**This creates resources that cost money** until you run `terraform destroy`.

1. Copy `infra/terraform.tfvars.example` to `infra/terraform.tfvars` and fill it in.
2. With AWS credentials set up, run `terraform init` and `terraform apply` inside `infra/`.
3. In GitHub, create an environment named `production` and allow only the `main` branch to use it.
4. Add the Terraform outputs `AWS_REGION`, `AWS_ROLE_ARN`, `ECR_REPOSITORY` and `INSTANCE_ID` as
   repository **variables**.
5. Push to `main`. If the new version doesn't become healthy, the server goes back to the old one.

Create the admin by connecting with `aws ssm start-session --target INSTANCE_ID`, then running
`cd /opt/shopstack && sudo docker compose exec api python -m app.create_admin you@example.com`.

If signing in to AWS fails with "not authorized", compare the subject in the error with
`github_subject` in `infra/variables.tf`.

## Design choices

- **No stored AWS keys.** GitHub signs in with short-lived tokens, and the server has no SSH port.
- **No passwords in Terraform or GitHub.** The server creates its own on first start.
- **Stock can't go negative.** It is checked and reduced in one database statement.
- **Metrics stay private.** Nginx blocks `/metrics`, and limits login attempts.

## Before using it for a real business

- **Add HTTPS.** It needs a domain name. Until then passwords travel unencrypted, so keep
  `allowed_cidrs` limited to your own address.
- **Add database backups.** The database lives on the one server.
- **Connect alerts to email or Telegram.** They currently show only in Prometheus and Grafana.
- **Write migrations that the previous version can live with.** Rollback restores the app, not the
  database structure.
- **Keep the Terraform state file safe**, or move it to S3. It is stored on your computer.

## Need something like this?

I can build a backend like this for a shop or small business. If you already have an app, I can add
tests, automatic deployment and a dashboard that shows when something breaks.
