"""
Translation System for SOC-PANIC Digital
"""

import json
from typing import Dict, Optional


class ChangelogTranslator:
    """Translate changelog entries using Gemini or manual fallback"""

    def __init__(self, api_key: Optional[str] = None, model_name: str = 'gemini-2.0-flash'):
        self.api_key = api_key
        self.model_name = model_name
        self.model = None

        if api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=api_key)
                self.model = genai.GenerativeModel(model_name)
            except Exception:
                pass

    def translate_changelog(self, data: Dict) -> Dict:
        if self.model:
            try:
                prompt = f"Translate this changelog JSON from English to German. Keep JSON structure. Translate title, section names, and items.\n\n{json.dumps(data)}"
                response = self.model.generate_content(prompt)
                text = response.text.strip()
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0].strip()
                return json.loads(text)
            except Exception:
                pass
        
        # Manual fallback (minimal for this iteration)
        return data
