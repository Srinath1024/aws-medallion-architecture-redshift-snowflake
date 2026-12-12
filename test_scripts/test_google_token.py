import urllib.request
import urllib.parse
import urllib.error
import json
from getpass import getpass

client_id = input("Google Client ID: ").strip()
client_secret = getpass("Google Client Secret: ").strip()
refresh_token = getpass("Google Refresh Token: ").strip()

url = "https://oauth2.googleapis.com/token"

data = {
    "client_id": client_id,
    "client_secret": client_secret,
    "refresh_token": refresh_token,
    "grant_type": "refresh_token"
}

request = urllib.request.Request(
    url,
    data=urllib.parse.urlencode(data).encode(),
    headers={
        "Content-Type": "application/x-www-form-urlencoded"
    },
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    print("SUCCESS: Google refresh token is working.")
    print("Access token received:", "access_token" in result)
    print("Token type:", result.get("token_type"))
    print("Expires in:", result.get("expires_in"), "seconds")

except urllib.error.HTTPError as e:
    result = json.loads(e.read().decode("utf-8"))
    print("FAILED")
    print("HTTP status:", e.code)
    print("Error:", result.get("error"))
    print("Description:", result.get("error_description"))
