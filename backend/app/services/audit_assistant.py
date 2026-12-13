from __future__ import annotations

import sys

from app.tax_velocity.services import audit_assistant as _audit_assistant

sys.modules[__name__] = _audit_assistant
