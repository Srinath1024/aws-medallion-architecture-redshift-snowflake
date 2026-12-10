import os
import json
import urllib.request
import urllib.error
import urllib.parse
import boto3


# ============================================================
# AWS CLIENTS
# ============================================================

secrets_client = boto3.client("secretsmanager")
s3_client = boto3.client("s3")


# ============================================================
# CONFIGURATION
# ============================================================

EXPECTED_HEADER = "product_id,product_name,category,list_price"

DEFAULT_SCOPE = "Files.Read User.Read offline_access"


# ============================================================
# SECRETS MANAGER
# ============================================================

def get_secret(secret_id):
    response = secrets_client.get_secret_value(
        SecretId=secret_id
    )
    return json.loads(response["SecretString"])


def save_secret(secret_id, secret):
    secrets_client.put_secret_value(
        SecretId=secret_id,
        SecretString=json.dumps(secret)
    )
    print("Refresh token rotation saved.")


# ============================================================
# MICROSOFT OAUTH
# ============================================================

def refresh_access_token(secret):

    token_url = (
        "https://login.microsoftonline.com/consumers/"
        "oauth2/v2.0/token"
    )

    form_data = urllib.parse.urlencode({
        "client_id": secret["client_id"],
        "grant_type": "refresh_token",
        "refresh_token": secret["refresh_token"],
        "scope": secret.get("scope", DEFAULT_SCOPE)
    }).encode("utf-8")

    request = urllib.request.Request(
        token_url,
        data=form_data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            token_data = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as e:
        error = e.read().decode("utf-8", errors="replace")
        raise Exception(
            f"Microsoft OAuth failed: HTTP {e.code}: {error}"
        )

    access_token = token_data.get("access_token")

    if not access_token:
        raise Exception("Microsoft did not return an access token.")

    new_refresh_token = token_data.get("refresh_token")

    if new_refresh_token:
        secret["refresh_token"] = new_refresh_token
        save_secret(os.environ["SECRET_ID"], secret)

    print("Microsoft access token obtained successfully.")

    return access_token


# ============================================================
# MICROSOFT GRAPH AUTHENTICATION
# ============================================================

def test_graph_access(access_token):

    url = "https://graph.microsoft.com/v1.0/me/drive"

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json"
        },
        method="GET"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        print("Microsoft Graph authentication successful.")
        print("Drive name:", result.get("name"))
        print("Drive type:", result.get("driveType"))

        return True

    except urllib.error.HTTPError as e:
        error = e.read().decode("utf-8", errors="replace")
        print("Graph authentication failed:", e.code)
        print("Graph response:", error)
        return False


# ============================================================
# ONEDRIVE FILE METADATA
# ============================================================

def get_onedrive_file_metadata(access_token, file_path):

    encoded_path = urllib.parse.quote(
        file_path.strip("/"),
        safe="/"
    )

    metadata_url = (
        "https://graph.microsoft.com/v1.0/me/drive/root:/"
        + encoded_path
    )

    request = urllib.request.Request(
        metadata_url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json"
        },
        method="GET"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            metadata = json.loads(
                response.read().decode("utf-8")
            )

        print("OneDrive metadata retrieved successfully.")
        print("File name:", metadata.get("name"))
        print("File size:", metadata.get("size"))
        print("MIME type:", metadata.get("file", {}).get("mimeType"))

        return metadata

    except urllib.error.HTTPError as e:
        error = e.read().decode("utf-8", errors="replace")
        raise Exception(
            f"OneDrive metadata lookup failed: "
            f"HTTP {e.code}: {error}"
        )


# ============================================================
# ONEDRIVE FILE DOWNLOAD
# ============================================================

def download_onedrive_file(access_token, file_path):

    metadata = get_onedrive_file_metadata(
        access_token,
        file_path
    )

    download_url = metadata.get(
        "@microsoft.graph.downloadUrl"
    )

    if not download_url:
        raise Exception(
            "Microsoft Graph did not return a download URL."
        )

    # The download URL is preauthenticated.
    # Do not send the Microsoft Bearer token to this URL.

    request = urllib.request.Request(
        download_url,
        headers={
            "Accept": "application/octet-stream"
        },
        method="GET"
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content = response.read()

        print("OneDrive file downloaded successfully.")
        print("Downloaded bytes:", len(content))

        return content

    except urllib.error.HTTPError as e:
        raise Exception(
            f"OneDrive content download failed: HTTP {e.code}"
        )


# ============================================================
# CSV ENCODING DETECTION AND VALIDATION
# ============================================================

def get_first_line(decoded_content):

    lines = decoded_content.splitlines()

    if not lines:
        return ""

    return lines[0].strip().lstrip("\ufeff")


def decode_csv(content):

    if not content:
        raise Exception("Downloaded file is empty.")

    print("Downloaded file size:", len(content))
    print("First 32 bytes (hex):", content[:32].hex())

    # Select likely encodings based on BOM.
    if content.startswith(b"\xff\xfe"):
        candidates = ["utf-16", "utf-16-le", "cp1252"]

    elif content.startswith(b"\xfe\xff"):
        candidates = ["utf-16", "utf-16-be", "cp1252"]

    elif content.startswith(b"\xef\xbb\xbf"):
        candidates = ["utf-8-sig", "utf-8", "cp1252"]

    else:
        candidates = ["utf-8-sig"]

        # Try UTF-16 only when byte length is even.
        if len(content) % 2 == 0:
            candidates.extend(["utf-16-le", "utf-16-be"])

        candidates.append("cp1252")

    errors = []

    for encoding in candidates:

        try:
            decoded = content.decode(encoding, errors="strict")

            first_line = get_first_line(decoded)

            print(
                f"Encoding candidate {encoding}: "
                f"header={first_line!r}"
            )

            # Accept an encoding only when the header matches.
            if first_line == EXPECTED_HEADER:
                print("Confirmed CSV encoding:", encoding)
                return decoded

        except UnicodeDecodeError as e:
            errors.append(f"{encoding}: {str(e)}")

    raise Exception(
        "Unable to identify a valid CSV encoding. "
        "No candidate produced the expected CSV header. "
        f"Expected header: {EXPECTED_HEADER}. "
        f"Decoding errors: {'; '.join(errors)}"
    )


def validate_and_normalize_csv(content):

    decoded_content = decode_csv(content)

    lines = decoded_content.splitlines()

    if not lines:
        raise Exception("CSV file contains no rows.")

    first_line = get_first_line(decoded_content)

    if first_line != EXPECTED_HEADER:
        raise Exception(
            f"Unexpected CSV header: {first_line!r}"
        )

    if len(lines) < 2:
        raise Exception(
            "CSV contains headers but no product records."
        )

    normalized_content = decoded_content.encode("utf-8")

    print("CSV validation successful.")
    print("Product data rows:", len(lines) - 1)

    return normalized_content


# ============================================================
# S3 BRONZE UPLOAD
# ============================================================

def upload_to_s3(bucket, s3_key, content):

    s3_client.put_object(
        Bucket=bucket,
        Key=s3_key,
        Body=content,
        ContentType="text/csv; charset=utf-8"
    )

    print("S3 upload successful.")
    print(f"S3 location: s3://{bucket}/{s3_key}")
    print("Uploaded bytes:", len(content))


# ============================================================
# MAIN LAMBDA HANDLER
# ============================================================

def lambda_handler(event, context):

    print("====================================")
    print("Starting OneDrive Products Ingestion")
    print("====================================")

    secret_id = os.environ["SECRET_ID"]
    bucket = os.environ["BUCKET"]
    s3_key = os.environ["S3_KEY"]

    # 1. Read OAuth credentials.
    print("Reading Microsoft credentials...")

    secret = get_secret(secret_id)

    # 2. Refresh access token.
    print("Refreshing Microsoft access token...")

    access_token = refresh_access_token(secret)

    # 3. Validate Graph authentication.
    print("Testing Microsoft Graph access...")

    if not test_graph_access(access_token):
        raise Exception(
            "Microsoft Graph authentication failed."
        )

    # 4. Download OneDrive file.
    file_path = secret.get("file_path", "/products.csv")

    print("Downloading OneDrive file...")

    content = download_onedrive_file(
        access_token,
        file_path
    )

    # 5. Detect encoding and validate CSV.
    print("Validating products CSV...")

    normalized_content = validate_and_normalize_csv(content)

    # 6. Upload to S3 Bronze.
    print("Uploading products to S3 Bronze...")

    upload_to_s3(
        bucket,
        s3_key,
        normalized_content
    )

    print("====================================")
    print("OneDrive Ingestion Completed")
    print("====================================")

    return {
        "statusCode": 200,
        "message": "OneDrive products ingestion completed successfully",
        "source": "Microsoft OneDrive",
        "destination": f"s3://{bucket}/{s3_key}",
        "file_size": len(normalized_content)
    }
