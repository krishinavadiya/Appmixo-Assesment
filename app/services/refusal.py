from app.config import MAX_DISTANCE

def should_refuse(hits):
    if not hits: return True, "No relevant documentation was retrieved."
    best = min(h["distance"] for h in hits)
    if best > MAX_DISTANCE: return True, f"Retrieved content was below the relevance threshold ({best:.3f})."
    return False, ""
