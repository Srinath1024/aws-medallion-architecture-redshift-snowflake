from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly"
]

flow = InstalledAppFlow.from_client_secrets_file(
    "google_oauth_client.json",
    SCOPES
)

credentials = flow.run_local_server(
    host="localhost",
    port=0,
    access_type="offline",
    prompt="consent"
)

if not credentials.refresh_token:
    raise RuntimeError(
        "No refresh token received. Please authorize again."
    )

print("\nGoogle authentication successful!")
print("Client ID:", credentials.client_id)
print("Refresh token generated successfully.")

with open("google_refresh_token.txt", "w") as f:
    f.write(credentials.refresh_token)

print("Refresh token saved to google_refresh_token.txt")
