-- Full-refresh load of the Redshift Gold star schema.
-- Prerequisite:
--   1. Run create-gold-tables.sql.
--   2. Ensure spectrum_silver.silver_sales_enriched is available.
-- This procedure intentionally performs a FULL refresh, not an incremental MERGE.

CREATE OR REPLACE PROCEDURE gold.sp_load_gold()
LANGUAGE plpgsql
AS $$
BEGIN
    -- Clear child facts before dimensions to avoid leaving orphaned fact rows.
    DELETE FROM gold.fact_sales;
    DELETE FROM gold.dim_customer;
    DELETE FROM gold.dim_product;
    DELETE FROM gold.dim_date;
    DELETE FROM gold.dim_store;

    INSERT INTO gold.dim_customer
        (customer_id, customer_name, email, customer_city, created_date)
    SELECT DISTINCT
        customer_id::VARCHAR(100),
        customer_name::VARCHAR(255),
        email::VARCHAR(320),
        customer_city::VARCHAR(255),
        created_date::DATE
    FROM spectrum_silver.silver_sales_enriched
    WHERE customer_id IS NOT NULL;

    INSERT INTO gold.dim_product
        (product_id, product_name, category, list_price)
    SELECT DISTINCT
        product_id::VARCHAR(100),
        product_name::VARCHAR(255),
        category::VARCHAR(255),
        list_price::DECIMAL(18,2)
    FROM spectrum_silver.silver_sales_enriched
    WHERE product_id IS NOT NULL;

    INSERT INTO gold.dim_date
        (date_key, full_date, calendar_year, calendar_month,
         month_name, day_of_month, day_of_week)
    SELECT DISTINCT
        TO_CHAR(transaction_date::DATE, 'YYYYMMDD')::INTEGER,
        transaction_date::DATE,
        EXTRACT(YEAR FROM transaction_date::DATE)::SMALLINT,
        EXTRACT(MONTH FROM transaction_date::DATE)::SMALLINT,
        TO_CHAR(transaction_date::DATE, 'Month'),
        EXTRACT(DAY FROM transaction_date::DATE)::SMALLINT,
        EXTRACT(DOW FROM transaction_date::DATE)::SMALLINT
    FROM spectrum_silver.silver_sales_enriched
    WHERE transaction_date IS NOT NULL;

    INSERT INTO gold.dim_store (store_city)
    SELECT DISTINCT store_city::VARCHAR(255)
    FROM spectrum_silver.silver_sales_enriched
    WHERE store_city IS NOT NULL;

    INSERT INTO gold.fact_sales
        (transaction_id, date_key, customer_key, product_key, store_key,
         quantity, unit_price, list_price, sales_amount, transaction_date)
    SELECT
        s.transaction_id::VARCHAR(100),
        d.date_key,
        c.customer_key,
        p.product_key,
        st.store_key,
        s.quantity::INTEGER,
        s.unit_price::DECIMAL(18,2),
        s.list_price::DECIMAL(18,2),
        COALESCE(s.sales_amount::DECIMAL(18,2),
                 s.quantity::DECIMAL(18,2) * s.unit_price::DECIMAL(18,2)),
        s.transaction_date::DATE
    FROM spectrum_silver.silver_sales_enriched s
    INNER JOIN gold.dim_customer c
        ON c.customer_id = s.customer_id::VARCHAR(100)
    INNER JOIN gold.dim_product p
        ON p.product_id = s.product_id::VARCHAR(100)
    INNER JOIN gold.dim_store st
        ON st.store_city = s.store_city::VARCHAR(255)
    INNER JOIN gold.dim_date d
        ON d.full_date = s.transaction_date::DATE;
END;
$$;

-- Execute the refresh:
CALL gold.sp_load_gold();

-- Reconciliation checks:
SELECT
    COUNT(*) AS total_transactions,
    SUM(quantity) AS total_quantity,
    SUM(sales_amount) AS total_sales,
    COUNT(DISTINCT customer_key) AS unique_customers,
    COUNT(DISTINCT product_key) AS unique_products,
    COUNT(DISTINCT store_key) AS unique_stores,
    COUNT(DISTINCT date_key) AS unique_dates
FROM gold.fact_sales;

SELECT 'dim_customer' AS table_name, COUNT(*) AS records FROM gold.dim_customer
UNION ALL
SELECT 'dim_product', COUNT(*) FROM gold.dim_product
UNION ALL
SELECT 'dim_date', COUNT(*) FROM gold.dim_date
UNION ALL
SELECT 'dim_store', COUNT(*) FROM gold.dim_store
UNION ALL
SELECT 'fact_sales', COUNT(*) FROM gold.fact_sales;
