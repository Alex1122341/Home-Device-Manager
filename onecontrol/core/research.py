"""Optional protocol triage against a small curated public reference list."""

import argparse
import json
import os
import httpx
from .discovery import SERVICES

GUIDES = {
    "Cast": "https://www.home-assistant.io/integrations/cast/",
    "AndroidTV": "https://www.home-assistant.io/integrations/androidtv_remote/",
    "HomeKit": "https://www.home-assistant.io/integrations/homekit_controller/",
    "Matter": "https://www.home-assistant.io/integrations/matter/",
    "IPP": "https://www.home-assistant.io/integrations/ipp/",
    "AirPlay": "https://www.home-assistant.io/integrations/apple_tv/",
    "AppleMobile": "https://support.apple.com/guide/devices-windows/welcome/windows",
}
PROVIDERS = {
    "local": "http://127.0.0.1:11434/api/chat",
    "cloud": "https://api.openai.com/v1/chat/completions",
}


def advise(service, provider="offline", model=None, *, consent=False, transport=None):
    if service not in GUIDES:
        return {"status": "unsupported"}
    if provider == "offline":
        return {"status": "reference", "source": GUIDES[service]}
    if provider not in PROVIDERS or not model:
        raise ValueError("Select a provider and model")
    headers = {}
    if provider == "cloud":
        if not consent:
            raise PermissionError("Explicit cloud opt-in required")
        headers["Authorization"] = "Bearer " + os.environ["OPENAI_API_KEY"]
    # Only the allowlisted protocol label and published references cross this boundary.
    prompt = (
        "Which public integration document would you check for the advertised service "
        + next(key for key, (label, _) in SERVICES.items() if label == service)
        + "? Return just one label from the following index, or unknown. "
        + json.dumps(GUIDES)
    )
    with httpx.Client(transport=transport, trust_env=False, timeout=120) as client:
        response = client.post(
            PROVIDERS[provider],
            headers=headers,
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                **(
                    {
                        "stream": False,
                        "think": False,
                        "format": {"type": "string", "enum": [*GUIDES, "unknown"]},
                        "options": {"temperature": 0, "num_predict": 20},
                    }
                    if provider == "local"
                    else {}
                ),
            },
        )
        response.raise_for_status()
        data = response.json()
        try:
            label = (data if provider == "local" else data["choices"][0])["message"][
                "content"
            ]
        except (KeyError, IndexError, TypeError):
            return {"status": "unconfirmed"}
    if isinstance(label, str) and label.startswith('"'):
        try:
            label = json.loads(label)
        except ValueError:
            return {"status": "unconfirmed"}
    if not isinstance(label, str) or label.strip() != service:
        return {"status": "unconfirmed"}
    return {"status": "suggested", "source": GUIDES[service]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("service", choices=GUIDES)
    parser.add_argument(
        "--provider", choices=["offline", *PROVIDERS], default="offline"
    )
    parser.add_argument("--model")
    parser.add_argument("--allow-cloud", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            advise(args.service, args.provider, args.model, consent=args.allow_cloud)
        )
    )
