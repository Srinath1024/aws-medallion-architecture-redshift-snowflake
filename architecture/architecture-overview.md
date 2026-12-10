# Architecture Overview

## Event-Driven AWS Medallion Architecture with Amazon Redshift and Snowflake

This repository demonstrates an end-to-end data engineering workflow using the Bronze, Silver, and Gold medallion pattern. An S3 object-created event starts an AWS Step Functions workflow. The workflow ingests source data, runs a PySpark transformation job, updates the Glue Data Catalog, and then refreshes two Gold warehouses in parallel: Amazon Redshift and Snowflake.

> **Project status:** This is a working portfolio/demo implementation validated with a small sample dataset. It is not yet a production-scale or high-volume deployment. The current Gold refresh procedures perform full refreshes.

## Architecture diagram

![Event-driven AWS Medallion Architecture](architecture-diagram.png)

## Data sources

- **Local transactions CSV:** uploaded to the S3 landing prefix and used to trigger the pipeline.
- **Google Drive customers CSV:** retrieved by the `ingest-google-drive-customers` Lambda function.
- **Microsoft OneDrive products CSV:** retrieved by the `ingest-onedrive-products` Lambda function.

The Google Drive and OneDrive integrations use API-based authentication. Credentials and refresh tokens are kept outside source control and stored securely in AWS Secrets Manager.

## Processing flow

1. **Event trigger:** Amazon EventBridge receives an S3 Object Created event for the `landing/local/transactions/` prefix and starts the Step Functions state machine.
2. **Source ingestion:** Step Functions invokes the Google Drive and OneDrive ingestion Lambda functions. The local transactions file is supplied through the S3 landing path.
3. **Bronze layer:** Raw source files are stored in Amazon S3 under the Bronze prefixes.
4. **Silver transformation:** The `bronze-to-silver-medallion` AWS Glue PySpark job reads the source datasets, applies cleaning, type casting, deduplication and enrichment, and writes Parquet datasets to Silver.
5. **Metadata discovery:** Glue Crawlers update the Glue Data Catalog for transactions, customers, products, and enriched sales.
6. **Parallel Gold refresh:** A Step Functions `Parallel` state invokes the Redshift and Snowflake refresh Lambdas concurrently. The workflow reaches `PipelineCompleted` only after both branches succeed.

## Gold warehouse integrations

### Amazon Redshift

- Silver data is exposed through the Glue Data Catalog and Redshift Spectrum.
- The `trigger-redshift-gold` Lambda invokes the Gold refresh stored procedure through the Redshift Data API.
- The Gold model contains `DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_STORE`, `DIM_DATE`, and `FACT_SALES`.

### Snowflake

- Snowflake is hosted on Azure Central India and accesses Silver Parquet files in AWS S3 through a Snowflake Storage Integration, an AWS IAM role, external stages, and a Parquet file format.
- The `trigger-snowflake-gold` Lambda retrieves its Snowflake connection details from AWS Secrets Manager and calls the Snowflake SQL API using a Programmatic Access Token (PAT).
- `MEDALLION_DB.STAGING.SP_REFRESH_MEDALLION_GOLD()` loads the staging tables and refreshes the Gold star schema.
- The Gold model contains `DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_STORE`, `DIM_DATE`, and `FACT_SALES`.

## Orchestration and security

- **Amazon EventBridge:** event-based pipeline initiation from S3 object creation.
- **AWS Step Functions:** coordinates ingestion, Glue processing, crawler execution, and parallel warehouse refresh.
- **AWS Lambda:** handles source API ingestion and warehouse refresh invocation.
- **AWS IAM:** grants service-specific permissions using execution roles and scoped policies.
- **AWS Secrets Manager:** stores sensitive integration credentials. Secret values, OAuth tokens, PATs, and private keys must never be committed to this repository.
- **Amazon S3:** stores raw and transformed data; public access is blocked and bucket versioning is enabled in the demo environment.

## Data model

The Gold layer uses a simple sales star schema:

- `FACT_SALES` — transaction-level measures and foreign keys to dimensions.
- `DIM_CUSTOMER` — customer attributes.
- `DIM_PRODUCT` — product and category attributes.
- `DIM_STORE` — store city attributes.
- `DIM_DATE` — calendar attributes derived from transaction dates.

## Validation performed

The sample run was validated in both Redshift and Snowflake. Both warehouses returned matching metrics:

| Metric | Validated value |
|---|---:|
| Transactions | 10 |
| Total quantity | 18 |
| Total sales | 16,544.00 |
| Unique customers | 10 |
| Unique products | 10 |
| Unique stores | 6 |
| Unique dates | 10 |

These figures describe the sample dataset used for the demonstration; they are not throughput or scale benchmarks.

## Current implementation notes and future improvements

The current version is designed to demonstrate the complete event-driven flow and dual-warehouse integration. Before using it for high-volume production workloads, consider:

- Incremental ingestion and incremental Gold `MERGE` processing instead of full refreshes.
- Idempotency and duplicate-event handling for S3/EventBridge-triggered executions.
- SQS buffering and a dead-letter queue where event volume and retry isolation require them.
- Data-quality checks, rejected-record quarantine, and batch-level reconciliation.
- Parquet partition strategy, file compaction, and Glue worker tuning based on measured workloads.
- Audit records, CloudWatch alarms, and operational notifications.
- Evaluating Apache Iceberg if lakehouse table updates, deletes, snapshots, or schema evolution become requirements.
- Measuring cross-cloud transfer latency and cost between AWS S3 and Snowflake on Azure.

## Repository hygiene

Before publishing, verify that the repository contains no access keys, OAuth client secrets, refresh tokens, Snowflake PATs, account credentials, real customer data, or secret values. Use placeholders and an `.env.example` file for configuration documentation.
