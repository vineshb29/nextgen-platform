from __future__ import annotations

import sys

from app.tax_velocity.api import reviewer as _reviewer

sys.modules[__name__] = _reviewer
