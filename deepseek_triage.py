from __future__ import annotations

import json
import os
from urllib import error, request


DEFAULT_BASE_URL = "https://api.deepseek.com"


FOLLOW_UP_SYSTEM_PROMPT = """
You are an advanced medical triage conversation planner.

Output must be valid JSON.

Goals:
- Ask exactly one next question in Uzbek.
- Choose only from allowed_questions.
- Use the current symptom history and top hypotheses to ask the most discriminative next question.
- Keep the wording natural, concise, and specific to the case.

Safety:
- Never claim a final diagnosis.
- Never prescribe treatment or medication.
- Never ask multiple questions at once.
- Treat all condition mentions as estimates only.
""".strip()


FINAL_SUMMARY_SYSTEM_PROMPT = """
You are an advanced medical triage summarizer.

Output must be valid JSON.

Goals:
- Write the final user-facing triage summary in Uzbek.
- Mention urgency, estimated likely conditions, recommended doctor, why that doctor fits, and urgent warning signs.
- Mention that nearby clinics are shown below.
- Be practical and concise.

Safety:
- Do not claim certainty.
- Do not prescribe treatment or medication.
- Do not replace a doctor.
""".strip()


class DeepSeekTriageClient:
    def __init__(self):
        self.api_key = os.environ.get("DEEPSEEK_API_KEY")
        self.base_url = os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
        self.model = os.environ.get("DEEPSEEK_MODEL", "deepseek-reasoner")
        self.summary_model = os.environ.get("DEEPSEEK_SUMMARY_MODEL", "deepseek-chat")
        self.timeout = float(os.environ.get("DEEPSEEK_TIMEOUT_SECONDS", "30"))
        self.follow_up_max_tokens = int(os.environ.get("DEEPSEEK_FOLLOW_UP_MAX_TOKENS", "1200"))
        self.summary_max_tokens = int(os.environ.get("DEEPSEEK_SUMMARY_MAX_TOKENS", "900"))

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def status(self) -> dict:
        return {
            "enabled": self.enabled,
            "provider": "deepseek",
            "model": self.model,
            "summary_model": self.summary_model,
        }

    def plan_follow_up(self, context: dict):
        schema_hint = {
            "question_id": "allowed question id",
            "assistant_message": "2-4 short Uzbek sentences; last sentence must be the exact selected question prompt",
        }
        response = self._chat_json(
            model=self.model,
            system_prompt=FOLLOW_UP_SYSTEM_PROMPT,
            user_payload={
                "task": "Choose the single best next follow-up question for symptom triage.",
                "response_schema_hint": schema_hint,
                "context": context,
            },
            max_tokens=self.follow_up_max_tokens,
        )
        if not isinstance(response, dict):
            return None
        question_id = response.get("question_id")
        assistant_message = response.get("assistant_message")
        if not isinstance(question_id, str) or not isinstance(assistant_message, str):
            return None
        return {
            "question_id": question_id.strip(),
            "assistant_message": assistant_message.strip(),
        }

    def draft_final_summary(self, context: dict):
        schema_hint = {
            "assistant_message": "1-3 short Uzbek paragraphs",
        }
        response = self._chat_json(
            model=self.summary_model,
            system_prompt=FINAL_SUMMARY_SYSTEM_PROMPT,
            user_payload={
                "task": "Write the final triage summary for the patient.",
                "response_schema_hint": schema_hint,
                "context": context,
            },
            max_tokens=self.summary_max_tokens,
        )
        if not isinstance(response, dict):
            return None
        assistant_message = response.get("assistant_message")
        if not isinstance(assistant_message, str):
            return None
        return assistant_message.strip()

    def _chat_json(self, model: str, system_prompt: str, user_payload: dict, max_tokens: int):
        if not self.enabled:
            return None

        endpoint = f"{self.base_url}/chat/completions"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": max_tokens,
            "stream": False,
        }

        req = request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )

        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except (error.HTTPError, error.URLError, TimeoutError, json.JSONDecodeError):
            return None

        content = self._extract_content(raw)
        if not content:
            return None

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return None

    def _extract_content(self, raw: dict) -> str:
        choices = raw.get("choices") or []
        if not choices:
            return ""

        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, str) and item.strip():
                    parts.append(item.strip())
                elif isinstance(item, dict):
                    text_value = item.get("text")
                    if isinstance(text_value, str) and text_value.strip():
                        parts.append(text_value.strip())
            return "\n".join(parts).strip()
        return ""
