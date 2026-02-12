"""
Singleton LLM setup for Google Gemini via Vertex AI.
On Cloud Run, authentication uses the service account's Application Default Credentials.
Locally, run `gcloud auth application-default login` first.
"""

import json
import re

from langchain_google_vertexai import ChatVertexAI
from langchain_core.prompts import ChatPromptTemplate

from utils.config import MODEL, GCP_PROJECT_ID, GCP_LOCATION

_model_instance = None


def get_model() -> ChatVertexAI:
    """Return the singleton ChatVertexAI model instance."""
    global _model_instance
    if _model_instance is None:
        if not GCP_PROJECT_ID:
            raise ValueError(
                "GCP_PROJECT_ID not found. Set it in your .env file or environment."
            )
        _model_instance = ChatVertexAI(
            model_name=MODEL,
            project=GCP_PROJECT_ID,
            location=GCP_LOCATION,
            temperature=0,
        )
    return _model_instance


def call_llm(system_prompt: str, user_message: str) -> str:
    """
    Call the LLM with a system prompt and user message.
    Returns the raw text response.
    """
    llm = get_model()
    prompt = ChatPromptTemplate.from_messages([
        ("system", "{system}"),
        ("human", "{user}"),
    ])
    chain = prompt | llm
    response = chain.invoke({"system": system_prompt, "user": user_message})
    return response.content


def call_llm_json(system_prompt: str, user_message: str) -> dict:
    """
    Call the LLM and parse the response as JSON.
    Handles markdown code fences and extra text around JSON.
    """
    raw = call_llm(system_prompt, user_message)
    return parse_json_response(raw)


def parse_json_response(raw: str) -> dict:
    """
    Extract a JSON object from an LLM response.
    Handles ```json fences, extra text before/after the JSON,
    trailing commas, and other common LLM JSON quirks.
    """
    text = raw.strip()

    # Strip all markdown code fences (can appear anywhere, not just start/end)
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = text.strip()

    # Find JSON object boundaries
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"No JSON object found in LLM response: {text[:300]}")

    json_str = text[start : end + 1]

    # Try direct parse first
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # Fix common issues: trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", json_str)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Fix: single quotes instead of double quotes
    cleaned2 = json_str.replace("'", '"')
    try:
        return json.loads(cleaned2)
    except json.JSONDecodeError:
        pass

    # Fix: comments (// or /* */)
    cleaned3 = re.sub(r"//.*?$", "", json_str, flags=re.MULTILINE)
    cleaned3 = re.sub(r"/\*.*?\*/", "", cleaned3, flags=re.DOTALL)
    cleaned3 = re.sub(r",\s*([}\]])", r"\1", cleaned3)
    try:
        return json.loads(cleaned3)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Failed to parse JSON from LLM response after cleanup attempts. "
            f"Error: {e}. Raw JSON (first 500 chars): {json_str[:500]}"
        )
