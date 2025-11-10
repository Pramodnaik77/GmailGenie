
from groq import Groq
from typing import Optional
import os
from os.path import join, dirname
from dotenv import load_dotenv

from app.utils import get_system_prompt_for_chat_bot, get_user_prompt_for_chat_bot

load_dotenv(dotenv_path="config/.env")
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
client = Groq(api_key=GROQ_API_KEY)

DEFAULT_MODEL = "openai/gpt-oss-20b"

# def classify_query(user_message: str) -> dict:
#     """
#     Classify user query into:
#     - greeting: General hello/good morning messages
#     - info: Information request on emails (e.g., "Any new emails today?")
#     - action: Action on emails (e.g., "Draft a reply to the latest email")
#     - unrelated: Not related to emails at all
#     """
#     prompt = f"""
#     You are an intent classifier for an Email Assistant.
#     Classify the following user query into one of:
#     [greeting, info, action, unrelated].

#     Query: "{user_message}"

#     Respond in JSON with keys: intent and reason.
#     """

#     resp = client.chat.completions.create(
#         model=DEFAULT_MODEL,
#         messages=[
#             {"role": "system", "content": "You are a helpful email assistant."},
#             {"role": "user", "content": prompt}
#         ],
#         temperature=0.2,
#     )

#     # Extract text safely
#     result_text = resp.choices[0].message.content
#     # Simple safe eval (can use json.loads if strictly JSON)
#     try:
#         result = eval(result_text)
#     except:
#         result = {"intent": "unrelated", "reason": "Parsing failed"}

#     return result
def classify_query(user_message: str) -> dict:
    """
    Classify user query into:
    - greeting: General hello/good morning messages
    - info: Requests about the user's emails (e.g., "Any new emails?")
    - action: Requests to act on emails (e.g., "Draft a reply")
    - unrelated: Not related to emails at all
    """

    prompt = f"""
    You are an intent classifier for an Email Assistant.

    ONLY classify the user's query into one of these four intents:
    [greeting, info, action, unrelated].

    Definitions:
    - greeting: Simple greetings or salutations (e.g., "Hi", "Good morning").
    - info: Questions or requests about the user's emails (e.g., "Any new emails?", "Show unread emails").
    - action: Instructions to perform an action on emails (e.g., "Draft a reply to the latest email", "Mark all as read").
    - unrelated: Anything NOT related to the user's emails (e.g., general knowledge questions, personal questions).

    VERY IMPORTANT:
    - If the query is not about the user's emails, mark it as "unrelated".
    - DO NOT classify generic knowledge questions as "info".
    - Always respond STRICTLY in JSON format: {{"intent": "<intent>", "reason": "<brief explanation>"}}.

    User query: "{user_message}"
    """

    resp = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {"role": "system", "content": "You are a strict email intent classifier."},
            {"role": "user", "content": prompt}
        ],
        temperature=0,
    )

    # Extract text safely
    result_text = resp.choices[0].message.content.strip()
    import json
    try:
        result = json.loads(result_text)
    except:
        result = {"intent": "unrelated", "reason": "Parsing failed or invalid JSON"}

    return result


def call_llm(prompt: str,
             model: str = DEFAULT_MODEL,
             temperature: float = 0.7,
             max_tokens: int = 1024,
             stream: bool = False,
             cached_emails: list = []) -> str:
    """
    Generic helper to call Groq LLMs.

    Args:
        prompt (str): The user prompt to send to the model.
        model (str): The model name to use.
        temperature (float): Controls creativity.
        max_tokens (int): Max tokens for output.
        stream (bool): Whether to use streaming mode.

    Returns:
        str: The generated text from the LLM.
    """
    if stream:
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_completion_tokens=max_tokens,
            stream=True
        )

        result = ""
        for chunk in completion:
            result += chunk.choices[0].delta.content or ""
        return result

    else:
        system_prompt_chat_bot = get_system_prompt_for_chat_bot()
        user_prompt_chat_bot = get_user_prompt_for_chat_bot(prompt, cached_emails)
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt_chat_bot},           # e.g., "You are an AI email assistant..."
                {"role": "user", "content": user_prompt_chat_bot}
            ],
            temperature=temperature,
            max_completion_tokens=max_tokens
        )
        return completion.choices[0].message.content.strip()

