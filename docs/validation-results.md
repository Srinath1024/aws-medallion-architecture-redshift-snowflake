# Validation Results

## Demonstrated sample run

The sample data is designed to reproduce the aggregate checks used in the portfolio walkthrough. It contains 10 transactions, 10 customers, and 10 products.

| Check | Expected result |
|---|---:|
| Transactions | 10 |
| Total quantity | 18 |
| Total sales amount | 16,544.00 |
| Unique customers | 10 |
| Unique products | 10 |
| Unique store cities | 6 |
| Unique transaction dates | 10 |
| Date range | 2026-11-01 to 2026-11-10 |

## Layer-level checks

| Layer | Validation |
|---|---|
| Landing | Transactions CSV is present under `landing/local/transactions/`. |
| Bronze | Transactions, customers, and products source files are available in S3. |
| Silver | Glue job produces Parquet outputs for transactions, customers, products, and enriched sales. |
| Catalog | Four Silver tables are discoverable in Glue Data Catalog / Athena. |
| Redshift Gold | Dimension row counts: customer 10, product 10, store 6, date 10; fact 10. |
| Snowflake Gold | Dimension row counts: customer 10, product 10, store 6, date 10; fact 10. |

## Reconciliation query logic

Run equivalent checks in both warehouses against the Gold fact/dimension model:

- `COUNT(*)` for fact transactions.
- `SUM(quantity)` for total quantity.
- `SUM(sales_amount)` for total sales.
- Distinct dimension business-key counts for customers, products, stores, and dates.

The previously demonstrated end-to-end execution returned matching totals in Redshift and Snowflake: 10 transactions, quantity 18, sales 16,544.00, 10 customers, 10 products, 6 stores, and 10 dates.

## Scope and caveats

- These results validate functional correctness for the small sample dataset, not scalability, throughput, or production readiness.
- The sample values are synthetic and should not be represented as real customer or business data.
- The current Gold refresh approach is full refresh. Incremental processing, CDC, late-arriving data handling, and large-volume performance testing remain future enhancements.
