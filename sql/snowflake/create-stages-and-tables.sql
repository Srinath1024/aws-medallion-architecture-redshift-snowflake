-- Snowflake Parquet file format, external stages, and Silver staging tables.
-- Prerequisite: ACCOUNTADMIN (or an appropriately privileged role) has created
-- the AWS_S3_INTEGRATION storage integration and allowed these S3 locations.

USE DATABASE MEDALLION_DB;
USE SCHEMA STAGING;
USE WAREHOUSE MEDALLION_WH;

CREATE FILE FORMAT IF NOT EXISTS MEDALLION_DB.STAGING.PARQUET_FORMAT
    TYPE = PARQUET
    USE_LOGICAL_TYPE = TRUE;

CREATE STAGE IF NOT EXISTS MEDALLION_DB.STAGING.AWS_SILVER_TRANSACTIONS_STAGE
    URL = 's3://aws-medallion-demo-1024/silver/transactions/'
    STORAGE_INTEGRATION = AWS_S3_INTEGRATION
    FILE_FORMAT = MEDALLION_DB.STAGING.PARQUET_FORMAT;

CREATE STAGE IF NOT EXISTS MEDALLION_DB.STAGING.AWS_SILVER_CUSTOMERS_STAGE
    URL = 's3://aws-medallion-demo-1024/silver/customers/'
    STORAGE_INTEGRATION = AWS_S3_INTEGRATION
    FILE_FORMAT = MEDALLION_DB.STAGING.PARQUET_FORMAT;

CREATE STAGE IF NOT EXISTS MEDALLION_DB.STAGING.AWS_SILVER_PRODUCTS_STAGE
    URL = 's3://aws-medallion-demo-1024/silver/products/'
    STORAGE_INTEGRATION = AWS_S3_INTEGRATION
    FILE_FORMAT = MEDALLION_DB.STAGING.PARQUET_FORMAT;

CREATE STAGE IF NOT EXISTS MEDALLION_DB.STAGING.AWS_SILVER_SALES_ENRICHED_STAGE
    URL = 's3://aws-medallion-demo-1024/silver/sales_enriched/'
    STORAGE_INTEGRATION = AWS_S3_INTEGRATION
    FILE_FORMAT = MEDALLION_DB.STAGING.PARQUET_FORMAT;

-- Column names are deliberately quoted and lowercase to match the Parquet
-- field names produced by the Glue job / INFER_SCHEMA output.

CREATE TABLE IF NOT EXISTS MEDALLION_DB.STAGING.SILVER_TRANSACTIONS (
    "transaction_id"   VARCHAR(100),
    "transaction_date" DATE,
    "customer_id"      VARCHAR(100),
    "product_id"       VARCHAR(100),
    "quantity"         NUMBER(10,0),
    "unit_price"       NUMBER(18,2),
    "store_city"       VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS MEDALLION_DB.STAGING.SILVER_CUSTOMERS (
    "customer_id"   VARCHAR(100),
    "customer_name" VARCHAR(255),
    "email"         VARCHAR(320),
    "city"          VARCHAR(255),
    "created_date"  DATE
);

CREATE TABLE IF NOT EXISTS MEDALLION_DB.STAGING.SILVER_PRODUCTS (
    "product_id"   VARCHAR(100),
    "product_name" VARCHAR(255),
    "category"     VARCHAR(255),
    "list_price"   NUMBER(18,2)
);

CREATE TABLE IF NOT EXISTS MEDALLION_DB.STAGING.SILVER_SALES_ENRICHED (
    "transaction_id"   VARCHAR(100),
    "transaction_date" DATE,
    "customer_id"      VARCHAR(100),
    "customer_name"    VARCHAR(255),
    "email"            VARCHAR(320),
    "product_id"       VARCHAR(100),
    "product_name"     VARCHAR(255),
    "category"         VARCHAR(255),
    "quantity"         NUMBER(10,0),
    "unit_price"       NUMBER(18,2),
    "list_price"       NUMBER(18,2),
    "store_city"       VARCHAR(255),
    "customer_city"    VARCHAR(255),
    "sales_amount"     NUMBER(18,2)
);

-- Inspect files before loading, if desired:
-- LIST @MEDALLION_DB.STAGING.AWS_SILVER_TRANSACTIONS_STAGE;
-- LIST @MEDALLION_DB.STAGING.AWS_SILVER_CUSTOMERS_STAGE;
-- LIST @MEDALLION_DB.STAGING.AWS_SILVER_PRODUCTS_STAGE;
-- LIST @MEDALLION_DB.STAGING.AWS_SILVER_SALES_ENRICHED_STAGE;
