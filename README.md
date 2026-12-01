![Truth Be Told UI preview](ui-preview.jpg)

# Truth Be Told — [Live App](https://feedback-tbt.vercel.app)

Anonymous, constructive feedback for creators. Submitters send one message; the product classifies feedback before delivery, rewrites harsh criticism into constructive ones.

## Architecture & Engineering Highlights

- **Go API (`backend/`):** `chi` + GORM service on GCP Cloud Run (`asia-southeast1`) with split `/healthz` (zero-dependency liveness) vs. `/readyz` (DB readiness), Google OAuth session auth.
- **LLM Classifier & 100-Row Eval Harness (`evaluation/`):** Custom eval harness to test structured output and performance against prompt injection used with a 100 row golden dataset that was human labeled.
- **Frontend(`frontend/`):** Next.js campaign inbox, client-side Canvas/IndexedDB share-card & QR generator, and anonymous submission flow.
- **Multi-Cloud Terraform (`deploy/terraform/`):** Single Terraform root managing GCP Cloud Run, Artifact Registry, Secret Manager, serverless Neon PostgreSQL, and Vercel production deployments.

## Repo

| Path | What |
| --- | --- |
| [`backend/`](backend/) | Go (`chi`/GORM) HTTP API, Dockerfile |
| [`frontend/`](frontend/) | Next.js web app (campaign inbox, share-card/QR builder) |
| [`evaluation/`](evaluation/) | Prompts, 100-row golden dataset, and structured-output eval scripts |
| [`deploy/terraform/`](deploy/terraform/) | Multi-cloud Terraform configuration (GCP Cloud Run, Neon, Vercel, S3 state) |
| [`docs/MVP.md`](docs/MVP.md) | Product spec, user flows, and locked decisions |
| [`docs/FUTURE_CONSIDERATIONS.md`](docs/FUTURE_CONSIDERATIONS.md) | Deferred ideas and decision triggers |
