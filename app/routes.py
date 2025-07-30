from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from google.oauth2.credentials import Credentials
import json
from .auth import get_authorization_url, get_user_credentials, fetch_latest_emails
# from .summarizer import summarize_emails

templates = Jinja2Templates(directory="app/templates")
router = APIRouter()

@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

@router.get("/login")
def login():
    auth_url = get_authorization_url()
    return RedirectResponse(auth_url)

@router.get("/logout")
async def logout(request: Request):
    request.session.clear()  # This removes all session data
    response = RedirectResponse(url="/")  # Redirect to login or homepage
    response.delete_cookie("session")  # Optional: remove session cookie
    return response


@router.get("/auth/callback")
def auth_callback(request: Request, code: str):
    credentials = get_user_credentials(code)
    request.session['credentials'] = credentials.to_json()
    return templates.TemplateResponse("dashboard.html", {"request": request})
    # emails = fetch_latest_emails(credentials)
    # summaries = summarize_emails(emails)
    # print("Fetched Emails:", emails)
    # return templates.TemplateResponse("summary.html", {
    #     "request": request,
    #     "summaries": emails
    # })


# @router.get("/summary", response_class=HTMLResponse)
# def summary(request: Request,  days: int = 1):
#     # ⬇️ Retrieve credentials from session
#     creds_data = request.session.get('credentials')

#     if not creds_data:
#         return RedirectResponse("/login")

#     credentials = Credentials.from_authorized_user_info(json.loads(creds_data))

#     # Fetch and summarize
#     email_list = fetch_latest_emails(credentials, days)
#     # summaries = summarize_emails(emails)
#     return templates.TemplateResponse("summary.html", {
#         "request": request,
#         "emails": email_list
#     })
from fastapi.responses import JSONResponse

@router.get("/summary", response_class=HTMLResponse)
def summary(request: Request, days: int = 1):
    creds_data = request.session.get('credentials')

    if not creds_data:
        # For AJAX, return 401 JSON; for browser, redirect
        if "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"detail": "Not authenticated"}, status_code=401)
        return RedirectResponse("/login")

    credentials = Credentials.from_authorized_user_info(json.loads(creds_data))
    email_list = fetch_latest_emails(credentials, days)

    # If AJAX request, return JSON
    if "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"emails": email_list})

    # Otherwise, render HTML
    return templates.TemplateResponse("summary.html", {
        "request": request,
        "emails": email_list
    })


