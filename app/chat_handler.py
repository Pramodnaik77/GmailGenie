from typing import List, Dict, Optional
from datetime import datetime, timedelta
from .auth import fetch_latest_emails
from email.utils import parsedate_to_datetime

class ChatHandler:
    def __init__(self):
        self.email_cache: Dict[str, Dict] = {}
        self.cache_duration = timedelta(minutes=5)

    async def process_query(self, query: str, user_id: str, credentials) -> Dict:
        """
        Process a chat query about emails.

        Args:
            query (str): The user's query
            user_id (str): The user's ID
            credentials: The user's Google credentials

        Returns:
            Dict: Response containing answer and relevant emails
        """
        try:
            if not query.strip():
                return {
                    "type": "error",
                    "message": "Please enter a message"
                }

            emails = await self._get_cached_emails(user_id, credentials)
            relevant_emails = self._find_relevant_emails(query, emails)

            response = {
                "type": "response",
                "success": True,
                "response": self._generate_response(query, relevant_emails),
                "relevant_emails": relevant_emails[:3]
            }

            return response

        except Exception as e:
            print(f"Error processing query: {str(e)}")
            return {
                "type": "error",
                "message": "Sorry, I couldn't process your request. Please try again."
            }

    async def _get_cached_emails(self, user_id: str, credentials) -> List[Dict]:
        """Get emails from cache or fetch new ones"""
        now = datetime.now()

        if user_id in self.email_cache:
            cache_data = self.email_cache[user_id]
            if now - cache_data["timestamp"] < self.cache_duration:
                return cache_data["emails"]

        # Fetch fresh emails
        emails = fetch_latest_emails(credentials)

        # Update cache
        self.email_cache[user_id] = {
            "emails": emails,
            "timestamp": now
        }

        return emails

    def _find_relevant_emails(self, query: str, emails: List[Dict]) -> List[Dict]:
        """Find emails relevant to the given query"""
        query_terms = set(query.lower().split())
        relevant = []

        for email in emails:
            score = 0
            email_text = f"{email.get('subject', '')} {email.get('from', '')} {email.get('body', '')}".lower()

            for term in query_terms:
                if term in email_text:
                    score += 1

            if score > 0:
                relevant.append(email)

        return sorted(relevant, key=lambda x: x.get('date', ''), reverse=True)

    def _generate_response(self, query: str, emails: List[Dict]) -> str:
        """Generate a human-friendly response"""
        if not emails:
            return "I couldn't find any relevant emails for your query."

        response = f"I found {len(emails)} relevant emails. "
        if len(emails) > 0:
            latest = emails[0]
            response += f"The most recent one is from {latest.get('from', 'unknown')} "
            response += f"about '{latest.get('subject', 'no subject')}'."

        return response