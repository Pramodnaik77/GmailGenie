def get_system_prompt():
    return (
        "You are a helpful assistant that summarizes Gmail messages clearly and concisely. "
        "Categorize emails as 'Critical', 'Important', or 'Other'."
    )

def get_user_prompt(email_list):
    prompt = f"""
        You are an assistant that summarizes and categorizes Gmail messages.

        Instructions:
        - Classify each email into one of: "Critical", "Important", or "Other".
        - Provide a short and clear summary of each email.
        - Return the result strictly as a JSON array in the following format:

        [
        {{
            "subject": "...",
            "from": "...",
            "category": "Critical/Important/Other",
            "summary": "..."
        }},
        ...
        ]

        Input:
        The following emails are provided. Each email is separated by "#$##".

        Emails:
        {email_list}
        """
    return prompt