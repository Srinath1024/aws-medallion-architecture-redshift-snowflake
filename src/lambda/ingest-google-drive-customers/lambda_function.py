
import boto3
import urllib.request
import urllib.parse
import urllib.error
import json
import os
import csv
import io

secrets = boto3.client("secretsmanager")
s3 = boto3.client("s3")


def lambda_handler(event, context):

    # 1. Read Google credentials
    secret = secrets.get_secret_value(
        SecretId=os.environ["SECRET_ID"]
    )
    config = json.loads(secret["SecretString"])

    # 2. Exchange refresh token for access token
    token_request = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode({
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "refresh_token": config["refresh_token"],
            "grant_type": "refresh_token"
        }).encode(),
        headers={
            "Content-Type": "application/x-www-form-urlencoded"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(
            token_request, timeout=30
        ) as response:
            token_result = json.loads(response.read())

    except urllib.error.HTTPError as e:
        error_body = e.read().decode(
            "utf-8", errors="replace"
        )

        try:
            details = json.loads(error_body)
            error_code = details.get("error", "unknown")
            description = details.get(
                "error_description", "No description"
            )
        except json.JSONDecodeError:
            error_code = "unknown"
            description = "Unable to parse response"

        raise Exception(
            f"Google OAuth failed: HTTP {e.code}, "
            f"{error_code}: {description}"
        )

    access_token = token_result["access_token"]

    # 3. Download CSV from Google Drive
    file_id = urllib.parse.quote(
        config["file_id"], safe=""
    )

    download_url = (
        f"https://www.googleapis.com/drive/v3/files/"
        f"{file_id}?alt=media"
    )

    download_request = urllib.request.Request(
        download_url,
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    with urllib.request.urlopen(
        download_request, timeout=30
    ) as response:
        content = response.read()

    # 4. Validate CSV
    csv_text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(csv_text))

    expected_columns = [
        "customer_id",
        "customer_name",
        "email",
        "city",
        "created_date"
    ]

    if reader.fieldnames != expected_columns:
        raise ValueError(
            f"Unexpected CSV columns: {reader.fieldnames}"
        )

    rows = list(reader)

    if not rows:
        raise ValueError("Customers CSV is empty")

    # 5. Upload to S3 Bronze
    s3.put_object(
        Bucket=os.environ["BUCKET"],
        Key=os.environ["S3_KEY"],
        Body=content,
        ContentType="text/csv"
    )

    # 6. Return execution result
    return {
        "status": "SUCCESS",
        "source": "Google Drive",
        "records": len(rows),
        "s3_key": os.environ["S3_KEY"]
    }
