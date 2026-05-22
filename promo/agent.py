from openrouter import OpenRouter
import os

def generate_text(system_prompt: str = None, user_prompt: str = None) -> str | None:
    """Send a prompt to OpenRouter and return the generated text.

    Requires the ``OPENROUTER_API_KEY`` environment variable to be set.

    Args:
        system_prompt: System-level instruction for the model.
        user_prompt: User message with the actual request.

    Returns:
        The model's response text, or ``None`` if the API key is missing
        or the API call fails.
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return None
    try:
        with OpenRouter(api_key=api_key) as client:
            response = client.chat.send(
                model="z-ai/glm-4.5-air:free",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            return response.choices[0].message.content
    except Exception:
        return None
