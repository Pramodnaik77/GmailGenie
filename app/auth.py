from fastapi import Request
from fastapi.responses import RedirectResponse
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
import os
import pathlib
from base64 import urlsafe_b64decode
from datetime import datetime, timedelta, timezone
import base64
import pytz
from email.utils import parsedate_to_datetime
from google.oauth2.credentials import Credentials
import httpx
from typing import Optional

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

CLIENT_SECRETS_FILE = str(BASE_DIR / "config" / "credentials.json")

# SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "openid"
]
REDIRECT_URI = "http://localhost:8000/auth/callback"

import json

with open(CLIENT_SECRETS_FILE) as f:
    credentials_data = json.load(f)

flow = Flow.from_client_config(
    client_config=credentials_data,
    scopes=SCOPES
)
flow.redirect_uri = REDIRECT_URI

def get_authorization_url():
    # auth_url, _ = flow.authorization_url(prompt='consent', access_type='offline')
    auth_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )
    return auth_url

def get_user_credentials(code: str):
    flow.fetch_token(code=code)
    credentials = flow.credentials
    return credentials


def fetch_latest_emails(credentials, days=1):
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

    service = build('gmail', 'v1', credentials=credentials)
    user_service = build('oauth2', 'v2', credentials=credentials)
    user_info = user_service.userinfo().get().execute()

    IST = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.now(IST)
    today_ist = now_ist.date()
    user_email = user_info.get('email')

    # Calculate the timestamp for 'days' ago in UTC
    after_ts = int((now_ist - timedelta(days=days)).astimezone(timezone.utc).timestamp())

    query = f"after:{after_ts}"
    results = service.users().messages().list(userId='me', q=query).execute()
    messages = results.get('messages', [])
    emails = []

    for msg in messages:
        msg_data = service.users().messages().get(userId='me', id=msg['id'], format='full').execute()
        payload = msg_data.get('payload', {})
        headers = payload.get('headers', [])
        thread_id = msg_data.get('threadId')
        email_info = {
            "subject": None,
            "from": None,
            "to": None,
            "date": None,
            "body": None,
            "thread_id": thread_id,
            "user_email": user_email
        }

        for header in headers:
            name = header.get("name", "").lower()
            value = header.get("value", "")
            if name == "subject":
                email_info["subject"] = value
            elif name == "from":
                email_info["from"] = value
            elif name == "to":
                email_info["to"] = value
            elif name == "date":
                email_info["date"] = value

        # Optional: Filter emails to only those within the 'days' range (IST)
        if email_info["date"]:
            try:
                dt = parsedate_to_datetime(email_info["date"])
                dt_ist = dt.astimezone(IST)
                if dt_ist < (now_ist - timedelta(days=days)):
                    continue  # Skip emails older than 'days'
            except Exception:
                pass  # If date can't be parsed, include email by default

        body_data = ""
        if 'parts' in payload:
            for part in payload['parts']:
                if part.get('mimeType') == 'text/plain':
                    data = part['body'].get('data')
                    if data:
                        body_data = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
                        break
        else:
            data = payload.get('body', {}).get('data')
            if data:
                body_data = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')

        email_info["body"] = body_data
        emails.append(email_info)

    return emails

# def fetch_latest_emails(credentials):
#     if credentials.expired and credentials.refresh_token:
#         credentials.refresh(Request())
#     service = build('gmail', 'v1', credentials=credentials)
#     user_service = build('oauth2', 'v2', credentials=credentials)
#     user_info = user_service.userinfo().get().execute()
#     # Get IST timezone
#     IST = pytz.timezone('Asia/Kolkata')
#     now_ist = datetime.now(IST)
#     today_ist = now_ist.date()
#     user_email = user_info.get('email')
#     # Fetch emails from last 2 days to be safe
#     after_ts = int((now_ist - timedelta(days=1)).astimezone(timezone.utc).timestamp())

#     query = f"after:{after_ts}"
#     results = service.users().messages().list(userId='me', q=query).execute()
#     messages = results.get('messages', [])
#     emails = []

#     for msg in messages:
#         msg_data = service.users().messages().get(userId='me', id=msg['id'], format='full').execute()
#         payload = msg_data.get('payload', {})
#         headers = payload.get('headers', [])
#         thread_id = msg_data.get('threadId')
#         email_info = {
#             "subject": None,
#             "from": None,
#             "to": None,
#             "date": None,
#             "body": None,
#             "thread_id": thread_id,
#             "user_email": user_email
#         }

#         # Extract headers
#         for header in headers:
#             name = header.get("name", "").lower()
#             value = header.get("value", "")
#             if name == "subject":
#                 email_info["subject"] = value
#             elif name == "from":
#                 email_info["from"] = value
#             elif name == "to":
#                 email_info["to"] = value
#             elif name == "date":
#                 email_info["date"] = value

#         # Parse date header and filter for today (IST)
#         if email_info["date"]:
#             try:
#                 dt = parsedate_to_datetime(email_info["date"])
#                 dt_ist = dt.astimezone(IST)
#                 if dt_ist.date() != today_ist:
#                     continue  # Skip emails not from today (IST)
#             except Exception:
#                 pass  # If date can't be parsed, include it just in case

#         # Extract body content (text/plain preferred)
#         body_data = ""
#         if 'parts' in payload:
#             for part in payload['parts']:
#                 if part.get('mimeType') == 'text/plain':
#                     data = part['body'].get('data')
#                     if data:
#                         body_data = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
#                         break
#         else:
#             data = payload.get('body', {}).get('data')
#             if data:
#                 body_data = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')

#         email_info["body"] = body_data
#         emails.append(email_info)

#     return emails


# async def get_user_email_from_credentials(credentials: Credentials) -> Optional[str]:
#     """
#     Uses the Google OAuth2 credentials to fetch the user's primary email address.
#     Returns None if the email can't be fetched.
#     """
#     try:
#         # Refresh the token if needed
#         if credentials.expired and credentials.refresh_token:
#             credentials.refresh(Request())

#         # Build the OAuth2 API client
#         service = build('oauth2', 'v2', credentials=credentials)

#         # Fetch user info
#         user_info = service.userinfo().get().execute()

#         return user_info.get('email')
#     except Exception as e:
#         print(f"Error retrieving user email: {e}")
#         return None