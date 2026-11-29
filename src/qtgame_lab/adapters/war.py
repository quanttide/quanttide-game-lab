"""WarGame：战棋最小可玩适配器（hex 移动 → 攻击 → 敌方回合）。

规则源两处：
1. 归档 hex 原型：``fixtures/war/hex.js``、``unit.js``、``terrain.js``
   （出处与拷贝日期见 ``fixtures/README.md``）——六角坐标、BFS/Dijkstra 移动
   范围、地形消耗、地图预设 defaultMap9x7、p04 回合循环与贪心 AI；
2. 现行规则文档（只读参考）：qtgame-war ``src/studio/doc/models/*.md``——
   战斗公式见 combat.md / lib/models/combat.dart，兵种数值见
   lib/models/unit.dart 的 UnitLibrary（文档 unit.md 未给全数值）。

战斗公式抄现行 resolveCombat：命中率 = 55 + 攻方 baseAttack×6 − 地形
defense×8，超射程每格 −4，clamp 5..92，d100 掷骰，roll ≤ 命中率×0.25 为
重创（伤害 2），否则命中（伤害 1），伤害 ≥ 防方 hp 歼灭；突击对全掩体必中
且伤害 2。地图、移动力、命中区间等常量抄 fixtures/war 原型与现行 UnitLibrary。

简化与偏差（逐条，报告同样带出；运行时常量 SIMPLIFICATIONS 与本清单一致）：

1. 随机数换成可注入桩：统一 random.Random(seed)（构造参数 seed，默认 0，
   reset 重建），同种子同输入序列结算可复现（现行文档的确定性契约照旧成立）。
2. 回合流程简化：p04 原型的五阶段指挥（评估/意图/命令/签署/执行）压成
   「玩家阶段：移动 → 攻击 → 结束回合 → 敌方回合」循环，阶段按钮与现行
   Task→Command 翻译层不实现。
3. 单位规模 2v1：p04 原型是 3v3 且没有战斗；按任务「2–3 个单位」缩为
   己方 轻步兵@（1,1）+ 重步兵@（2,5）、敌方 轻步兵@（7,3），
   兵种数值抄现行 lib/models/unit.dart 的 UnitLibrary。
4. 视野粗：敌方单位仅当与任一己方单位六角距离 ≤3 时可见；不做视线/遮挡
   计算，现行 revealed 状态机不引入。
5. 对手是弱 AI：攻击范围内打最近目标，否则朝最近己方单位贪心走一格
   （p04 原型同款贪心；p04 不攻击，这里按现行战斗公式补攻击），不寻路、
   不评估威胁。
6. 胜负判定简化：歼灭敌军=胜；己方全灭或 12 回合耗尽=负。现行剧本的
   据点占领 / 工事强度胜利策略、增援波次不引入（核心据点只当地形
   防御 +4 / 全掩体）。
7. 每单位每回合至多一次移动 + 一次攻击：p04 移动即标记已行动且无攻击，
   现行规则攻击后 markActed——两处取折中的简化。
8. 无指挥官层规则：Task 命令档位、疲劳 fat、playerPower、战报 Dispatch、
   双跑比对契约不实现；移动力 = baseMoveRange（moveMod=0，无战役修正）；
   地图用原型预设 defaultMap9x7（9×7 小图）。

observe() 按可见性暴露：己方单位全见（含 hp、是否已移动/已攻击）；敌方仅
视野内可见，视野外的敌方单位连 id/hp 都不出现；地形图与图例是公开信息。
"""

from __future__ import annotations

import heapq
import random
import re
from typing import Any

# ==================== 地形（抄 fixtures/war/terrain.js） ====================
TERRAIN: dict[int, dict[str, Any]] = {
    0: {"name": "平原", "move_cost": 1, "defense": 0, "full_cover": False, "icon": "·"},
    1: {"name": "村庄", "move_cost": 1, "defense": 1, "full_cover": False, "icon": "•"},
    2: {"name": "城镇", "move_cost": 2, "defense": 2, "full_cover": False, "icon": "■"},
    3: {"name": "河流", "move_cost": 4, "defense": 0, "full_cover": False, "icon": "≈"},
    4: {"name": "核心据点", "move_cost": 3, "defense": 4, "full_cover": True, "icon": "◆"},
}
TERRAIN_LEGEND = "·平原 •村庄 ■城镇 ≈河流 ◆核心据点"

# 地图预设 defaultMap9x7：grid[r][q] = 地形索引
_MAP: tuple[tuple[int, ...], ...] = (
    (0, 0, 0, 0, 0, 0, 0, 0, 0),
    (0, 1, 0, 0, 0, 0, 0, 0, 0),
    (0, 0, 3, 0, 0, 0, 0, 2, 0),
    (0, 0, 3, 4, 0, 1, 0, 2, 0),
    (0, 0, 3, 0, 0, 0, 0, 0, 0),
    (0, 1, 0, 0, 0, 0, 1, 0, 0),
    (0, 0, 0, 0, 0, 0, 0, 0, 0),
)
ROWS = len(_MAP)
COLS = len(_MAP[0])

# ==================== 兵种（抄现行 qtgame-war lib/models/unit.dart UnitLibrary） ====================
# 注：unit.dart 的 baseDefense 当前不进 combat.dart 的结算公式（那里只用
# 攻方 attack 与地形 defense），此处照抄仅为数值齐全。
UNIT_TYPES: dict[str, dict[str, Any]] = {
    "轻步兵": {"max_hp": 3, "attack": 2, "defense": 0, "move": 4, "range": 1, "assault": False},
    "重步兵": {"max_hp": 4, "attack": 3, "defense": 1, "move": 3, "range": 1, "assault": False},
    "炮兵": {"max_hp": 2, "attack": 4, "defense": 0, "move": 3, "range": 3, "assault": False},
    "骑兵": {"max_hp": 3, "attack": 2, "defense": 0, "move": 6, "range": 1, "assault": False},
    "突击步兵": {"max_hp": 3, "attack": 2, "defense": 1, "move": 5, "range": 1, "assault": True},
}

# p04 原型坐标取前两个己方 + 第一个敌方（见 docstring 简化第 3 条）
_INITIAL: tuple[tuple[str, str, int, int], ...] = (
    ("blue", "轻步兵", 1, 1),
    ("blue", "重步兵", 2, 5),
    ("red", "轻步兵", 7, 3),
)

# 六邻偏移（pointy_top，抄 fixtures/war/hex.js NEIGHBORS）
NEIGHBORS: tuple[tuple[int, int], ...] = (
    (1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1),
)

MAX_ROUNDS = 12   # 抄 p04 原型 MAX_TURNS
VISION = 3        # 简化第 4 条：己方单位六角距离视野半径

SIMPLIFICATIONS: tuple[str, ...] = (
    "随机数换成可注入桩：统一 random.Random(seed)（默认 0，reset 重建），同种子同输入可复现",
    "回合流程简化：p04 五阶段指挥（评估/意图/命令/签署/执行）压成「移动 → 攻击 → 结束回合 → 敌方回合」",
    "单位规模 2v1（p04 为 3v3 且无战斗）；兵种数值抄现行 lib/models/unit.dart 的 UnitLibrary",
    "视野粗：敌方仅与任一己方六角距离 ≤3 时可见，无视线/遮挡计算，revealed 状态机不引入",
    "弱 AI：攻击范围内打最近目标，否则朝最近己方贪心走一格（p04 同款贪心，按现行公式补攻击）",
    "胜负简化：歼灭敌军胜，己方全灭或 12 回合耗尽负；据点占领/工事强度/增援不引入",
    "每单位每回合至多一次移动 + 一次攻击（p04 移动即已行动且无攻击、现行规则攻击后 markActed 的折中）",
    "无 Task 命令档位、疲劳 fat、playerPower、战报 Dispatch；移动力 = baseMoveRange（moveMod=0）；地图用原型预设 defaultMap9x7",
)

_MOVE_RE = re.compile(r"移动(\d+)至\((-?\d+),(-?\d+)\)")
_ATTACK_RE = re.compile(r"攻击(\d+)打(\d+)")
_END_TURN = "结束回合"


def _hex_distance(q1: int, r1: int, q2: int, r2: int) -> int:
    """六角格距离（立方体坐标，抄现行 Battlefield.hexDistance）。"""
    s1, s2 = -q1 - r1, -q2 - r2
    return (abs(q1 - q2) + abs(r1 - r2) + abs(s1 - s2)) // 2


def _terrain_at(q: int, r: int) -> dict[str, Any]:
    """grid[r][q] 取地形；越界回退平原（抄 TerrainLib.fromIndex 的 ?? 0）。"""
    if 0 <= r < ROWS and 0 <= q < COLS:
        return TERRAIN[_MAP[r][q]]
    return TERRAIN[0]


class _Unit:
    """战场实例：坐标、hp、本回合行动标记（对应现行 Unit 模型的精简）。"""

    def __init__(self, unit_id: int, side: str, type_name: str, q: int, r: int) -> None:
        self.id = unit_id
        self.side = side
        self.type = type_name
        self.q = q
        self.r = r
        self.hp = UNIT_TYPES[type_name]["max_hp"]
        self.moved = False
        self.attacked = False
        self.alive = True

    @property
    def stats(self) -> dict[str, Any]:
        return UNIT_TYPES[self.type]


class WarGame:
    """战棋最小可玩：小地图 hex、2 己方 vs 1 敌方、移动 → 攻击 → 敌方回合。

    动作是字符串：``移动<id>至(<q>,<r>)``、``攻击<id>打<目标id>``、``结束回合``。
    observe().["choices"] 只列当前合法动作；step() 对非法动作抛 ValueError。
    """

    def __init__(self, seed: int = 0) -> None:
        self._seed = seed
        self.reset()

    # ---------- Game 协议 ----------
    def reset(self) -> None:
        self._rng = random.Random(self._seed)
        self._units = [
            _Unit(i, side, type_name, q, r)
            for i, (side, type_name, q, r) in enumerate(_INITIAL)
        ]
        self._round = 1
        self._done = False
        self._victory: bool | None = None
        self._detail = ""

    def observe(self) -> dict[str, Any]:
        """可见信息：己方全见；敌方仅视野（任一己方六角距离 ≤3）内可见。"""
        if self._done:
            return {"done": True, "victory": self._victory, "detail": self._detail}
        return {
            "round": self._round,
            "max_rounds": MAX_ROUNDS,
            "objective": f"歼灭敌军；{MAX_ROUNDS} 回合内未歼灭判负",
            "terrain": ["".join(_terrain_at(q, r)["icon"] for q in range(COLS)) for r in range(ROWS)],
            "terrain_legend": TERRAIN_LEGEND,
            "own_units": [self._unit_view(u) for u in self._units if u.alive and u.side == "blue"],
            "enemy_units": [
                self._unit_view(u)
                for u in self._units
                if u.alive and u.side == "red" and self._visible_to_blues(u)
            ],
            "choices": self._legal_choices(),
        }

    def step(self, action: Any) -> str:
        if self._done:
            raise RuntimeError("已终局，不能再走步")
        if not isinstance(action, str):
            raise TypeError(f"非法动作类型: {type(action).__name__}")
        if action == _END_TURN:
            return self._end_turn()
        m = _MOVE_RE.fullmatch(action)
        if m:
            return self._move(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = _ATTACK_RE.fullmatch(action)
        if m:
            return self._attack(int(m.group(1)), int(m.group(2)))
        raise ValueError(f"非法动作: {action!r}")

    def is_done(self) -> bool:
        return self._done

    # ---------- 内部：可见性与选择 ----------
    def _visible_to_blues(self, unit: _Unit) -> bool:
        return any(
            _hex_distance(blue.q, blue.r, unit.q, unit.r) <= VISION
            for blue in self._units
            if blue.alive and blue.side == "blue"
        )

    def _unit_view(self, unit: _Unit) -> dict[str, Any]:
        view = {
            "id": unit.id,
            "type": unit.type,
            "q": unit.q,
            "r": unit.r,
            "hp": unit.hp,
            "max_hp": unit.stats["max_hp"],
        }
        if unit.side == "blue":
            view["moved"] = unit.moved
            view["attacked"] = unit.attacked
        return view

    def _find(self, unit_id: int) -> _Unit | None:
        return next((u for u in self._units if u.id == unit_id and u.alive), None)

    def _legal_choices(self) -> list[str]:
        choices: list[str] = []
        for unit in self._units:
            if not (unit.alive and unit.side == "blue") or unit.moved:
                continue
            for q, r in sorted(self._move_range(unit)):
                if (q, r) != (unit.q, unit.r):
                    choices.append(f"移动{unit.id}至({q},{r})")
        for unit in self._units:
            if not (unit.alive and unit.side == "blue") or unit.attacked:
                continue
            for target in self._units:
                if (
                    target.alive
                    and target.side == "red"
                    and _hex_distance(unit.q, unit.r, target.q, target.r)
                    <= unit.stats["range"]
                ):
                    choices.append(f"攻击{unit.id}打{target.id}")
        choices.append(_END_TURN)
        return choices

    # ---------- 内部：移动（抄 fixtures/war/unit.js moveRange 语义） ----------
    def _move_range(self, unit: _Unit) -> dict[tuple[int, int], int]:
        """从单位所在格出发、地形加耗、不穿单位的最小耗格集合（≤ 移动力）。"""
        occupied = {(u.q, u.r) for u in self._units if u.alive and u is not unit}
        best: dict[tuple[int, int], int] = {(unit.q, unit.r): 0}
        heap: list[tuple[int, int, int]] = [(0, unit.q, unit.r)]
        move = unit.stats["move"]
        while heap:
            cost, q, r = heapq.heappop(heap)
            if cost > best.get((q, r), cost + 1):
                continue
            for dq, dr in NEIGHBORS:
                nq, nr = q + dq, r + dr
                if not (0 <= nq < COLS and 0 <= nr < ROWS):
                    continue
                if (nq, nr) in occupied:
                    continue
                nxt = cost + _terrain_at(nq, nr)["move_cost"]
                if nxt <= move and nxt < best.get((nq, nr), 1 << 30):
                    best[(nq, nr)] = nxt
                    heapq.heappush(heap, (nxt, nq, nr))
        return best

    # ---------- 内部：玩家动作 ----------
    def _move(self, unit_id: int, q: int, r: int) -> str:
        unit = self._find(unit_id)
        if unit is None or unit.side != "blue":
            raise ValueError(f"没有己方单位 id={unit_id}")
        if unit.moved:
            raise ValueError(f"单位 {unit_id} 本回合已移动")
        reachable = self._move_range(unit)
        if (q, r) == (unit.q, unit.r) or (q, r) not in reachable:
            raise ValueError(f"目标格不可达: ({q},{r})")
        unit.q, unit.r = q, r
        unit.moved = True
        terrain = _terrain_at(q, r)
        return f"{unit.type}({unit.id}) 移动至（{q},{r}），地形{terrain['name']}（耗移动力 {reachable[(q, r)]}）"

    def _attack(self, attacker_id: int, defender_id: int) -> str:
        attacker = self._find(attacker_id)
        if attacker is None or attacker.side != "blue":
            raise ValueError(f"没有己方单位 id={attacker_id}")
        if attacker.attacked:
            raise ValueError(f"单位 {attacker_id} 本回合已攻击")
        defender = self._find(defender_id)
        if defender is None or defender.side != "red":
            raise ValueError(f"没有敌方单位 id={defender_id}")
        dist = _hex_distance(attacker.q, attacker.r, defender.q, defender.r)
        if dist > attacker.stats["range"]:
            raise ValueError(
                f"目标超出攻击范围：距离 {dist} > 射程 {attacker.stats['range']}"
            )
        line = self._resolve_combat(attacker, defender)
        self._check_victory()
        return line

    # ---------- 内部：战斗（抄现行 lib/models/combat.dart resolveCombat） ----------
    def _resolve_combat(self, attacker: _Unit, defender: _Unit) -> str:
        props = _terrain_at(defender.q, defender.r)
        dist = _hex_distance(attacker.q, attacker.r, defender.q, defender.r)
        hit_chance = 55 + attacker.stats["attack"] * 6 - props["defense"] * 8
        if dist > 1:
            hit_chance -= (dist - 1) * 4
        hit_chance = int(max(5, min(92, hit_chance)))
        roll = self._rng.randint(1, 100)
        hit = roll <= hit_chance
        if hit:
            if attacker.stats["assault"] and props["full_cover"]:
                damage = min(2, defender.hp)
                text = "\U0001F4A5突击成功！重创核心守军！"
            else:
                damage = 1
                if roll <= hit_chance * 0.25:
                    damage = min(2, defender.hp)
                    text = "\U0001F3AF重创敌军！"
                else:
                    text = "✅命中！"
        else:
            damage = 0
            text = "❌未命中"
        defender.hp = max(0, defender.hp - damage)
        attacker.attacked = True
        killed = defender.hp <= 0
        if killed:
            defender.alive = False
            text += " 敌军被歼灭！" if defender.side == "red" else " 我方单位被歼灭！"
        return (
            f"{attacker.type}({attacker.id}) → {defender.type}({defender.id})："
            f"{text}（命中率 {hit_chance}%，掷出 {roll}，伤害 {damage}）"
        )

    # ---------- 内部：敌方回合（p04 贪心 + 现行战斗公式） ----------
    def _enemy_turn(self) -> list[str]:
        lines = ["—— 敌方回合 ——"]
        for enemy in sorted(
            (u for u in self._units if u.alive and u.side == "red"), key=lambda u: u.id
        ):
            blues = [u for u in self._units if u.alive and u.side == "blue"]
            if not blues:
                break
            in_range = [
                b for b in blues
                if _hex_distance(enemy.q, enemy.r, b.q, b.r) <= enemy.stats["range"]
            ]
            if in_range:
                target = min(
                    in_range,
                    key=lambda b: (_hex_distance(enemy.q, enemy.r, b.q, b.r), b.hp, b.id),
                )
                lines.append(self._resolve_combat(enemy, target))
                if self._check_victory():
                    return lines
            else:
                target = min(
                    blues, key=lambda b: (_hex_distance(enemy.q, enemy.r, b.q, b.r), b.id)
                )
                step_to = self._ai_step(enemy, target)
                if step_to is not None:
                    enemy.q, enemy.r = step_to
                    lines.append(
                        f"敌方 {enemy.type}({enemy.id}) 移动至（{step_to[0]},{step_to[1]}）"
                    )
        return lines

    def _ai_step(self, unit: _Unit, target: _Unit) -> tuple[int, int] | None:
        """p04 同款贪心：在界内、无单位占据的邻格里挑离目标最近的一格。"""
        occupied = {(u.q, u.r) for u in self._units if u.alive and u is not unit}
        candidates = [
            (unit.q + dq, unit.r + dr)
            for dq, dr in NEIGHBORS
            if 0 <= unit.q + dq < COLS
            and 0 <= unit.r + dr < ROWS
            and (unit.q + dq, unit.r + dr) not in occupied
        ]
        if not candidates:
            return None
        return min(
            candidates,
            key=lambda c: (_hex_distance(c[0], c[1], target.q, target.r), c),
        )

    def _end_turn(self) -> str:
        """结束回合：敌方行动 → 重置行动标记 → 回合数 +1（到限判负）。"""
        lines = self._enemy_turn()
        if not self._done:
            for unit in self._units:
                unit.moved = False
                unit.attacked = False
            self._round += 1
            if self._round > MAX_ROUNDS:
                self._done = True
                self._victory = False
                self._detail = f"{MAX_ROUNDS} 回合耗尽，未歼灭敌军，战败"
            else:
                lines.append(f"—— 第 {self._round} 回合 ——")
        return "\n".join(lines)

    # ---------- 内部：终局 ----------
    def _check_victory(self) -> bool:
        if self._done:
            return True
        reds = [u for u in self._units if u.alive and u.side == "red"]
        blues = [u for u in self._units if u.alive and u.side == "blue"]
        if not reds:
            self._done, self._victory, self._detail = True, True, "歼灭敌军，获胜"
        elif not blues:
            self._done, self._victory, self._detail = True, False, "己方全灭，战败"
        return self._done
