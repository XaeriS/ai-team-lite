"""Shared by the phone tests and the live check."""
CARD = {"title": "Run a command", "who": "Developer", "tool": "Bash", "details": "pip install rich",
        "what": "Installs a package.", "risk": "medium", "grant": "g1"}


def buttons(message: dict) -> list[str]:
    return [b["callback_data"] for row in message["reply_markup"]["inline_keyboard"] for b in row]
