"""
术数起局子系统 (divination)。

给故事线/卷结构生成"创作约束"的确定性排盘库。定位与 cast_oracle 相同：
创作约束生成器，不是占卜器。

设计约定（2026-08-19 定稿，用户拍板）：
- 一术数一文件 + 模块级约定，不做基类。每个模块只暴露两样东西：
    1. `cast(seeds: dict) -> dict`  —— 纯函数，零随机、零时间戳依赖，
       返回 {"chart": 盘局, "constraint_pack": 五字段约束包}。
    2. `SEEDS_HELP` —— seeds 结构与口径声明的说明字符串（进工具描述）。
- 加新术数 = 加一个文件 + 在 METHODS 注册一行。
- 解盘翻译全部为纯查表/纯规则（确定性测试要求逐字节一致，禁止 LLM）。
- 五字段契约（与约束包 schema 对齐）：
    theme / emotion_curve / character_tendency / plot_pool(≥3) / taboos(≥1)。

constraint_pack 校验：任何术数返回的 constraint_pack 五字段必须齐全且
plot_pool≥3、taboos≥1，否则 cast 抛 ValueError（由测试兜底）。
"""

from __future__ import annotations

import random
from typing import Any

from . import meihua, xiaoliuren, liuren, taiyi, qimen, ziwei

# method → 模块注册表（工具层按 method 分发；加新术数在此加一行）
METHODS: dict[str, Any] = {
    "meihua": meihua,       # 梅花易数：情感关系、当下事态
    "liuren": liuren,       # 大六壬：谋略决断、事态发展过程（四课三传）
    "xiaoliuren": xiaoliuren,  # 小六壬：日常琐事、即时消息
    "taiyi": taiyi,         # 太乙神数：势力对抗、主客形势、大局
    "qimen": qimen,         # 奇门遁甲：破局时机、方位危机
    "ziwei": ziwei,         # 紫微斗数：人物命格、性格成长
}

# auto 路由表：问事类别关键词 → 该领域最强的术数。
# 匹配规则：ask 文本包含关键词即命中（按表序取首个命中），全不命中 → meihua。
_ROUTE: list[tuple[str, str]] = [
    # 人物命格/性格成长 → 紫微斗数
    ("人物", "ziwei"), ("性格", "ziwei"), ("命格", "ziwei"), ("身世", "ziwei"),
    # 势力对抗/主客形势/大局 → 太乙神数
    ("战争", "taiyi"), ("势力", "taiyi"), ("主客", "taiyi"), ("大局", "taiyi"),
    ("国运", "taiyi"), ("阵营", "taiyi"), ("对抗", "taiyi"), ("战役", "taiyi"),
    # 破局时机/方位危机 → 奇门遁甲
    ("破局", "qimen"), ("时机", "qimen"), ("方位", "qimen"), ("危机", "qimen"),
    ("探秘", "qimen"), ("布局", "qimen"), ("机关", "qimen"),
    # 谋略决断/事态发展过程 → 大六壬
    ("谋略", "liuren"), ("决断", "liuren"), ("发展", "liuren"), ("过程", "liuren"),
    ("谋划", "liuren"), ("转折", "liuren"),
    # 日常琐事/即时消息 → 小六壬
    ("日常", "xiaoliuren"), ("琐事", "xiaoliuren"), ("消息", "xiaoliuren"),
    ("出行", "xiaoliuren"), ("小节", "xiaoliuren"),
    # 情感关系/当下事态 → 梅花易数（兜底，见下）
    ("情感", "meihua"), ("关系", "meihua"), ("事态", "meihua"),
]

DEFAULT_METHOD = "meihua"


def route(ask: str | None) -> str:
    """按问事类别路由到最强术数。ask 为空或全不命中 → DEFAULT_METHOD。"""
    if not ask:
        return DEFAULT_METHOD
    for keyword, method in _ROUTE:
        if keyword in ask:
            return method
    return DEFAULT_METHOD


def random_seeds(method: str) -> dict:
    """为指定术数生成真随机种子。

    每种术数生成其合法参数空间内的随机种子（纯 random，无时间依赖），
    供 cast_divination(random=true) 使用。

    Args:
        method: METHODS 中的键

    Returns:
        该术数的随机种子 dict

    Raises:
        ValueError: method 不存在
    """
    if method not in METHODS:
        raise ValueError(f"未知术数 method={method!r}，可选：{sorted(METHODS)}")

    _gan = "甲乙丙丁戊己庚辛壬癸"
    _zhi = "子丑寅卯辰巳午未申酉戌亥"

    if method == "meihua":
        return {
            "shang": random.randint(1, 8),
            "xia": random.randint(1, 8),
            "yao": random.randint(1, 6),
        }
    if method == "liuren":
        # 17号单（2026-09-15 掌案，2026-09-18 补修）：日干支必须是六十甲子
        # 周期内的有效对（天干地支同奇偶）——此前 ri_gan/ri_zhi 独立均匀
        # 抽样，约半数产出丙未/壬酉类非法对并被起局校验拒绝。
        # 与 qimen 同法：先抽 0-59 再反算（甲子/乙丑/丙寅/...）。
        idx = random.randint(0, 59)
        return {
            "ri_gan": _gan[idx % 10],
            "ri_zhi": _zhi[idx % 12],
            "shi": random.choice(_zhi),
            "yuejiang": random.choice(_zhi),
        }
    if method == "xiaoliuren":
        return {
            "yue": random.randint(1, 12),
            "ri": random.randint(1, 31),
            "shi": random.randint(1, 12),
        }
    if method == "taiyi":
        return {"year": random.randint(1, 9999)}
    if method == "qimen":
        # 干支必须是 60 甲子周期内的有效对（天干地支同奇偶）
        # 甲子/乙丑/丙寅/... → 随机取 0-59 再反算
        idx = random.randint(0, 59)
        return {
            "dun": random.choice(["yang", "yin"]),
            "ju": random.randint(1, 9),
            "ganzhi": _gan[idx % 10] + _zhi[idx % 12],
        }
    if method == "ziwei":
        return {
            "yue": random.randint(1, 12),
            "shi": random.randint(1, 12),
            "ri": random.randint(1, 30),
            "nian_gan": random.choice(_gan),
        }
    # 理论上不可达（method 已校验），但防御
    raise ValueError(f"random_seeds 未实现 method={method!r}")


def cast(method: str, seeds: dict, reason: str = "", *,
         random: bool = False) -> dict:
    """统一入口：method 校验 → 模块 cast → constraint_pack 完整性校验。

    Args:
        method: METHODS 中的键（meihua/liuren/xiaoliuren/taiyi/qimen/ziwei）
        seeds: 该术数的确定性参数组（结构见各模块 SEEDS_HELP）
        reason: 起局原因（仅透传给记录层，不参与计算）
        random: 真随机起局。为 True 且 seeds 为空时，内部生成随机种子替代
                DEFAULT_SEEDS；若 seeds 非空，random 被忽略（seeds 优先）。

    Returns:
        {"chart": {...}, "constraint_pack": {五字段}}

    Raises:
        ValueError: method 不存在 / seeds 非法 / constraint_pack 不完整
    """
    if method not in METHODS:
        raise ValueError(f"未知术数 method={method!r}，可选：{sorted(METHODS)}")
    if not isinstance(seeds, dict):
        raise ValueError("seeds 必须是 dict（各术数结构见工具描述）")
    if not seeds:
        if random:
            seeds = random_seeds(method)
        else:
            # seeds 缺省 → 该术数的固定缺省盘局（确定性优先）
            default = getattr(METHODS[method], "DEFAULT_SEEDS", None)
            if not default:
                raise ValueError(f"{method} 必须提供 seeds（该术数无固定缺省盘局）")
            seeds = dict(default)

    result = METHODS[method].cast(seeds)
    if not isinstance(result, dict):
        raise ValueError(f"{method}.cast() 必须返回 dict")

    chart = result.get("chart")
    pack = result.get("constraint_pack")
    if not isinstance(chart, dict) or not isinstance(pack, dict):
        raise ValueError(f"{method}.cast() 必须返回 {{chart: dict, constraint_pack: dict}}")

    # 五字段完整性契约（与约束包 schema 对齐）
    missing = [k for k in ("theme", "emotion_curve", "character_tendency",
                           "plot_pool", "taboos") if not pack.get(k)]
    if missing:
        raise ValueError(f"{method} constraint_pack 缺失/空字段：{missing}")
    if not isinstance(pack["plot_pool"], list) or len(pack["plot_pool"]) < 3:
        raise ValueError(f"{method} constraint_pack.plot_pool 必须 ≥3 条")
    if not isinstance(pack["taboos"], list) or len(pack["taboos"]) < 1:
        raise ValueError(f"{method} constraint_pack.taboos 必须 ≥1 条")

    # 附加实际使用的 seeds（用于审计记录，特别是 random=true 时由引擎生成的随机种子）
    result["_seeds"] = seeds
    return result


def methods_help() -> dict[str, str]:
    """{method: SEEDS_HELP 口径声明}，供 MCP 工具描述与文档生成。"""
    return {m: getattr(mod, "SEEDS_HELP", "") for m, mod in METHODS.items()}
