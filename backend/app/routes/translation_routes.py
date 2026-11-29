from fastapi import APIRouter
from ..services.ai_service import _get_ai_groq_client
from pydantic import BaseModel
from ..config.settings import get_settings

router = APIRouter()


class TranslationRequest(BaseModel):
    text: str
    target_language: str


@router.post("/translate")
async def translation_endpoint(request: TranslationRequest):
    groq_client = _get_ai_groq_client()
    if not groq_client:
        return {
            "translated_text": f"{request.text} (GROQ_API_KEY not set — translation unavailable)",
            "key_missing": True,
        }

    prompt = f"""
    Translate the following text into simple, easy-to-understand {request.target_language}.
    Avoid complex grammar. The target audience is rural people in India.
    Text: {request.text}
    """

    response = groq_client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model=get_settings().AI_MODEL,
    )

    return {"translated_text": response.choices[0].message.content}
