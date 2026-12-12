
import requests
import time
import json

# Your Microsoft Entra Application (client) ID
CLIENT_ID = "<Give client ID here>"

# Personal Microsoft account authentication
AUTHORITY = "https://login.microsoftonline.com/consumers"

# Delegated Microsoft Graph permissions
SCOPES = "Files.Read User.Read offline_access"

# Step 1: Request device authorization
device_response = requests.post(
    f"{AUTHORITY}/oauth2/v2.0/devicecode",
    data={
        "client_id": CLIENT_ID,
        "scope": SCOPES
    },
    timeout=30
)

device_response.raise_for_status()
device = device_response.json()

print("\nMicrosoft authentication instructions:\n")
print(device["message"])

interval = device.get("interval", 5)
deadline = time.time() + device.get("expires_in", 900)

# Step 2: Poll for authentication completion
while time.time() < deadline:

    response = requests.post(
        f"{AUTHORITY}/oauth2/v2.0/token",
        data={
            "grant_type":
                "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": CLIENT_ID,
            "device_code": device["device_code"]
        },
        timeout=30
    )

    result = response.json()

    if "access_token" in result:

        refresh_token = result.get("refresh_token")

        if not refresh_token:
            raise RuntimeError(
                "Microsoft did not return a refresh token."
            )

        print("\nAuthentication successful!")

        with open(
            "onedrive_refresh_token.txt",
            "w",
            encoding="utf-8"
        ) as file:
            file.write(refresh_token)

        print("Refresh token saved successfully.")
        print("File: onedrive_refresh_token.txt")

        break

    error = result.get("error")

    if error == "authorization_pending":
        time.sleep(interval)

    elif error == "slow_down":
        interval += 5
        time.sleep(interval)

    else:
        raise RuntimeError(
            json.dumps(result, indent=2)
        )

else:
    raise TimeoutError(
        "Microsoft device authorization expired."
    )
