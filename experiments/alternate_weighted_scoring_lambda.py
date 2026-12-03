"""Compatibility import for the retired alternate Lambda scorer.

The old implementation asked Gemini for numerical ATS scores. Deploy the
canonical root ``lambda_function.lambda_handler`` instead; it extracts cited
candidate evidence and delegates every score to the shared Python service.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lambda_function import lambda_handler  # noqa: E402,F401
