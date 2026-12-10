import json
import time
import boto3

REGION = "ap-south-1"
WORKGROUP_NAME = "medallion-gold-workgroup"
DATABASE_NAME = "dev"
GOLD_PROCEDURE = "CALL gold.sp_load_gold();"

redshift_data = boto3.client(
    "redshift-data",
    region_name=REGION
)


def lambda_handler(event, context):
    statement_id = None

    try:
        print("Starting automated Redshift Gold load")

        # Execute the Gold stored procedure
        response = redshift_data.execute_statement(
            WorkgroupName=WORKGROUP_NAME,
            Database=DATABASE_NAME,
            Sql=GOLD_PROCEDURE
        )

        statement_id = response["Id"]
        print(f"Redshift statement ID: {statement_id}")

        # Wait for the asynchronous Redshift operation
        while True:
            if context.get_remaining_time_in_millis() < 10000:
                raise TimeoutError(
                    "Lambda is approaching its execution timeout. "
                    f"Redshift statement ID: {statement_id}"
                )

            status_response = redshift_data.describe_statement(
                Id=statement_id
            )

            status = status_response["Status"]
            print(f"Redshift execution status: {status}")

            if status == "FINISHED":
                break

            if status in ["FAILED", "ABORTED"]:
                error = status_response.get(
                    "Error",
                    f"Redshift execution ended with status: {status}"
                )
                raise RuntimeError(error)

            time.sleep(2)

        return {
            "statusCode": 200,
            "message": "Gold layer loaded successfully",
            "database": DATABASE_NAME,
            "workgroup": WORKGROUP_NAME,
            "procedure": GOLD_PROCEDURE,
            "statement_id": statement_id,
            "redshift_status": "FINISHED"
        }

    except Exception as error:
        print(f"Gold load failed: {str(error)}")

        raise RuntimeError(
            f"Redshift Gold load failed. "
            f"Statement ID: {statement_id}. Error: {str(error)}"
        ) from error
