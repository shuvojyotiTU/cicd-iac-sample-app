# cicd-iac-sample-app

A small Python API with a complete, production-style delivery path: **tests → lint → image build → vulnerability scan →
registry → Terraform deploy with approval**. The app is simple on purpose. The point is the pipeline around it.

## Pipeline

```mermaid
flowchart LR
  pr[Pull request] --> test[ruff, pytest 90% coverage, pip-audit]
  pr --> tf[terraform fmt, validate]
  test --> img[Build image]
  img --> scan[Trivy: fail on HIGH/CRITICAL]
  scan -->|main / tag| ghcr[(ghcr.io)]
  ghcr -->|manual deploy, OIDC| dev[Dev]
  dev -->|reviewer approval| prod[Prod]
```

## What it shows

* **CI on every pull request:** lint and format (`ruff`), unit tests with a coverage gate, dependency audit, Terraform validation.
* **Secure image:** multi-stage build, non-root user (uid 10001), no cache layers in the final image, health check, pinned base major version.
* **Supply chain:** image scan blocks the pipeline on fixed HIGH/CRITICAL findings. Images are tagged by commit (`sha-...`) so a deploy is traceable.
* **Infrastructure as code:** Azure Container Apps (environment, Log Analytics, app) in `terraform/`. `latest` is rejected by a validation rule.
* **Deploy without stored credentials:** GitHub OIDC to Azure (`deploy.yml`). Prod uses a GitHub Environment with required reviewers.
* **Observability built in:** `/healthz`, `/readyz`, `/metrics` (Prometheus), request IDs, security headers.

## Run it

```bash
make install
make lint
make test        # 12 tests, 100% coverage
make run         # http://localhost:8080
curl -s localhost:8080/healthz
curl -s -X POST localhost:8080/api/items -H 'content-type: application/json' -d '{"name":"demo"}'
```

## One-time setup for deploy

1. Create an Entra app registration with a federated credential for this repo and the `dev` / `prod` environments.
2. Give it `Contributor` on the target subscription (or a narrower scope).
3. Add repository variables: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `TF_RG`, `TF_STORAGE`, `TF_CONTAINER`.
4. In *Settings → Environments → prod*, add required reviewers.

## Design decisions

* **One worker, four threads.** The demo stores items in memory. With several processes each worker would hold its own copy
  and responses would differ. A real service would use a database, and then the worker count can go up.
* **Metrics registry per app.** Avoids "duplicate metric" errors in tests and keeps tests independent.
* **Route label from the URL rule**, not the raw path. Using the raw path would create a new time series per item id (a cardinality problem).
* **Deploy is manual and takes an image tag.** What is deployed is exactly what CI built and scanned.

## Status

Unit tests (12) pass locally with 100% coverage, and the app was started with gunicorn and called with `curl`.
The Dockerfile, the GitHub Actions workflows and the Terraform were checked for syntax and formatting only. They were not run
(no Docker daemon, no Azure account and no provider registry access were available where this was built). CI validates Terraform on first push.
