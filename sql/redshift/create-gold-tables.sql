-- Amazon Redshift Gold-layer DDL
-- Prerequisite: Glue Data Catalog tables are exposed through the external schema
-- spectrum_silver, including silver_sales_enriched.
-- Run in the Redshift database (for this project: dev).

CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS gold.dim_customer (
    customer_key   BIGINT IDENTITY(1,1),
    customer_id    VARCHAR(100) NOT NULL,
    customer_name  VARCHAR(255),
    email          VARCHAR(320),
    customer_city  VARCHAR(255),
    created_date   DATE
)
DISTSTYLE AUTO
SORTKEY (customer_id);

CREATE TABLE IF NOT EXISTS gold.dim_product (
    product_key   BIGINT IDENTITY(1,1),
    product_id    VARCHAR(100) NOT NULL,
    product_name  VARCHAR(255),
    category      VARCHAR(255),
    list_price    DECIMAL(18,2)
)
DISTSTYLE AUTO
SORTKEY (product_id);

CREATE TABLE IF NOT EXISTS gold.dim_date (
    date_key       INTEGER NOT NULL, -- YYYYMMDD
    full_date      DATE NOT NULL,
    calendar_year  SMALLINT,
    calendar_month SMALLINT,
    month_name     VARCHAR(20),
    day_of_month   SMALLINT,
    day_of_week    SMALLINT
)
DISTSTYLE ALL
SORTKEY (full_date);

CREATE TABLE IF NOT EXISTS gold.dim_store (
    store_key   BIGINT IDENTITY(1,1),
    store_city  VARCHAR(255) NOT NULL
)
DISTSTYLE ALL
SORTKEY (store_city);

CREATE TABLE IF NOT EXISTS gold.fact_sales (
    transaction_id   VARCHAR(100) NOT NULL,
    date_key         INTEGER NOT NULL,
    customer_key     BIGINT NOT NULL,
    product_key      BIGINT NOT NULL,
    store_key        BIGINT NOT NULL,
    quantity         INTEGER,
    unit_price       DECIMAL(18,2),
    list_price       DECIMAL(18,2),
    sales_amount     DECIMAL(18,2),
    transaction_date DATE
)
DISTSTYLE AUTO
SORTKEY (transaction_date);

-- Optional: verify the objects.
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'gold'
ORDER BY table_name;
