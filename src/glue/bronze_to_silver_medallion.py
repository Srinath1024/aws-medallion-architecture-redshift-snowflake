import sys
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.context import SparkContext
from pyspark.sql.functions import col, to_date, round as spark_round

# --------------------------------------------------
# 1. Initialize Glue job
# --------------------------------------------------

args = getResolvedOptions(sys.argv, ["JOB_NAME"])

sc = SparkContext.getOrCreate()
glueContext = GlueContext(sc)
spark = glueContext.spark_session

job = Job(glueContext)
job.init(args["JOB_NAME"], args)

# --------------------------------------------------
# 2. S3 paths
# --------------------------------------------------

BUCKET = "aws-medallion-demo-1024"

TRANSACTIONS_PATH = f"s3://{BUCKET}/bronze/transactions/"
CUSTOMERS_PATH = f"s3://{BUCKET}/bronze/customers/"
PRODUCTS_PATH = f"s3://{BUCKET}/bronze/products/"

SILVER_TRANSACTIONS = f"s3://{BUCKET}/silver/transactions/"
SILVER_CUSTOMERS = f"s3://{BUCKET}/silver/customers/"
SILVER_PRODUCTS = f"s3://{BUCKET}/silver/products/"
SILVER_ENRICHED = f"s3://{BUCKET}/silver/sales_enriched/"

# --------------------------------------------------
# 3. Read Bronze CSV datasets
# --------------------------------------------------

def read_bronze_csv(path):
    return (
        spark.read
        .format("csv")
        .option("header", "true")
        .option("inferSchema", "false")
        .option("mode", "FAILFAST")
        .load(path)
    )

transactions = read_bronze_csv(TRANSACTIONS_PATH)
customers = read_bronze_csv(CUSTOMERS_PATH)
products = read_bronze_csv(PRODUCTS_PATH)

# --------------------------------------------------
# 4. Transform transactions
# --------------------------------------------------

transactions = (
    transactions
    .withColumn("transaction_id", col("transaction_id").cast("string"))
    .withColumn("transaction_date", to_date(col("transaction_date"), "yyyy-MM-dd"))
    .withColumn("customer_id", col("customer_id").cast("string"))
    .withColumn("product_id", col("product_id").cast("string"))
    .withColumn("quantity", col("quantity").cast("integer"))
    .withColumn("unit_price", col("unit_price").cast("decimal(12,2)"))
    .withColumn("store_city", col("store_city").cast("string"))
)

# --------------------------------------------------
# 5. Transform customers
# --------------------------------------------------

customers = (
    customers
    .withColumn("customer_id", col("customer_id").cast("string"))
    .withColumn("customer_name", col("customer_name").cast("string"))
    .withColumn("email", col("email").cast("string"))
    .withColumn("city", col("city").cast("string"))
    .withColumn("created_date", to_date(col("created_date"), "yyyy-MM-dd"))
)

# --------------------------------------------------
# 6. Transform products
# --------------------------------------------------

products = (
    products
    .withColumn("product_id", col("product_id").cast("string"))
    .withColumn("product_name", col("product_name").cast("string"))
    .withColumn("category", col("category").cast("string"))
    .withColumn("list_price", col("list_price").cast("decimal(12,2)"))
)

# --------------------------------------------------
# 7. Basic data quality checks
# --------------------------------------------------

transactions = transactions.dropDuplicates(["transaction_id"])
customers = customers.dropDuplicates(["customer_id"])
products = products.dropDuplicates(["product_id"])

transactions = transactions.filter(
    col("transaction_id").isNotNull()
    & col("customer_id").isNotNull()
    & col("product_id").isNotNull()
    & col("quantity").isNotNull()
    & col("unit_price").isNotNull()
)

customers = customers.filter(col("customer_id").isNotNull())
products = products.filter(col("product_id").isNotNull())

# --------------------------------------------------
# 8. Write Silver datasets as Parquet
# --------------------------------------------------

(
    transactions.write
    .mode("overwrite")
    .format("parquet")
    .save(SILVER_TRANSACTIONS)
)

(
    customers.write
    .mode("overwrite")
    .format("parquet")
    .save(SILVER_CUSTOMERS)
)

(
    products.write
    .mode("overwrite")
    .format("parquet")
    .save(SILVER_PRODUCTS)
)

# --------------------------------------------------
# 9. Create enriched sales dataset
# --------------------------------------------------

sales_enriched = (
    transactions.alias("t")
    .join(
        customers.alias("c"),
        col("t.customer_id") == col("c.customer_id"),
        "left"
    )
    .join(
        products.alias("p"),
        col("t.product_id") == col("p.product_id"),
        "left"
    )
    .select(
        col("t.transaction_id"),
        col("t.transaction_date"),
        col("t.customer_id"),
        col("c.customer_name"),
        col("c.email"),
        col("t.product_id"),
        col("p.product_name"),
        col("p.category"),
        col("t.quantity"),
        col("t.unit_price"),
        col("p.list_price"),
        col("t.store_city"),
        col("c.city").alias("customer_city"),
        spark_round(
            col("t.quantity") * col("t.unit_price"), 2
        ).alias("sales_amount")
    )
)

(
    sales_enriched.write
    .mode("overwrite")
    .format("parquet")
    .save(SILVER_ENRICHED)
)

# --------------------------------------------------
# 10. Log record counts
# --------------------------------------------------

print("Bronze to Silver transformation completed")

print("Silver transactions:", transactions.count())
print("Silver customers:", customers.count())
print("Silver products:", products.count())
print("Silver enriched sales:", sales_enriched.count())

job.commit()
