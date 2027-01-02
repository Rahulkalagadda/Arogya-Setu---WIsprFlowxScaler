from fastapi import APIRouter
from ..services.ai_service import _get_ai_groq_client
from ..utils.exceptions import BadRequestError, ExternalServiceError, ServiceUnavailableError
from pydantic import BaseModel
from ..config.settings import get_settings

router = APIRouter()


class TranslationRequest(BaseModel):
    text: str
    target_language: str


@router.post("/translate")
async def translation_endpoint(request: TranslationRequest):
    if not request.text or not request.text.strip():
        raise BadRequestError("Text to translate cannot be empty.")

    groq_client = _get_ai_groq_client()
    if not groq_client:
        raise ServiceUnavailableError(
            "GROQ_API_KEY not set — translation service is unavailable.",
            error_code="LLM_NOT_CONFIGURED",
        )

    prompt = f"""
    Translate the following text into simple, easy-to-understand {request.target_language}.
    Avoid complex grammar. The target audience is rural people in India.
    Text: {request.text}
    """

    try:
        response = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=get_settings().AI_MODEL,
        )
    except Exception as exc:
        raise ExternalServiceError(
            f"Upstream translation provider failed: {exc.__class__.__name__}."
        ) from exc

    return {"translated_text": response.choices[0].message.content}
