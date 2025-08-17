# import secrets
# from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect, Depends
# from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
# from fastapi.templating import Jinja2Templates
# from google.oauth2.credentials import Credentials
# import json
# from typing import Optional

# from app.llm_util import call_llm
# from app.models import UserQuery
# from .auth import get_authorization_url, get_user_credentials, fetch_latest_emails
# from .websocket_handler import WebSocketManager
# from .chat_handler import ChatHandler
# from google.auth.transport.requests import Request as GoogleRequest
# templates = Jinja2Templates(directory="app/templates")
# router = APIRouter()

# @router.get("/", response_class=HTMLResponse)
# def home(request: Request):
#     # Check if credentials are present in session
#     creds = request.session.get("credentials")
#     if creds:
#         # User is logged in, show dashboard
#         return RedirectResponse("/dashboard")
#     else:
#         # Not logged in, show landing page
#         return templates.TemplateResponse("home.html", {"request": request})

# @router.get("/login")
# def login():
#     auth_url = get_authorization_url()
#     return RedirectResponse(auth_url)

# @router.get("/logout")
# async def logout(request: Request):
#     request.session.clear()  # This removes all session data
#     response = RedirectResponse(url="/")  # Redirect to login or homepage
#     response.delete_cookie("session")  # Optional: remove session cookie
#     return response


# @router.get("/auth/callback")
# def auth_callback(request: Request, code: str):
#     credentials = get_user_credentials(code)

#     request.session["loggedin"] = True
#     request.session["credentials"] = credentials.to_json()

#     email_list = fetch_latest_emails(credentials, 30)
#     request.session['emails_cache'] = email_list

#     response = RedirectResponse(url="/dashboard")
#     return response

# @router.get("/dashboard", response_class=HTMLResponse)
# def dashboard(request: Request):
#     # Check if user is authenticated
#     creds = request.session.get("credentials")
#     # if not creds:
#     #     return RedirectResponse("/login")
#     return templates.TemplateResponse("dashboard.html", {"request": request})

# from fastapi.responses import JSONResponse

# @router.get("/summary", response_class=HTMLResponse)
# def summary(request: Request, days: int = 1):
#     creds_data = request.session.get('credentials')

#     if not creds_data:
#         # For AJAX, return 401 JSON; for browser, redirect
#         if "application/json" in request.headers.get("accept", ""):
#             return JSONResponse({"detail": "Not authenticated"}, status_code=401)
#         return RedirectResponse("/login")

#     credentials = Credentials.from_authorized_user_info(json.loads(creds_data))
#     email_list = fetch_latest_emails(credentials, days)

#     # If AJAX request, return JSON
#     if "application/json" in request.headers.get("accept", ""):
#         return JSONResponse({"emails": email_list})

#     # Otherwise, render HTML
#     return templates.TemplateResponse("summary.html", {
#         "request": request,
#         "emails": email_list
#     })



# @router.post("/processUserData/")
# async def process_user_data(
#     request: Request,
#     user_input: UserQuery # Reuse your existing validator
# ):
#     # if not credentials:
#     #     raise HTTPException(status_code=401, detail="Unauthorized")

#     #get cached emails
#     emails = request.session.get('emails_cache', [])

#     # Use emails as context + user_input to create AI response
#     response_text = call_llm(prompt=user_input, cached_emails=emails)

#     return {"response": response_text}

import json
import secrets
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from google.oauth2.credentials import Credentials

from app.auth import get_authorization_url, get_user_credentials, fetch_latest_emails
from app.llm_util import call_llm
from app.models import UserQuery
from email.utils import parsedate_to_datetime
from datetime import datetime, timedelta, timezone

templates = Jinja2Templates(directory="app/templates")
router = APIRouter()

# Session dependency (reads session dict from request.state)
def get_session(request: Request):
    return request.state.session


@router.get("/", response_class=HTMLResponse)
def home(request: Request, session=Depends(get_session)):
    creds = session.get("credentials")
    if creds:
        return RedirectResponse("/dashboard")
    return templates.TemplateResponse("home.html", {"request": request})


@router.get("/login")
def login():
    auth_url = get_authorization_url()
    return RedirectResponse(auth_url)


@router.get("/logout")
async def logout(request: Request, session=Depends(get_session)):
    session.clear()
    response = RedirectResponse(url="/")
    response.delete_cookie("session_id")
    return response


@router.get("/auth/callback")
def auth_callback(request: Request, code: str, session=Depends(get_session)):
    credentials = get_user_credentials(code)
    session["credentials"] = credentials.to_json()

    email_list = fetch_latest_emails(credentials)
    session['emails_cache'] = email_list

    return RedirectResponse(url="/dashboard")


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, session=Depends(get_session)):
    creds = session.get("credentials")
    if not creds:
        return RedirectResponse("/login")
    return templates.TemplateResponse("dashboard.html", {"request": request})


@router.get("/summary", response_class=HTMLResponse)
def summary(request: Request, days: int = 1, session=Depends(get_session)):
    creds_data = session.get('credentials')
    if not creds_data:
        if "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"detail": "Not authenticated"}, status_code=401)
        return RedirectResponse("/login")

    # Get all emails from cache
    cached_emails = session.get('emails_cache', [])
    unread_emails_count = 0
    unread_emails = []
    # If days is None, return all (no filtering)
    if days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        filtered_emails = []
        for email in cached_emails:
            date_str = email.get("date")
            if email.get("is_unread", True):
                unread_emails_count += 1
                unread_emails.append(email)
            if date_str:
                try:
                    email_dt = parsedate_to_datetime(date_str)
                    if email_dt >= cutoff:
                        filtered_emails.append(email)
                except Exception as e:
                    print(f"Could not parse date '{date_str}': {e}")
        email_list = filtered_emails
    else:
        email_list = cached_emails

    # Respond as JSON or render HTML
    if "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"emails": email_list, "total_emails": len(email_list), "unread_emails_count": unread_emails_count, "unread_emails": unread_emails})
    return templates.TemplateResponse("summary.html", {"request": request, "emails": email_list, "total_emails": len(email_list), "unread_emails_count": unread_emails_count, "unread_emails": unread_emails})


@router.post("/processUserData/")
async def process_user_data(request: Request, user_input: UserQuery, session=Depends(get_session)):
    emails = session.get('emails_cache', [])
    response_text = call_llm(prompt=user_input, cached_emails=emails)
    return {"response": response_text}
