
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
from typing import List, Dict, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
import secrets
import json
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

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10)
)
def fetch_latest_emails(credentials, days: Optional[int] = None) -> List[Dict]:
    """
    Fetch emails with pagination and retry logic.
    If `days` is None, fetch all emails.
    If `days` is provided, fetch emails from the last 'days' days.

    Args:
        credentials: Google OAuth credentials
        days: Number of days to fetch emails for or None to fetch all emails
    """
    try:
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())

        service = build('gmail', 'v1', credentials=credentials)
        user_service = build('oauth2', 'v2', credentials=credentials)
        user_info = user_service.userinfo().get().execute()
        user_email = user_info.get('email')

        query = None
        if days is not None:
            IST = pytz.timezone('Asia/Kolkata')
            now_ist = datetime.now(IST)
            after_ts = int((now_ist - timedelta(days=days)).astimezone(timezone.utc).timestamp())
            query = f"after:{after_ts}"

        emails = []
        next_page_token = None

        while True:
            try:
                list_params = dict(userId='me', maxResults=100, pageToken=next_page_token)
                if query:
                    list_params['q'] = query

                results = service.users().messages().list(**list_params).execute()

                messages = results.get('messages', [])
                if not messages:
                    break

                for msg in messages:
                    try:
                        msg_data = service.users().messages().get(
                            userId='me',
                            id=msg['id'],
                            format='full'
                        ).execute()

                        email = parse_email_message(msg_data, user_email)
                        if email:
                            emails.append(email)

                    except Exception as e:
                        print(f"Error processing message {msg['id']}: {str(e)}")
                        continue

                next_page_token = results.get('nextPageToken')
                if not next_page_token:
                    break

            except Exception as e:
                print(f"Error fetching page: {str(e)}")
                break

        return emails

    except Exception as e:
        print(f"Failed to fetch emails: {str(e)}")
        raise

# @retry(
#     stop=stop_after_attempt(3),
#     wait=wait_exponential(multiplier=1, min=4, max=10)
# )
# def fetch_latest_emails(credentials, days: int = 7, max_results: int = 100) -> List[Dict]:
#     """
#     Fetch emails with pagination, retry logic and error handling

#     Args:
#         credentials: Google OAuth credentials
#         days: Number of days to fetch emails for
#         max_results: Maximum number of emails to fetch
#     """
#     try:
#         if credentials.expired and credentials.refresh_token:
#             credentials.refresh(Request())

#         service = build('gmail', 'v1', credentials=credentials)
#         user_service = build('oauth2', 'v2', credentials=credentials)
#         user_info = user_service.userinfo().get().execute()
#         user_email = user_info.get('email')

#         IST = pytz.timezone('Asia/Kolkata')
#         now_ist = datetime.now(IST)
#         after_ts = int((now_ist - timedelta(days=days)).astimezone(timezone.utc).timestamp())

#         emails = []
#         next_page_token = None

#         while len(emails) < max_results:
#             try:
#                 results = service.users().messages().list(
#                     userId='me',
#                     q=f"after:{after_ts}",
#                     maxResults=min(max_results - len(emails), 100),
#                     pageToken=next_page_token
#                 ).execute()

#                 messages = results.get('messages', [])
#                 if not messages:
#                     break

#                 for msg in messages:
#                     try:
#                         msg_data = service.users().messages().get(
#                             userId='me',
#                             id=msg['id'],
#                             format='full'
#                         ).execute()

#                         email = parse_email_message(msg_data, user_email)
#                         if email:
#                             emails.append(email)
#                     except Exception as e:
#                         print(f"Error processing message {msg['id']}: {str(e)}")
#                         continue

#                 next_page_token = results.get('nextPageToken')
#                 if not next_page_token:
#                     break

#             except Exception as e:
#                 print(f"Error fetching page: {str(e)}")
#                 break

#         return emails

#     except Exception as e:
#         print(f"Failed to fetch emails: {str(e)}")
#         raise

def parse_email_message(msg_data: Dict, user_email: str) -> Optional[Dict]:
    """Helper function to parse email message data"""
    try:
        payload = msg_data.get('payload', {})
        headers = payload.get('headers', [])
        thread_id = msg_data.get('threadId')

        email_info = {
            "id": msg_data.get('id'),
            "thread_id": thread_id,
            "user_email": user_email,
            "subject": None,
            "from": None,
            "to": None,
            "date": None,
            "body": None,
            "labels": msg_data.get('labelIds', []),
            "is_unread": 'UNREAD' in msg_data.get('labelIds', []),
            "has_attachment": bool(msg_data.get('payload', {}).get('parts', []))
        }

        # Extract headers
        for header in headers:
            name = header.get("name", "").lower()
            value = header.get("value", "")
            if name in ["subject", "from", "to", "date"]:
                email_info[name] = value

        # Parse body
        email_info["body"] = extract_email_body(payload)

        return email_info

    except Exception as e:
        print(f"Error parsing message: {str(e)}")
        return None

def extract_email_body(payload: Dict) -> str:
    """Extract email body from payload"""
    try:
        if 'parts' in payload:
            for part in payload['parts']:
                if part.get('mimeType') == 'text/plain':
                    data = part['body'].get('data')
                    if data:
                        return base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
        else:
            data = payload.get('body', {}).get('data')
            if data:
                return base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
        return ""
    except Exception:
        return ""