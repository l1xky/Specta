# Save as commands/<your_command>/api.py
# Format: cc|mm|yy|cvv
#
# async def check(card: str, proxy=None) -> dict:
#     return {"status": "approved"|"declined"|"error"|"CHARGED"|"LIVE"|"DEAD"|..., "message": "..."}

async def check(card: str, proxy=None) -> dict:
    cc, mm, yy, cvv = card.strip().split("|")
    # Your API logic here (use proxy if needed)
    return {"status": "approved", "message": "OK"}
