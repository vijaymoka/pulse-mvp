# app/classifier.py
from typing import Literal, TypedDict


class Classification(TypedDict):
    topic: str
    sentiment: Literal["positive", "neutral", "negative"]
    emotion: str
    intensity: int


def classify_issue(text: str) -> Classification:
    t = text.lower()

    # --- Topic detection (very rough, MVP only) ---
    if any(w in t for w in ["road", "traffic", "pothole", "jam"]):
        topic = "roads_traffic"
    elif any(w in t for w in ["water", "drinking", "supply", "tank"]):
        topic = "water"
    elif any(w in t for w in ["job", "unemploy", "salary"]):
        topic = "jobs"
    elif any(w in t for w in ["garbage", "trash", "clean", "sanitation"]):
        topic = "garbage_sanitation"
    elif any(w in t for w in ["safety", "crime", "theft", "harass"]):
        topic = "safety_crime"
    elif any(w in t for w in ["price", "inflation", "expensive", "costly"]):
        topic = "prices_cost_of_living"
    else:
        topic = "other"

    # --- Sentiment & emotion intensity ---
    negative_words = ["bad", "worst", "hate", "angry", "useless", "corrupt", "terrible"]
    positive_words = ["good", "great", "nice", "happy", "thanks", "improve", "awesome"]

    neg_hits = sum(1 for w in negative_words if w in t)
    pos_hits = sum(1 for w in positive_words if w in t)

    if neg_hits > pos_hits:
        sentiment = "negative"
        emotion = "anger" if neg_hits >= 2 else "frustration"
        intensity = min(100, 40 + neg_hits * 20)
    elif pos_hits > neg_hits:
        sentiment = "positive"
        emotion = "satisfaction"
        intensity = min(100, 30 + pos_hits * 15)
    else:
        sentiment = "neutral"
        emotion = "neutral"
        intensity = 40

    return {
        "topic": topic,
        "sentiment": sentiment,
        "emotion": emotion,
        "intensity": intensity,
    }
