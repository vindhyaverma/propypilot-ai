from html import escape


def twiml(message: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(message)}</Message></Response>"""

