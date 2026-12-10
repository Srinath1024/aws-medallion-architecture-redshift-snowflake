# Deployment Guide

This guide describes how to deploy the portfolio Medallion pipeline represented by this repository. It reflects the demonstrated architecture in AWS `ap-south-1`; adapt names and permissions before deploying in another account.

## 1. Prerequisites

- An AWS account with permissions to create S3, IAM, Lambda, Glue, EventBridge, Step Functions, and Redshift resources.
- A Snowflake account and a role with privileges to create databases, schemas, warehouses, integrations, stages, tables, and procedures.
- Google Drive and Microsoft OneDrive app registrations/credentials if using those source connectors.
- Python 3.x and AWS CLI for optional local validation.

## 2. Configure S3

1. Create the project bucket (the demonstrated bucket is `aws-medallion-demo-1024`).
2. Enable versioning, block all public access, and enable default encryption.
3. Create these prefixes: `landing/local/transactions/`, `bronze/transactions/`, `bronze/customers/`, `bronze/products/`, `silver/transactions/`, `silver/customers/`, `silver/products/`, and `silver/sales_enriched/`.
4. Upload `sample-data/transactions_sample.csv` to `landing/local/transactions/` to test the event trigger.

## 3. Configure IAM

1. Review the three JSON policy templates in `iam/`.
2. Replace every `REPLACE_WITH_ACCOUNT_ID` placeholder with your AWS account ID.
3. Review resource ARNs against the actual bucket, function, job, crawler, secret, and log-group names.
4. Attach the Lambda policy to the relevant Lambda execution role, the Glue policy to the Glue job role, and the Step Functions policy to the state-machine execution role.
5. Keep trust policies separate from permission policies. The Lambda, Glue, and Step Functions roles each need the appropriate AWS service principal in their trust policy.
6. The Lambda template is a consolidated example. In a hardened deployment, split it into per-function policies so each function receives only the permissions it needs. The Redshift Data API statement uses `Resource: "*"` because Data API authorization/resource scoping varies by action; restrict further where supported and add only the required cluster/workgroup/database permissions.

## 4. Deploy ingestion and transformation

1. Create Secrets Manager secrets for Google Drive and OneDrive credentials. Do not commit credentials, refresh tokens, or secret values.
2. Deploy `ingest-google-drive-customers` and `ingest-onedrive-products` using the corresponding source-specific Lambda code.
3. Configure the Glue job `bronze-to-silver-medallion` to read Bronze CSV files, clean/cast/deduplicate data, and write Silver Parquet outputs.
4. Configure the four Silver crawlers and the Glue Data Catalog database `medallion_db`.

## 5. Configure Redshift

1. Configure the Redshift Serverless workgroup and namespace.
2. Grant the Redshift role read access to the Silver S3 prefixes and Glue Data Catalog metadata for Spectrum.
3. Create the Spectrum external schema and the `staging` and `gold` schemas.
4. Run `sql/redshift/create-gold-tables.sql`, then `sql/redshift/load-gold.sql`.
5. Deploy the Redshift refresh Lambda and test `CALL gold.sp_load_gold();` through the Redshift Data API.

## 6. Configure Snowflake

1. Create the Snowflake database, schemas, and warehouse using `sql/snowflake/create-database-and-schemas.sql`.
2. Configure the AWS IAM role, trust relationship, and Snowflake storage integration. The integration must allow the four Silver S3 prefixes.
3. Run `sql/snowflake/create-stages-and-tables.sql`, then `create-gold-tables.sql`, then `refresh-medallion-gold.sql`.
4. Create a least-privilege Snowflake service role/user and a PAT (or use an approved key-pair authentication method).
5. Store the token and account URL in AWS Secrets Manager. Never place the PAT in source code or Git.

## 7. Orchestration and event trigger

1. Enable S3 EventBridge notifications on the bucket.
2. Create an EventBridge rule for `Object Created` events under `landing/local/transactions/`.
3. Set the target to the Step Functions state machine.
4. The state machine should run source ingestion, the Glue job, all four crawlers, and then invoke Redshift and Snowflake Gold refreshes in parallel.
5. Configure retries, timeouts, and a dead-letter/notification strategy appropriate to your environment.

## 8. Validate

- Confirm 10 rows in each sample source and Silver dataset.
- Confirm the enriched sales totals: 10 transactions, quantity 18, sales amount 16,544.00.
- Confirm Gold dimensions: 10 customers, 10 products, 6 stores, 10 dates; fact table: 10 rows.
- Run the same aggregate checks in Redshift and Snowflake and compare results.

## 9. Important limitations

- The supplied sample dataset is synthetic and intentionally small; it is not a performance benchmark.
- The demonstrated warehouse procedures use full refresh logic, not incremental/CDC processing.
- The policy files are templates. Validate IAM actions and resource scoping against your deployed services before use.
- Cross-cloud data transfer from AWS to Snowflake hosted on Azure can add latency and egress charges.
