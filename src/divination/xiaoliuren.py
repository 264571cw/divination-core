"""
小六壬起局模块（纯查表，确定性）。俗称"诸葛马前课""掐指一算"。

排盘口径声明：
- 六神序固定顺行：大安→留连→速喜→赤口→小吉→空亡（掌诀六位，永不变序）。
- 起法采用通行"月上起日、日上起时"口径：以大安起正月，月落点起初一，
  日落点起子时，时落点即占断格局；任意三数可替代月日时（随机取数法，
  本模块直接以三数入 seeds，效果同报数）。
- 吉凶断：大安/速喜/小吉为吉，留连/赤口/空亡为凶（通行断法）。

seeds 结构：{yue: 正整数, ri: 正整数, shi: 正整数}（三数任意正整数，
              内部按模六顺行推落点）
同 seeds 必得同盘局。

已知标准盘局（三月初五辰时，即 3/5/5）：
  月3→速喜，日5→大安，时5(辰)→小吉。最终落点：小吉。
"""

from __future__ import annotations

SEEDS_HELP = "{yue: 任意正整数, ri: 任意正整数, shi: 任意正整数}（三数可替代月日时）"

# 缺省盘局：正月初一子时（固定常数，确定性优先——随机起局被禁用）
DEFAULT_SEEDS = {"yue": 1, "ri": 1, "shi": 1}

# 六神序（顺行，固定）：{名: (吉凶, 五行, 所临神, 断辞)}
_LIUSHEN: list[tuple[str, dict]] = [
    ("大安", {"jixiong": "吉", "wuxing": "木", "shen": "青龙", "duan": "身未动，事事昌"}),
    ("留连", {"jixiong": "凶", "wuxing": "水", "shen": "玄武", "duan": "卒未归，事拖延"}),
    ("速喜", {"jixiong": "吉", "wuxing": "火", "shen": "朱雀", "duan": "人便至，喜事速"}),
    ("赤口", {"jixiong": "凶", "wuxing": "金", "shen": "白虎", "duan": "官事凶，口舌生"}),
    ("小吉", {"jixiong": "吉", "wuxing": "木", "shen": "六合", "duan": "人来喜，事可成"}),
    ("空亡", {"jixiong": "凶", "wuxing": "土", "shen": "勾陈", "duan": "音信稀，谋事空"}),
]

# 六神 → constraint_pack 五字段映射（纯查表）
_PACK: dict[str, dict] = {
    "大安": {
        "theme": "安定守成、根基稳固", "emotion": "平和→安稳→有余",
        "tendency": "按兵不动、静候佳音",
        "plot": ["按部就班推进", "守成固本", "以静制动"],
        "taboo": ["忌冒进", "忌远行生变"],
    },
    "留连": {
        "theme": "拖延纠缠、事未归位", "emotion": "焦灼→反复→渐明",
        "tendency": "被琐事牵制、欲速不达",
        "plot": ["反复拉扯", "行程延误", "被外务牵制"],
        "taboo": ["忌快刀斩乱麻", "忌轻信许诺"],
    },
    "速喜": {
        "theme": "喜讯将至、时机成熟", "emotion": "期待→惊喜→趁势",
        "tendency": "反应迅速、抢占先机",
        "plot": ["喜讯突至", "机遇稍纵即逝", "趁势而为"],
        "taboo": ["忌迟疑不决", "忌乐极生悲"],
    },
    "赤口": {
        "theme": "口舌之争、是非缠身", "emotion": "冲突→对峙→平息",
        "tendency": "陷入争执、锋芒毕露",
        "plot": ["口角之争", "官非纠葛", "误会加深"],
        "taboo": ["忌口无遮拦", "忌正面硬刚"],
    },
    "小吉": {
        "theme": "和合渐成、值得坚持", "emotion": "期待→坚持→结果",
        "tendency": "与人合力、稳中求成",
        "plot": ["和谈结盟", "合作推进", "坚持终有果"],
        "taboo": ["忌半途而废", "忌孤军独行"],
    },
    "空亡": {
        "theme": "落空无凭、宜守不宜攻", "emotion": "期待→落空→重整",
        "tendency": "计划受阻、被迫转向",
        "plot": ["计划落空", "扑空而返", "转而他图"],
        "taboo": ["忌强求不得", "忌重蹈覆辙"],
    },
}


def cast(seeds: dict) -> dict:
    """三数推六神落点。纯函数：同 seeds 必得同盘局。"""
    yue = seeds.get("yue")
    ri = seeds.get("ri")
    shi = seeds.get("shi")
    # 2026-09-13: bool 是 int 子类，True 会被当 1 静默入参
    if not all(isinstance(v, int) and not isinstance(v, bool) and v >= 1
               for v in (yue, ri, shi)):
        raise ValueError("小六壬 seeds.yue/ri/shi 必须是 ≥1 的整数（三数可替代月日时）")

    # 大安起正月：月落点；月上起初一：日落点；日上起子时：时落点。
    # 顺行推演等价于 (月+日+时-3) mod 6。
    idx = (yue + ri + shi - 3) % 6
    name, info = _LIUSHEN[idx]

    chart = {
        "luo_shen": name,
        "jixiong": info["jixiong"],
        "wuxing": info["wuxing"],
        "lin_shen": info["shen"],
        "duan_ci": info["duan"],
        "liushen_order": [n for n, _ in _LIUSHEN],
    }

    p = _PACK[name]
    pack = {
        "theme": p["theme"],
        "emotion_curve": p["emotion"],
        "character_tendency": p["tendency"],
        "plot_pool": p["plot"],
        "taboos": p["taboo"],
    }
    return {"chart": chart, "constraint_pack": pack}
