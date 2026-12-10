# Event-Driven AWS Medallion Architecture with Amazon Redshift & Snowflake

An end-to-end data engineering portfolio project implementing a cloud-based Medallion Architecture (Bronze, Silver, Gold) on AWS, with parallel analytical Gold-layer processing in **Amazon Redshift** and **Snowflake**.

The pipeline integrates data from local CSV files, Google Drive, and Microsoft OneDrive; transforms the data using AWS Glue and PySpark; and orchestrates the workflow using Amazon S3 events, Amazon EventBridge, and AWS Step Functions.

> **Project scope:** This is a working portfolio/demo implementation validated with a small synthetic dataset. It demonstrates architecture, integration, orchestration, transformation, and cross-warehouse reconciliation. It is not a production-scale benchmark. The current Gold refresh procedures use full-refresh logic rather than incremental/CDC processing.

---

## Table of contents

- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Data sources](#data-sources)
- [Medallion layers](#medallion-layers)
- [End-to-end workflow](#end-to-end-workflow)
- [Gold data model](#gold-data-model)
- [Repository structure](#repository-structure)
- [Validation results](#validation-results)
- [Deployment overview](#deployment-overview)
- [Security considerations](#security-considerations)
- [Current limitations and future enhancements](#current-limitations-and-future-enhancements)

---

## Architecture

![AWS Medallion Architecture](architecture/architecture-diagram.png)

For the detailed architecture and component descriptions, see [`architecture/architecture-overview.md`](architecture/architecture-overview.md).

### High-level data flow

```text
Local transactions CSV ───────────────┐
                                      v
Google Drive customers ──> AWS Lambda / S3 Bronze
                                      ^
Microsoft OneDrive products -> AWS Lambda
                                      |
                                      v
                           AWS Glue + PySpark
                                      |
                                      v
                            S3 Silver (Parquet)
                                      |
                              Glue Data Catalog
                                      |
                         EventBridge + Step Functions
                                      |
                         +------------+------------+
                         |                         |
                         v                         v
                  Amazon Redshift              Snowflake
                    Gold layer                 Gold layer
```

The local transactions file is uploaded to the S3 landing prefix and acts as the event trigger. Google Drive and OneDrive data are ingested by their respective Lambda functions as part of the orchestrated workflow.

---

## Technology stack

| Area | Technologies |
|---|---|
| Cloud platform | AWS |
| Object storage | Amazon S3 |
| Serverless ingestion | AWS Lambda, Python |
| Data transformation | AWS Glue, PySpark |
| Data catalog | AWS Glue Data Catalog |
| Event handling | Amazon EventBridge |
| Workflow orchestration | AWS Step Functions |
| Analytical warehouse 1 | Amazon Redshift Serverless |
| Analytical warehouse 2 | Snowflake |
| Data formats | CSV, Apache Parquet |
| Security | AWS IAM, AWS Secrets Manager, Snowflake PAT, Snowflake Storage Integration |
| Query languages | SQL, PySpark |

---

## Data sources

The pipeline uses three source datasets:

| Source | Dataset | Ingestion method |
|---|---|---|
| Local file | Transactions | CSV upload to Amazon S3 landing |
| Google Drive | Customers | Python AWS Lambda |
| Microsoft OneDrive | Products | Python AWS Lambda |

The repository contains synthetic sample datasets under [`sample-data/`](sample-data/).

- `transactions_sample.csv`
- `customers_sample.csv`
- `products_sample.csv`

The sample datasets contain 10 records each and are intended for functional validation and demonstration.

---

## Medallion layers

### Bronze — raw ingestion

Amazon S3 stores source data in the Bronze layer.

Example prefixes:

```text
s3://aws-medallion-demo-1024/
├── landing/local/transactions/
└── bronze/
    ├── transactions/
    ├── customers/
    └── products/
```

The local transactions CSV is first uploaded to the landing prefix. The Google Drive and OneDrive ingestion Lambdas write customer and product data to their corresponding Bronze prefixes.

### Silver — cleansing and enrichment

An AWS Glue PySpark job reads the Bronze datasets and performs transformations such as:

- Data type casting and standardization.
- Basic data cleansing.
- Duplicate handling.
- Joining transactions with customer and product data.
- Deriving `sales_amount` as `quantity * unit_price`.
- Writing transformed datasets in Parquet format.

Silver outputs:

```text
silver/
├── transactions/
├── customers/
├── products/
└── sales_enriched/
```

AWS Glue Crawlers update the Glue Data Catalog metadata for the Silver datasets.

### Gold — dimensional model

The Gold layer is implemented independently in both Amazon Redshift and Snowflake. It contains a dimensional model with four dimensions and one fact table.

The two warehouses are refreshed in parallel by the Step Functions workflow.

---

## End-to-end workflow

1. A transactions CSV is uploaded to `landing/local/transactions/` in Amazon S3.
2. S3 sends an Object Created event to Amazon EventBridge.
3. EventBridge starts the Step Functions state machine.
4. Step Functions invokes the Google Drive customers and Microsoft OneDrive products ingestion Lambdas.
5. The Glue PySpark job transforms Bronze data into Silver Parquet datasets.
6. Step Functions starts the four Silver Glue Crawlers and waits for their completion.
7. A parallel Step Functions state invokes:
   - `trigger-redshift-gold` to refresh Redshift Gold.
   - `trigger-snowflake-gold` to refresh Snowflake Gold.
8. Both warehouse refreshes complete, and the workflow reports its final status.

### Orchestration components

- EventBridge rule: `medallion-transactions-upload-trigger`
- State machine: `aws-medallion-event-pipeline`
- Glue job: `bronze-to-silver-medallion`
- Redshift refresh Lambda: `trigger-redshift-gold`
- Snowflake refresh Lambda: `trigger-snowflake-gold`

---

## Gold data model

The Gold model uses a star-schema design.

| Table | Type | Description |
|---|---|---|
| `gold.dim_customer` | Dimension | Customer attributes |
| `gold.dim_product` | Dimension | Product attributes |
| `gold.dim_date` | Dimension | Transaction date attributes |
| `gold.dim_store` | Dimension | Store/city attributes |
| `gold.fact_sales` | Fact | Transaction-level sales measures and dimension keys |

The equivalent tables are created in the Snowflake `GOLD` schema.

---

## Repository structure

```text
aws-medallion-architecture-redshift-snowflake/
│
├── README.md
├── architecture/
│   ├── architecture-diagram.png
│   └── architecture-overview.md
│
├── src/
│   ├── lambda/
│   │   ├── ingest-google-drive-customers/
│   │   │   └── lambda_function.py
│   │   ├── ingest-onedrive-products/
│   │   │   └── lambda_function.py
│   │   ├── trigger-redshift-gold/
│   │   │   └── lambda_function.py
│   │   └── trigger-snowflake-gold/
│   │       └── lambda_function.py
│   └── glue/
│       └── bronze-to-silver-medallion.py
│
├── sql/
│   ├── redshift/
│   │   ├── create-gold-tables.sql
│   │   └── load-gold.sql
│   └── snowflake/
│       ├── create-database-and-schemas.sql
│       ├── create-stages-and-tables.sql
│       ├── create-gold-tables.sql
│       └── refresh-medallion-gold.sql
│
├── step-functions/
│   └── medallion-state-machine.json
│
├── iam/
│   ├── lambda-execution-policy.json
│   ├── glue-execution-policy.json
│   └── step-functions-policy.json
│
├── sample-data/
│   ├── transactions_sample.csv
│   ├── customers_sample.csv
│   └── products_sample.csv
│
├── docs/
│   ├── deployment-guide.md
│   ├── data-dictionary.md
│   └── validation-results.md
│
└── .gitignore
```

---

## Validation results

The end-to-end workflow was executed successfully. Redshift and Snowflake returned matching aggregate results for the sample dataset.

| Metric | Validated result |
|---|---:|
| Total transactions | 10 |
| Total quantity | 18 |
| Total sales amount | 16,544.00 |
| Unique customers | 10 |
| Unique products | 10 |
| Unique stores | 6 |
| Unique transaction dates | 10 |
| Transaction date range | 2026-11-01 to 2026-11-10 |

### Gold table row counts

| Gold table | Rows |
|---|---:|
| `dim_customer` | 10 |
| `dim_product` | 10 |
| `dim_date` | 10 |
| `dim_store` | 6 |
| `fact_sales` | 10 |

These checks validate functional correctness for the supplied sample data. They do not establish large-volume performance or production readiness.

See [`docs/validation-results.md`](docs/validation-results.md) for the validation details.

---

## Deployment overview

Detailed deployment instructions are available in [`docs/deployment-guide.md`](docs/deployment-guide.md).

At a high level:

1. Configure the S3 bucket, prefixes, versioning, encryption, and public-access block.
2. Configure IAM execution roles and permissions for Lambda, Glue, and Step Functions.
3. Configure Google Drive and Microsoft OneDrive credentials in AWS Secrets Manager.
4. Deploy the ingestion Lambda functions and upload the Glue PySpark job.
5. Configure the Glue database and Silver Crawlers.
6. Configure Redshift access to Silver data through the Glue Data Catalog and Redshift Spectrum; deploy the Gold tables and refresh procedure.
7. Configure Snowflake database objects, AWS Storage Integration, external stages, staging tables, Gold tables, and refresh procedure.
8. Deploy the warehouse refresh Lambdas and Step Functions state machine.
9. Enable S3 EventBridge notifications and configure the EventBridge rule.
10. Upload the sample transactions file to the landing prefix and validate the complete workflow.

The SQL scripts are organized by warehouse in `sql/`. Review and execute them in the order described in the deployment guide.

---

## Security considerations

- Do not commit AWS access keys, secret access keys, session tokens, Snowflake PATs, OAuth refresh tokens, client secrets, or Secrets Manager values.
- Use AWS Secrets Manager for runtime credentials.
- Use IAM roles and least-privilege permissions for AWS services.
- Keep S3 Block Public Access enabled and use encryption at rest.
- Treat the IAM JSON files in this repository as templates. Replace account-ID placeholders and review resource ARNs and actions before deployment.
- Keep IAM trust policies separate from permission policies.
- Prefer separate, narrowly scoped execution policies for individual Lambda functions in a hardened deployment.
- Rotate credentials and tokens according to your organization's security requirements.

---

## Current limitations and future enhancements

The current implementation is a functional demonstration. The following improvements would be appropriate before using a similar design for production workloads:

1. **Incremental processing and CDC:** Replace full-refresh processing with watermarks, CDC, and incremental `MERGE`/upsert logic.
2. **Reliable event buffering:** Introduce SQS buffering, deduplication, and dead-letter queues to handle duplicate, delayed, or bursty events.
3. **File and partition optimization:** Add date-based partitioning where appropriate and compact small Parquet files.
4. **Warehouse optimization:** Tune Redshift distribution/sort strategies and Snowflake warehouse sizing based on actual workloads.
5. **Data quality and audit:** Add batch IDs, source-to-target counts, reconciliation status, rejected-record handling, and audit history.
6. **Observability:** Add CloudWatch dashboards, alarms, and failure notifications.
7. **Scale testing:** Test with representative data volumes and measure runtime, throughput, cost, and recovery behavior.
8. **Cross-cloud cost assessment:** Evaluate transfer latency and data egress costs between AWS and the Snowflake hosting region.

These are proposed enhancements and should not be interpreted as features already implemented.

---

## Author

Add your name, LinkedIn profile, and contact information here if you want to use this repository as a public portfolio project.
