# import json
# import os
# from groq import AsyncGroq
# from app.utils import get_system_prompt, get_user_prompt
# from dotenv import load_dotenv
# load_dotenv()

# api_key = os.getenv("GROQ_API_KEY")
# groq_client = AsyncGroq(api_key=api_key)

# async def summarize_emails(email_list: list[dict]) -> list[dict]:
#     messages = [
#         {"role": "system", "content": get_system_prompt()},
#         {"role": "user", "content": get_user_prompt(email_list)},
#     ]

#     response = await groq_client.chat.completions.create(
#         model="llama3-70b-8192",
#         messages=messages
#     )

#     raw_output = response.choices[0].message.content.strip()

#     try:
#         summary_json = json.loads(raw_output)
#         return summary_json
#     except json.JSONDecodeError:
#         raise ValueError(f"Failed to parse JSON from LLM response:\n{raw_output}")
