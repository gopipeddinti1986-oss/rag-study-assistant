import os
from fastapi import HTTPException
from groq import Groq


def ask_llm(prompt):
    """
    Send a prompt to Groq and return the response.
    """

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="AI service is not configured. Set GROQ_API_KEY.")

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2,
    )

    return response.choices[0].message.content


def stream_llm(prompt):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="AI service is not configured. Set GROQ_API_KEY.")

    client = Groq(api_key=api_key)
    stream = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        stream=True,
    )
    for event in stream:
        content = event.choices[0].delta.content
        if content:
            yield content
