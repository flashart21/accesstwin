"""Settings, read from the environment (or a local .env file that is never committed)."""

import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

# Model that plays the visitors. Haiku is cheap and fast; switch to "claude-sonnet-5-5" if a visitor behaves oddly.
MODEL = os.getenv("ACCESSTWIN_MODEL", "claude-haiku-5-5")
EFFORT = os.getenv("ACCESSTWIN_EFFORT", "low")
MAX_STEPS = int(os.getenv("ACCESSTWIN_MAX_STEPS", "25"))
# Optional path to a Chromium binary (leave empty to use the one installed by `playwright install chromium`).
CHROMIUM_PATH = os.getenv("ACCESSTWIN_CHROMIUM", "")
