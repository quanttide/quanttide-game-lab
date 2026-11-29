"""TycoonGame：滁州夜市 · 串串摊适配器。

规则源：``fixtures/tycoon/game.js``（出处与拷贝日期见 ``fixtures/README.md``）。
每晚回环：定价（¥2-6）→ 买线索（数人头 / 问口味 / 验消息，有次数与花费上限）
→ 开张结算（按当晚弹性档 chill/normal/picky 结算客流与净利）→ 第 7 天收摊，
累计净利 ≥ 本段目标（巷口小摊 ¥600）过关。

常量与公式抄自规则源，不凭感觉改：每签成本 ¥1.2、每晚固定开销 ¥80、
可定价 ¥2-6、备货 40-200 签（步长 5）、押准 |备货-客流| ≤ 10 签、
弹性系数 chill 0.18 / normal 0.40 / picky 0.90、阶段参数（第 1 段巷口小摊：
goal 600、每晚 2 趟、chill 0.40、picky 0.28、rumorRate 0.75、bias 0.18、
spread 0.30）、消息钱袋 ¥50 / 整局最多 5 次 / 数人头最多 3 次。

简化与偏差（逐条，报告同样带出；运行时常量 SIMPLIFICATIONS 与本清单一致）：

1. 随机数换成可注入桩：原版 mulberry32(seed) 生成整周 + Math.random 抽台词，
   这里统一用 random.Random(seed)（构造参数 seed，默认 0，reset 时重建），可复现。
2. 只取第 1 段「巷口小摊」的 7 天一局；三段推进、周目循环（CYCLE_* 倍率）、
   吉祥物、称号、图鉴、夜市币、存档（localStorage / 容器 Storage）不实现。
3. 跳过 UI 与展示层：开奖动画、音效、BGM、toast、彩带、成绩页排版全部不要，
   结算只回一段文本反应。
4. 跳过广告补偿与分享：转发好友 / 激励视频 topup（+2 次、+¥20、数人头 +1）
   不开放，消息钱袋 ¥50、整局 5 次、数人头 3 次是硬上限。
5. 新手首晚红包恒启用：原版按存档 plays===0 判定，本适配器无存档系统，
   视为首次游玩（第 1 晚净利不足 ¥90 补到 ¥90，评级也按首晚「开张大吉」）。
6. 跳过每晚小目标与夜市币：它们只影响收集货币，不进净利。
7. 老摊主台词去掉 OLD_HINT 尾句——它按当晚弹性档给提示，等于泄漏未买的真相档位；
   只保留挑场 flavor 句，弹性档位只经「问口味」线索暴露。
8. 暴露面按原 UI 收口：天气、街坊传闻、军师区间与街坊点破是原界面公开展示，
   照常进 observe；「数人头」真值、「验消息」真假、baseDemand、弹性档位在
   未买对应线索前一律不进 observe。

observe() 只含玩家当夜可见信息：天数、现金、口碑、连准、价牌与备货、价牌效果
提示、消息钱袋与次数、天气、街坊传闻、军师区间、老摊主 flavor、已买线索原文。
"""

from __future__ import annotations

import math
import random
import re
from typing import Any

# ==================== 常量（抄自 fixtures/tycoon/game.js） ====================
DAYS = 7
DEFAULT_PRICE = 3
PRICE_MIN, PRICE_MAX = 2, 6
COST = 1.2          # 每签成本
FIXED = 80          # 每晚固定成本
MIN_BET, MAX_BET = 40, 200
BET_STEP = 5
INTEL_START = 50    # 开局消息钱袋，只买线索，不进经营净利
CLUE_BUY_MAX = 5    # 一回合（7 天）最多买 5 次
CLUE_COUNT_MAX = 3  # 其中「数人头」最多 3 次
ACCURATE_DIFF = 10  # |bet - D| <= 10 即押准

ELASTIC: dict[str, dict[str, Any]] = {
    "chill": {"s": 0.18, "name": "不太挑价", "hint": "来的不太在乎几块钱，价牌可以往上挪", "best": 6},
    "normal": {"s": 0.40, "name": "看价下单", "hint": "涨太多会走几个客，小幅涨最稳", "best": 5},
    "picky": {"s": 0.90, "name": "斤斤计较", "hint": "都是熟客和学生，一涨价扭头就走", "best": 3},
}

CLUES: tuple[dict[str, Any], ...] = (
    {"id": "count", "name": "数人头", "cost": 10},
    {"id": "taste", "name": "问口味", "cost": 10},
    {"id": "truth", "name": "验消息", "cost": 8},
)

# 三段街原样抄录；本适配器只用第 1 段（见 docstring 简化第 2 条）
STAGES: tuple[dict[str, Any], ...] = (
    {"name": "巷口小摊", "goal": 600, "runs": 2, "costMul": 1.0, "chill": 0.40,
     "picky": 0.28, "rumorRate": 0.75, "bias": 0.18, "spread": 0.30},
    {"name": "夜市主街", "goal": 1100, "runs": 2, "costMul": 1.3, "chill": 0.28,
     "picky": 0.38, "rumorRate": 0.62, "bias": 0.26, "spread": 0.34},
    {"name": "美食节", "goal": 1600, "runs": 1, "costMul": 1.5, "chill": 0.22,
     "picky": 0.48, "rumorRate": 0.52, "bias": 0.34, "spread": 0.38},
)
STAGE_INDEX = 0

WEATHERS: tuple[dict[str, Any], ...] = (
    {"name": "晴", "mul": 1.00, "line": "今晚晴，出门逛的人不少"},
    {"name": "阴", "mul": 0.95, "line": "天阴着，出来的人略少一点"},
    {"name": "小雨", "mul": 0.85, "line": "下点小雨，伞收了一半"},
    {"name": "暴雨", "mul": 0.62, "line": "雨往下倒，只剩几个熟客蹚水来"},
)

EVENTS: tuple[dict[str, Any], ...] = (
    {"name": "游客高峰", "mul": 1.35, "up": True, "line": "琅琊山下来一车游客，导游举着旗子在找摊位"},
    {"name": "演唱会散场", "mul": 1.30, "up": True, "line": "隔壁广场演唱会散了场，人潮举着荧光棒涌过来"},
    {"name": "工地赶工", "mul": 1.20, "up": True, "line": "工地十一点才下班，工友下班就往夜市钻"},
    {"name": "发工资", "mul": 1.18, "up": True, "line": "电子厂今天发工资，工友群里在约宵夜"},
    {"name": "大闸蟹到货", "mul": 1.15, "up": True, "line": "女山湖大闸蟹到货，来吃夜宵的人多一截"},
    {"name": "隔壁降价", "mul": 0.86, "up": False, "line": "隔壁老王把价牌改小了，抢走几个客"},
    {"name": "小区查燃气", "mul": 0.72, "up": False, "line": "前面小区提前熄了灯，路上空得能听见脚步"},
    {"name": "整条街停电", "mul": 0.60, "up": False, "line": "变压器烧了，半条街都黑了，炉子点不着"},
)

MASTER_LINES: tuple[str, ...] = (
    "我拍脑袋搭的模型，别当准信——先试一晚",
    "这几个数我还虚着，你去街上数一晚才准",
    "比上回有底了，不过我也会看走眼",
    "这条街的脾气我摸着一点了，误差还有",
    "差不多，别全照我说的押",
    "数我蹲过了，可这行当总有意外",
    "我心里有数，你还是自己下去数数",
)

OLD_LINES: tuple[str, ...] = (
    "二十年了，这条街几点上人我清楚。他那模型？你先试一晚就懂了。",
    "别的不敢说，这条街的人几点来，我比他清楚。",
    "他那几个数虚得很，你自己掂量。",
    "我摆了二十年摊，没见过跟降价能长久的。",
    "队排到摊前没货，比剩几串亏得多。",
    "押多押少差几签，一晚上就明白了。",
)

QUIPS: dict[str, tuple[str, ...]] = {
    "perfect": ("一签不多一签不少，锅底朝天！", "街坊开始认你这个摊了，微信上多了几个要订座的。"),
    "leftover": ("多备的那几签全进了泔水桶——押多比押少贵，这一晚够记一辈子。", "案板上剩了一堆，明晚往下挪一档。"),
    "shortage": ("队排到摊前你断了货，少做的生意补不回来，老客也散了几个。", "客人还在队里锅就空了，明晚往上押一档。"),
    "normal": ("差几签不打紧，明晚照这个差调一档就行。", "这晚不算神，也不算糊，接着来。"),
}

SIMPLIFICATIONS: tuple[str, ...] = (
    "随机数换成可注入桩：原版 mulberry32(seed) + Math.random，这里统一 random.Random(seed)（默认 0，reset 重建），可复现",
    "只取第 1 段「巷口小摊」7 天一局；三段推进、周目循环、吉祥物、称号、图鉴、夜市币、存档不实现",
    "跳过 UI/展示层：开奖动画、音效、BGM、toast、彩带、成绩页排版，结算只回文本反应",
    "跳过广告补偿与分享：转发/激励视频 topup（+2 次、+¥20、数人头 +1）不开放，¥50 / 5 次 / 3 次是硬上限",
    "新手首晚红包恒启用：无存档系统，视为首次游玩（第 1 晚净利不足 ¥90 补到 ¥90）",
    "跳过每晚小目标与夜市币：只影响收集货币，不进净利",
    "老摊主台词去掉 OLD_HINT 尾句（会点破当晚弹性档），只留 flavor 句；弹性档只经「问口味」暴露",
    "天气/街坊传闻/军师区间按原 UI 公开展示照常进 observe；数人头真值、验消息真假、baseDemand、弹性档位未买不进 observe",
)

_PRICE_RE = re.compile(r"价牌 ¥(\d+)")
_BET_RE = re.compile(r"备货 (\d+) 签")
_CLUE_PREFIX = "买线索·"
_OPEN = "开张"


def _js_round(x: float) -> int:
    """复刻 JS Math.round：向 +∞ 取整（半数进一）。"""
    return math.floor(x + 0.5)


def _clamp(n: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, n))


def _round5(n: float) -> int:
    return _js_round(n / 5) * 5


def _pick(items: tuple, rnd: random.Random) -> Any:
    """复刻原版 pick(arr, rnd)：按 rnd() 落点取元素。"""
    return items[min(int(rnd.random() * len(items)), len(items) - 1)]


def _make_week(seed: int) -> list[dict[str, Any]]:
    """复刻 makeWeek(seed, stage=0)：生成 7 天的天气/事件/弹性/军师区间/传闻。"""
    cfg = STAGES[STAGE_INDEX]
    rnd = random.Random((seed ^ (STAGE_INDEX * 0x9E3779B9)) & 0xFFFFFFFF)
    sign = -1 if rnd.random() < 0.5 else 1
    week_bias = sign * cfg["bias"] * (0.85 + rnd.random() * 0.45)
    bias_abs = _js_round(abs(week_bias) * 90 / 5) * 5
    if bias_abs < 20:
        bias_word = "十几签"
    elif bias_abs < 30:
        bias_word = "二十几签"
    elif bias_abs < 40:
        bias_word = "三十几签"
    else:
        bias_word = "四十来签"
    if week_bias > 0:
        bias_hint = f"军师这周一直报多，大概多报了{bias_word}，照抄容易剩串，备货往下调"
    else:
        bias_hint = f"军师这周一直报少，大概少报了{bias_word}，照抄容易断货，备货往上调"

    days: list[dict[str, Any]] = []
    for i in range(DAYS):
        weather = _pick(WEATHERS, rnd)
        event = _pick(EVENTS, rnd)
        weekend = i >= 5
        cal = 1.2 if weekend else 1.0
        flt = 0.92 + rnd.random() * 0.16
        base_demand = int(_clamp(_js_round(100 * weather["mul"] * event["mul"] * cal * flt), 45, 185))
        er = rnd.random()
        if er < cfg["chill"]:
            elastic = "chill"
        elif er < 1 - cfg["picky"]:
            elastic = "normal"
        else:
            elastic = "picky"
        bias_pct = week_bias * (1 - i * 0.045) + (rnd.random() * 2 - 1) * 0.045
        guess = int(_clamp(_round5(base_demand * (1 + bias_pct)), MIN_BET, MAX_BET))
        spread = cfg["spread"] * (1 - i * 0.10)
        master_low = int(_clamp(_round5(guess * (1 - spread)), MIN_BET, MAX_BET))
        master_high = int(_clamp(_round5(guess * (1 + spread)), MIN_BET, MAX_BET))
        rumor_true = rnd.random() < cfg["rumorRate"]
        if rumor_true:
            rumor = event
        else:
            opposite = [e for e in EVENTS if e["up"] != event["up"]]
            rumor = _pick(tuple(opposite), rnd)
        days.append({
            "day": i + 1,
            "weather": weather,
            "weekend": weekend,
            "base_demand": base_demand,
            "elastic": elastic,
            "guess": guess,
            "master_low": master_low,
            "master_high": master_high,
            "event": event,
            "bias_hint": bias_hint,
            "master_line": MASTER_LINES[i],
            "old_line": _pick(OLD_LINES, rnd),
            "rumor": rumor,
            "rumor_up": rumor["up"],
            "rumor_true": rumor_true,
        })
    return days


def _price_factor(price: int, elastic: str) -> float:
    s = ELASTIC[elastic]["s"]
    return float(_clamp(1 - s * (price - DEFAULT_PRICE) / 3, 0.30, 1.35))


def _effective_demand(d: dict[str, Any], price: int) -> int:
    return int(_clamp(_js_round(d["base_demand"] * _price_factor(price, d["elastic"])), 20, 260))


def _calc(bet: int, price: int, d: dict[str, Any]) -> dict[str, Any]:
    """复刻 calc(bet, price, d)：一晚的客流、销量、净利与押准判定。"""
    demand = _effective_demand(d, price)
    sold = min(bet, demand)
    cost = bet * COST + FIXED
    profit = _js_round(sold * price - cost)
    leftover = bet - sold
    shortage = demand - sold
    diff = abs(bet - demand)
    accurate = diff <= ACCURATE_DIFF
    if leftover / bet > 0.15 or shortage > 25:
        star_delta = -1
    elif accurate:
        star_delta = 1
    else:
        star_delta = 0
    jackpot = 1 if (price >= 4 and accurate and leftover / bet <= 0.15) else 0
    base_profit = _js_round(min(bet, _effective_demand(d, DEFAULT_PRICE)) * DEFAULT_PRICE - cost)
    return {
        "bet": bet, "price": price, "demand": demand, "sold": sold,
        "profit": profit, "base_profit": base_profit,
        "leftover": leftover, "shortage": shortage, "diff": diff,
        "accurate": accurate, "star_delta": star_delta, "jackpot": jackpot,
    }


class TycoonGame:
    """滁州夜市 · 串串摊：7 天定价 / 买线索 / 备货 / 开张的经营回环。

    动作是字符串：``开张``、``价牌 ¥2``…``价牌 ¥6``、``备货 40 签``…``备货 200 签``
    （5 的倍数）、``买线索·数人头`` / ``买线索·问口味`` / ``买线索·验消息``。
    observe().["choices"] 只列当前合法动作；step() 对非法动作抛 ValueError。
    """

    def __init__(self, seed: int = 0) -> None:
        self._seed = seed
        self.reset()

    # ---------- Game 协议 ----------
    def reset(self) -> None:
        self._rng = random.Random(self._seed)
        self._week = _make_week(self._seed)
        cfg = STAGES[STAGE_INDEX]
        self._goal = cfg["goal"]
        self._day = 0
        self._cash = 0
        self._stars = 3
        self._combo = 0
        self._total_profit = 0
        self._bet = 100
        self._price = DEFAULT_PRICE
        self._intel_cash = INTEL_START
        self._clue_buys = 0
        self._clue_count_buys = 0
        self._clue_left = cfg["runs"]
        self._clue_log: list[str] = []
        self._done = False
        self._passed = False

    def observe(self) -> dict[str, Any]:
        """玩家当夜可见信息；未买的真相档位（弹性/真假/真值客流）不出现。"""
        if self._done:
            return {
                "done": True,
                "total_profit": self._total_profit,
                "goal": self._goal,
                "passed": self._passed,
            }
        d = self._week[self._day]
        weather = f"{d['weather']['name']} · {d['weather']['line']}"
        if d["weekend"]:
            weather += "，周末夜更热闹"
        rumor = f"{d['rumor']['line']} {'↑ 人多' if d['rumor_up'] else '↓ 人少'}"
        if "truth" in self._clue_log:
            rumor += "（已验 · 真）" if d["rumor_true"] else "（已验 · 假）"
        advisor = (
            f"军师：我看今晚大概 {d['master_low']}～{d['master_high']} 人。{d['master_line']}"
        )
        if d["day"] >= 2:
            advisor += f" 街坊点破 · {d['bias_hint']}"
        known = {cid: self._clue_text(cid) for cid in self._clue_log}
        return {
            "day": d["day"],
            "days_total": DAYS,
            "stage": STAGES[STAGE_INDEX]["name"],
            "goal": self._goal,
            "cash": self._cash,
            "total_profit": self._total_profit,
            "stars": self._stars,
            "combo": self._combo,
            "price": self._price,
            "bet": self._bet,
            "price_hint": (
                f"每签净赚 ¥{self._price - COST:.1f}；价高客少、价低客多；"
                f"价牌 ¥4 起且当晚押准（差≤{ACCURATE_DIFF} 签）有满堂彩：净利 +35% 再 +¥40"
            ),
            "intel": {
                "cash": self._intel_cash,
                "buys": f"{self._clue_buys}/{CLUE_BUY_MAX}",
                "night_runs_left": self._clue_left,
                "count_buys": f"{self._clue_count_buys}/{CLUE_COUNT_MAX}",
            },
            "weather": weather,
            "rumor": rumor,
            "advisor": advisor,
            "old_vendor": d["old_line"],
            "known_clues": known,
            "choices": self._legal_choices(),
        }

    def step(self, action: Any) -> str:
        if self._done:
            raise RuntimeError("已终局，不能再走步")
        if not isinstance(action, str):
            raise TypeError(f"非法动作类型: {type(action).__name__}")
        if action == _OPEN:
            return self._settle()
        m = _PRICE_RE.fullmatch(action)
        if m:
            price = int(m.group(1))
            if not PRICE_MIN <= price <= PRICE_MAX:
                raise ValueError(f"价牌超出可定价区间 {PRICE_MIN}-{PRICE_MAX}: {price}")
            self._price = price
            return f"价牌改到 ¥{price}，每签净赚 ¥{price - COST:.1f}"
        m = _BET_RE.fullmatch(action)
        if m:
            bet = int(m.group(1))
            if bet < MIN_BET or bet > MAX_BET or bet % BET_STEP:
                raise ValueError(f"备货必须是 {MIN_BET}-{MAX_BET} 之间 {BET_STEP} 的倍数: {bet}")
            self._bet = bet
            return f"备货改为 {bet} 签（最多 {MAX_BET}）"
        if action.startswith(_CLUE_PREFIX):
            return self._buy_clue(action[len(_CLUE_PREFIX):])
        raise ValueError(f"非法动作: {action!r}")

    def is_done(self) -> bool:
        return self._done

    # ---------- 内部 ----------
    def _legal_choices(self) -> list[str]:
        choices: list[str] = []
        for clue in CLUES:
            if self._clue_lock(clue) is None:
                choices.append(_CLUE_PREFIX + clue["name"])
        choices.extend(f"价牌 ¥{p}" for p in range(PRICE_MIN, PRICE_MAX + 1))
        choices.extend(f"备货 {b} 签" for b in range(MIN_BET, MAX_BET + 1, BET_STEP))
        choices.append(_OPEN)
        return choices

    def _clue_lock(self, clue: dict[str, Any]) -> str | None:
        """复刻 clueLock 的限制优先级；返回锁定原因，None 表示可买。"""
        if clue["id"] in self._clue_log:
            return "今晚已经问过"
        if self._clue_left <= 0:
            return "今晚跑腿趟数用完"
        if self._clue_buys >= CLUE_BUY_MAX:
            return "本回合次数用完"
        if clue["id"] == "count" and self._clue_count_buys >= CLUE_COUNT_MAX:
            return "数人头额度用完"
        if self._intel_cash < clue["cost"]:
            return "消息钱袋不够"
        return None

    def _clue_text(self, clue_id: str) -> str:
        """复刻 clueText：count 随当前价牌实时重算，taste/truth 为当晚定值。"""
        d = self._week[self._day]
        if clue_id == "count":
            demand = _effective_demand(d, self._price)
            lo = int(_clamp(_round5(demand) - 5, 20, 260))
            hi = int(_clamp(_round5(demand) + 5, 20, 260))
            if demand > MAX_BET:
                tip = "人比 200 签上限还多，滑块拉满也就 200 签，这晚没法押准；把价牌往上挪一点，客流会落回能备的范围。"
            elif demand < MIN_BET:
                tip = "人比最低备货 40 签还少，压到最低也难免剩串，这晚没法押准；把价牌往下调一点，能多来些客。"
            else:
                tip = "照这个数备签就押得准；改价牌，这个数会跟着变。"
            return f"数人头回来了：按你现在写的 ¥{self._price} 价牌，今晚实打实来 {lo}～{hi} 人。{tip}"
        if clue_id == "taste":
            e = ELASTIC[d["elastic"]]
            return f"老客说了：今晚客人{e['name']}。{e['hint']} 价牌大概写 ¥{e['best']} 最划算。"
        if d["rumor_true"]:
            return "找人问过了：街坊那句话是真的，可以照着调备货。"
        return "找人问过了：街坊那句话是假的，得反着看，别被带偏了。"

    def _buy_clue(self, name: str) -> str:
        clue = next((c for c in CLUES if c["name"] == name), None)
        if clue is None:
            raise ValueError(f"非法动作: {_CLUE_PREFIX + name!r}")
        reason = self._clue_lock(clue)
        if reason is not None:
            raise ValueError(f"无法购买线索「{name}」：{reason}")
        self._clue_left -= 1
        self._clue_log.append(clue["id"])
        self._clue_buys += 1
        if clue["id"] == "count":
            self._clue_count_buys += 1
        self._intel_cash -= clue["cost"]
        return f"{self._clue_text(clue['id'])}（花费 ¥{clue['cost']}，消息钱袋余 ¥{self._intel_cash}）"

    def _settle(self) -> str:
        """复刻开张结算（applyResults，周目倍率 cm=1）并推进到下一晚/终局。"""
        d = self._week[self._day]
        r = _calc(self._bet, self._price, d)
        new_combo = self._combo + 1 if r["accurate"] else 0
        bonus = min(30 + (new_combo - 2) * 40, 190) if new_combo >= 2 else 0
        jackpot_bonus = (_js_round(max(r["profit"], 0) * 0.35) + 40) if r["jackpot"] else 0
        night_total = r["profit"] + bonus + jackpot_bonus
        pack = 0
        if self._day == 0 and night_total < 90:  # 新手首晚红包（简化第 5 条）
            pack = 90 - night_total
            night_total += pack
        self._combo = new_combo
        self._stars = int(_clamp(self._stars + r["star_delta"], 1, 5))
        self._total_profit += night_total
        self._cash += night_total

        if self._day == 0:  # 首晚评级覆盖一切（原版 rookie && day===0）
            rating = "开张大吉！第一晚就开胡，好兆头"
        elif r["jackpot"]:
            rating = "满堂彩！价和量全押对了"
        elif new_combo >= 3:
            rating = f"连准 ×{new_combo}"
        elif r["accurate"] and night_total > 0:
            rating = "漂亮！一签不多一签不少"
        elif night_total >= 0 and r["diff"] <= 25:
            rating = "稳！这晚收得漂亮"
        elif night_total >= 0:
            rating = "还行，钱是赚了"
        else:
            rating = "别急，接着来"
        quip_key = (
            "perfect" if r["accurate"]
            else ("leftover" if r["leftover"] / r["bet"] > 0.15
                  else ("shortage" if r["shortage"] > 25 else "normal"))
        )
        quip = _pick(QUIPS[quip_key], self._rng)
        price_gain = r["profit"] - r["base_profit"]
        parts = [
            (
                f"开张！第 {d['day']}/{DAYS} 天：按 ¥{r['price']}/签来了 {r['demand']} 人，"
                f"备 {r['bet']} 签卖出 {r['sold']} 签，剩串 {r['leftover']}、没吃到的客 {r['shortage']}，"
                f"差 {r['diff']} 签（{'押准' if r['accurate'] else '没押准'}）。"
            ),
            f"今晚净赚 ¥{night_total}（基础 ¥{r['profit']} + 连准 ¥{bonus} + 满堂彩 ¥{jackpot_bonus}"
            + (f" + 开张红包 ¥{pack}" if pack else "")
            + f"），累计 ¥{self._total_profit}。"
            f"同样备货按 ¥3 只赚 ¥{r['base_profit']}，这个定价{'多赚' if price_gain >= 0 else '少赚'} ¥{abs(price_gain)}。",
            f"{rating}。{quip}",
        ]
        if self._day >= DAYS - 1:
            self._done = True
            self._passed = self._total_profit >= self._goal
            tail = (
                f"七天收摊：累计净赚 ¥{self._total_profit}，目标 ¥{self._goal}，"
                f"{'过关！' if self._passed else '未过关'}。"
            )
            parts.append(tail)
        else:
            self._day += 1
            self._price = DEFAULT_PRICE
            self._clue_left = STAGES[STAGE_INDEX]["runs"]
            self._clue_log = []
            parts.append(f"收摊。进入第 {self._week[self._day]['day']} 天，价牌回到常规价 ¥{DEFAULT_PRICE}。")
        return "\n".join(parts)
