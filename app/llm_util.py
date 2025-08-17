
from groq import Groq
from typing import Optional
import os
from os.path import join, dirname
from dotenv import load_dotenv

from app.utils import get_system_prompt_for_chat_bot, get_user_prompt_for_chat_bot

load_dotenv(dotenv_path="config/.env")
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
client = Groq(api_key=GROQ_API_KEY)

DEFAULT_MODEL = "llama3-8b-8192"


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
        user_prompt_chat_bot = get_user_prompt_for_chat_bot(prompt.user_input, cached_emails)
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

