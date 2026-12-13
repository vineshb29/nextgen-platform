from __future__ import annotations

import sys

from app.tax_velocity.api import audit as _audit

sys.modules[__name__] = _audit
