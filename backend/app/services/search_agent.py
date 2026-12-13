from __future__ import annotations

import sys

from app.tax_velocity.services import search_agent as _search_agent_module

sys.modules[__name__] = _search_agent_module
