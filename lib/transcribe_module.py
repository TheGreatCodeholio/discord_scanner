import io
import requests
from typing import Optional


def transcribe_audio_bytes(
        audio_bytes: bytes,
        *,
        base_url: str,
        api_key: str,
        model: str = "tiny",
        filename: str = "audio.wav",
        mime_type: str = "audio/wav",
        language: Optional[str] = None,
        timeout: float = 60.0,
) -> str:
    """
    Send audio bytes to an OpenAI-compatible /audio/transcriptions endpoint.

    Args:
        audio_bytes: Raw audio file bytes.
        base_url: Base API URL, e.g. "https://api.openai.com/v1" or "http://localhost:8000/v1"
        api_key: Bearer token for Authorization header.
        model: Transcription model name.
        filename: Filename presented in multipart upload.
        mime_type: MIME type for uploaded audio.
        language: Optional BCP-47 / ISO code hint, e.g. "en".
        timeout: Request timeout in seconds.

    Returns:
        Transcript text as string.

    Raises:
        RuntimeError: On network/API/format errors.
    """
    url = f"{base_url.rstrip('/')}/v1/audio/transcriptions"

    files = {
        "file": (filename, io.BytesIO(audio_bytes), mime_type),
    }
    data = {"model": model}
    if language:
        data["language"] = language

    headers = {
        "Authorization": f"Bearer {api_key}",
    }

    try:
        resp = requests.post(
            url,
            headers=headers,
            files=files,
            data=data,
            timeout=timeout,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        raise RuntimeError(f"Transcription request failed: {e}") from e

    # OpenAI-style responses typically return {"text": "..."}
    try:
        payload = resp.json()
    except ValueError as e:
        raise RuntimeError(f"Invalid JSON response: {resp.text[:500]}") from e

    text = payload.get("text")
    if not isinstance(text, str):
        raise RuntimeError(f"Unexpected transcription response format: {payload}")

    return text
