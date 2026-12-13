"""
Icon library for PowerPoint slides.
Provides Unicode symbols and emoji for common business concepts.
"""

# Business & Finance Icons (Unicode/Emoji)
ICONS = {
    # Finance & Money
    "money": "💰",
    "chart_up": "📈",
    "chart_down": "📉",
    "dollar": "💵",
    "euro": "💶",
    "bank": "🏦",
    "calculator": "🧮",
    "credit_card": "💳",
    
    # Compliance & Legal
    "checkmark": "✓",
    "check": "✅",
    "cross": "❌",
    "warning": "⚠️",
    "shield": "🛡️",
    "lock": "🔒",
    "key": "🔑",
    "scales": "⚖️",
    "document": "📄",
    "contract": "📜",
    "stamp": "📫",
    
    # Workflow & Process
    "arrow_right": "→",
    "arrow_left": "←",
    "arrow_up": "↑",
    "arrow_down": "↓",
    "cycle": "🔄",
    "gear": "⚙️",
    "cog": "⚙️",
    "wrench": "🔧",
    "tools": "🛠️",
    "clock": "🕐",
    "calendar": "📅",
    "hourglass": "⏳",
    
    # Communication
    "email": "📧",
    "phone": "📞",
    "message": "💬",
    "bell": "🔔",
    "megaphone": "📣",
    "announcement": "📢",
    
    # Data & Analytics
    "chart": "📊",
    "graph": "📈",
    "table": "📋",
    "clipboard": "📋",
    "folder": "📁",
    "database": "🗄️",
    "search": "🔍",
    "magnify": "🔎",
    
    # People & Teams
    "person": "👤",
    "people": "👥",
    "team": "👥",
    "handshake": "🤝",
    "thumbs_up": "👍",
    "thumbs_down": "👎",
    
    # Location & Global
    "globe": "🌍",
    "location": "📍",
    "pin": "📌",
    "flag": "🚩",
    "map": "🗺️",
    
    # Status & Progress
    "star": "⭐",
    "trophy": "🏆",
    "medal": "🏅",
    "target": "🎯",
    "bullseye": "🎯",
    "rocket": "🚀",
    "fire": "🔥",
    "lightning": "⚡",
    
    # Risk & Issues
    "exclamation": "❗",
    "question": "❓",
    "stop": "🛑",
    "caution": "⚠️",
    "alert": "🚨",
    
    # Ideas & Innovation
    "bulb": "💡",
    "lightbulb": "💡",
    "brain": "🧠",
    "idea": "💡",
    
    # Success & Growth
    "growth": "📈",
    "success": "✅",
    "celebration": "🎉",
    "party": "🎊",
    
    # Generic shapes (Unicode geometric shapes)
    "circle": "●",
    "square": "■",
    "triangle": "▲",
    "diamond": "◆",
    "dot": "•",
    "bullet": "•",
}

def get_icon(name: str, default: str = "•") -> str:
    """Get icon by name, return default if not found."""
    return ICONS.get(name.lower(), default)

def get_all_icons() -> dict:
    """Return all available icons."""
    return ICONS.copy()
