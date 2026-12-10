import json
import os
import time
import urllib.request
import urllib.error

import boto3


secrets_client = boto3.client("secretsmanager")

HTTP_TIMEOUT = 30
POLL_INTERVAL_SECONDS = 3
MAX_EXECUTION_SECONDS = 240


def get_snowflake_secret():
    secret_name = os.environ["SNOWFLAKE_SECRET_NAME"]

    response = secrets_client.get_secret_value(
        SecretId=secret_name
    )

    return json.loads(response["SecretString"])


def make_request(url, method, headers, body=None):
    data = None

    if body is not None:
        data = json.dumps(body).encode("utf-8")

    request = urllib.request.Request(
        url=url,
        data=data,
        headers=headers,
        method=method
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=HTTP_TIMEOUT
        ) as response:

            response_body = response.read().decode("utf-8")

            return response.status, (
                json.loads(response_body)
                if response_body else {}
            )

    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8")

        try:
            error_details = json.loads(error_body)
        except json.JSONDecodeError:
            error_details = {"message": error_body}

        raise RuntimeError(
            f"Snowflake HTTP {error.code}: "
            f"{json.dumps(error_details)}"
        ) from error


def lambda_handler(event, context):

    start_time = time.monotonic()

    try:
        # STEP 1: Read credentials
        secret = get_snowflake_secret()

        token = secret["token_secret"]
        account_url = secret["account_url"].rstrip("/")

        if not account_url.startswith("https://"):
            account_url = "https://" + account_url

        # STEP 2: Read Snowflake configuration
        user = os.environ["SNOWFLAKE_USER"]
        role = os.environ["SNOWFLAKE_ROLE"]
        warehouse = os.environ["SNOWFLAKE_WAREHOUSE"]
        database = os.environ["SNOWFLAKE_DATABASE"]
        schema = os.environ["SNOWFLAKE_SCHEMA"]

        # STEP 3: Prepare SQL API request
        api_url = (
            f"{account_url}/api/v2/statements?async=true"
        )

        headers = {
            "Authorization": f"Bearer {token}",
            "X-Snowflake-Authorization-Token-Type":
                "PROGRAMMATIC_ACCESS_TOKEN",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "AWSMedallionSnowflakeLambda/1.0"
        }

        payload = {
            "statement": (
                "CALL "
                "MEDALLION_DB.STAGING."
                "SP_REFRESH_MEDALLION_GOLD();"
            ),
            "warehouse": warehouse,
            "database": database,
            "schema": schema,
            "role": role,
            "timeout": 240
        }

        # STEP 4: Submit stored procedure
        status_code, result = make_request(
            api_url,
            "POST",
            headers,
            payload
        )

        statement_handle = result.get("statementHandle")

        if not statement_handle:
            if status_code == 200:
                return {
                    "status": "SUCCESS",
                    "message": result.get(
                        "message",
                        "Snowflake procedure completed"
                    ),
                    "snowflake_result": result
                }

            raise RuntimeError(
                "Snowflake did not return a statement handle: "
                + json.dumps(result)
            )

        # STEP 5: Determine status endpoint
        status_url = result.get("statementStatusUrl")

        if not status_url:
            status_url = (
                f"{account_url}/api/v2/statements/"
                f"{statement_handle}"
            )
        elif status_url.startswith("/"):
            status_url = account_url + status_url

        # STEP 6: Poll until execution completes
        while True:

            elapsed = time.monotonic() - start_time

            remaining_lambda_time = (
                context.get_remaining_time_in_millis() / 1000
                if context else MAX_EXECUTION_SECONDS
            )

            if (
                elapsed >= MAX_EXECUTION_SECONDS
                or remaining_lambda_time < 15
            ):
                raise TimeoutError(
                    "Timed out waiting for Snowflake execution. "
                    f"Statement handle: {statement_handle}"
                )

            time.sleep(POLL_INTERVAL_SECONDS)

            poll_status, poll_result = make_request(
                status_url,
                "GET",
                headers
            )

            if poll_status == 202:
                continue

            if poll_status == 200:

                return {
                    "status": "SUCCESS",
                    "message": (
                        "Snowflake Silver-to-Gold refresh completed"
                    ),
                    "statement_handle": statement_handle,
                    "snowflake_result": poll_result
                }

            raise RuntimeError(
                "Unexpected Snowflake response: "
                + json.dumps(poll_result)
            )

    except Exception as error:

        print(f"Snowflake Gold refresh failed: {str(error)}")

        raise
