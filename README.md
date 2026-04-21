# CareRoute AI MVP

CareRoute AI is a no-dependency prototype for a symptom triage navigator.
It does not diagnose disease. It collects symptoms, asks follow-up questions,
estimates urgency, recommends the right doctor type, uses DeepSeek for
LLM-enhanced follow-up/final explanations when configured, and suggests nearby
clinics from Google Maps Places API with a demo fallback.

## What the MVP includes

- Uzbek-first symptom chat flow
- Hypothesis-driven adaptive question engine
- Safety-first urgency classification
- Estimated possible-condition ranking
- Doctor specialty recommendation
- Google Maps-backed clinic ranking by city or browser location
- Optional DeepSeek LLM layer for adaptive question wording and final summary
- Pure Python server with static HTML/CSS/JS frontend

## Safety scope

- This is a hackathon MVP, not a medical device
- It is designed for triage and routing, not diagnosis
- It may show possible conditions as estimates, but they are not final diagnoses
- Red-flag symptoms are escalated to emergency care
- Drug prescriptions and treatment plans are intentionally excluded

## Run locally

```bash
export DEEPSEEK_API_KEY=your_key_here
export DEEPSEEK_MODEL=deepseek-reasoner
export DEEPSEEK_SUMMARY_MODEL=deepseek-chat
export GOOGLE_MAPS_API_KEY=your_key_here
python3 app.py
```

Then open [http://localhost:8000](http://localhost:8000).

## Notes

- No external dependencies are required
- `DEEPSEEK_API_KEY` enables the DeepSeek triage layer
- Optional: set `DEEPSEEK_MODEL` and `DEEPSEEK_SUMMARY_MODEL`
- Default reasoning model is `deepseek-reasoner`, default summary model is `deepseek-chat`
- Enable Google Places API for your Google Cloud project and set `GOOGLE_MAPS_API_KEY`
- If `GOOGLE_MAPS_API_KEY` is set, clinic results come from Google Maps Places API
- Clinic results use a demo dataset in [`data/clinics.json`](/Users/baxrom/ish_full/med/vorislar/data/clinics.json)
- The triage logic lives in [`triage_engine.py`](/Users/baxrom/ish_full/med/vorislar/triage_engine.py)
