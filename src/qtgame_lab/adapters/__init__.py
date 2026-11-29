"""游戏适配器：在 Game 协议下复刻既有游戏规则。"""

from .tycoon import SIMPLIFICATIONS as TYCOON_SIMPLIFICATIONS
from .tycoon import TycoonGame
from .war import SIMPLIFICATIONS as WAR_SIMPLIFICATIONS
from .war import WarGame

__all__ = [
    "TYCOON_SIMPLIFICATIONS",
    "WAR_SIMPLIFICATIONS",
    "TycoonGame",
    "WarGame",
]
