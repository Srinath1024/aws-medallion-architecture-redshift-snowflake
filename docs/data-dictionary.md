# Data Dictionary

The sample files are synthetic portfolio data. They use the same column names and logical types as the demonstrated pipeline.

## `transactions_sample.csv`

| Column | Type | Description |
|---|---|---|
| `transaction_id` | string | Unique transaction/business key. |
| `transaction_date` | date (`YYYY-MM-DD`) | Date on which the transaction occurred. |
| `customer_id` | string | Customer business key; joins to customers. |
| `product_id` | string | Product business key; joins to products. |
| `quantity` | integer | Units sold in the transaction. |
| `unit_price` | decimal/numeric | Selling price per unit. |
| `store_city` | string | City of the store where the sale occurred. |

Derived Silver field: `sales_amount = quantity * unit_price`.

## `customers_sample.csv`

| Column | Type | Description |
|---|---|---|
| `customer_id` | string | Unique customer business key. |
| `customer_name` | string | Synthetic customer display name. |
| `email` | string | Synthetic example email address. |
| `city` | string | Customer city. |
| `created_date` | date (`YYYY-MM-DD`) | Date the customer record was created. |

## `products_sample.csv`

| Column | Type | Description |
|---|---|---|
| `product_id` | string | Unique product business key. |
| `product_name` | string | Product display name. |
| `category` | string | Product category. |
| `list_price` | decimal/numeric | Reference/list price for the product. |

## Enriched Silver sales

The Glue transformation joins transactions to customers and products and produces:

`transaction_id, transaction_date, customer_id, customer_name, email, product_id, product_name, category, quantity, unit_price, list_price, store_city, customer_city, sales_amount`.

## Gold model

- `gold.dim_customer`: customer dimension.
- `gold.dim_product`: product dimension.
- `gold.dim_date`: date dimension.
- `gold.dim_store`: store-city dimension.
- `gold.fact_sales`: transaction-level sales fact with foreign keys to the dimensions and measures such as quantity, unit price, and sales amount.

Business keys from source data are retained in dimensions; surrogate keys are used for fact-to-dimension joins where defined by the warehouse DDL.
