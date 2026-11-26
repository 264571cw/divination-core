"""
紫微斗数起局模块（纯查表，确定性）。强项：人物命格、性格成长。

排盘口径声明（流派分歧已参数化）：
- 安命宫采用通行口诀：寅起正月顺数至生月，生月宫起子时【逆数】至生时为
  命宫，【顺数】至生时为身宫。
- 十二宫由命宫逆数：命、兄弟、夫妻、子女、财帛、疾厄、迁移、交友、
  官禄、田宅、福德、父母（通行序）。
- 宫干按五虎遁：甲己起丙寅、乙庚戊寅、丙辛庚寅、丁壬壬寅、戊癸甲寅。
- 五行局由命宫干支纳音定：水2、木3、金4、土5、火6（六十甲子纳音内嵌查表）。
- 安紫微星两种口径（结果不同的已知异说，均已实现，默认歌诀口径）：
    ziwei_rule="gejue"（默认，通行歌诀口径）：局数除日数，商从寅顺数，
    整除即安；余奇逆回、余偶顺行（"六五四三二，酉午亥辰丑"诀）。
    ziwei_rule="mod"（另一程序化异说口径）：x=(局-生日%局)%局，
    偶商加 x、奇商减 x，寅起顺数。两口径在 13日火六局（gejue=亥 / mod=戌）
    等盘上结果不同，测试有参数切换断言。
- 安天府按紫微对宫口诀：寅申同位，子辰、丑卯、巳亥、午戌、未酉互换。
- 十四主星：紫微系逆行（紫微→天机隔一太阳武曲→天同空二廉贞），
  天府系顺行（天府→太阴贪狼巨门天相天梁七杀→空三破军）。

seeds 结构：{yue: 1-12 生月, shi: 1-12 生时(子=1), ri: 1-30 生日,
            nian_gan: "甲"~"癸"(缺省"甲"), ziwei_rule: "gejue"(默认)|"mod"}
同 seeds 必得同盘局。

已知标准盘局（通行口诀原例，测试断言）：
  木三局 27 日生 → 紫微在戌宫（天府对宫在午）。
"""

from __future__ import annotations

SEEDS_HELP = ("{yue: 生月1-12, shi: 生时1-12(子=1), ri: 生日1-30, "
              "nian_gan: '甲'~'癸'(缺省'甲'), ziwei_rule: 'gejue'(默认)|'mod'}")

# 缺省盘局：甲年正月初一子时生（固定常数，确定性优先——随机起局被禁用）
DEFAULT_SEEDS = {"yue": 1, "shi": 1, "ri": 1, "nian_gan": "甲"}

_ZHIS = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
_GANS = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
_SHENG_XIAO_GONG = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移",
                    "交友", "官禄", "田宅", "福德", "父母"]

# 五虎遁：年干 → 寅月干
_WUHU = {"甲": "丙", "乙": "戊", "丙": "庚", "丁": "壬", "戊": "甲",
         "己": "丙", "庚": "戊", "辛": "庚", "壬": "壬", "癸": "甲"}

# 纳音五行（公式查表）：干组 g(甲乙0 丙丁1 戊己2 庚辛3 壬癸4) → 基础五行
# 五行序：0金 1火 2木 3土 4水
_NAYIN_BASE = [0, 4, 1, 3, 2]           # 金 水 火 土 木
_NAYIN_OFF_14 = [4, 2, 2, 4, 3]         # 支组 寅卯/申酉(1,4) 的偏移
_NAYIN_OFF_25 = [1, 4, 1, 2, 2]         # 支组 辰巳/戌亥(2,5) 的偏移
_WUXING = ["金", "火", "木", "土", "水"]
_JU_BY_WUXING = {"水": 2, "木": 3, "金": 4, "土": 5, "火": 6}

# 天府对宫（紫微↔天府对称口诀）
_TIANFU_DUI = {2: 8, 8: 2, 0: 4, 4: 0, 1: 3, 3: 1,
               5: 11, 11: 5, 6: 10, 10: 6, 7: 9, 9: 7}

# 十四主星分布：紫微系逆行 6 星，天府系顺行 8 星（相对紫微/天府的位移）
_ZIWEI_XI = [("紫微", 0), ("天机", -1), ("太阳", -3), ("武曲", -4),
             ("天同", -5), ("廉贞", -8)]
_TIANFU_XI = [("天府", 0), ("太阴", 1), ("贪狼", 2), ("巨门", 3), ("天相", 4),
              ("天梁", 5), ("七杀", 6), ("破军", 10)]

# 十四主星 → constraint 素材（创作向性格表，纯查表）
_STAR_PACK = {
    "紫微": {"theme": "帝王气象、主导全局", "tendency": "统御全局的领袖型人物",
             "plot": ["登顶立威", "大权在握", "定鼎一方"], "taboo": ["忌孤高自许", "忌大权旁落"]},
    "天机": {"theme": "机变谋略、智珠在握", "tendency": "多谋善变的智计型人物",
             "plot": ["设局", "巧变破题", "棋高一着"], "taboo": ["忌机关算尽", "忌多谋少断"]},
    "太阳": {"theme": "光明磊落、照耀四方", "tendency": "磊落付出的奉献型人物",
             "plot": ["公开亮相", "照亮他人", "声望日隆"], "taboo": ["忌锋芒过露", "忌透支自我"]},
    "武曲": {"theme": "刚毅务实、财权在握", "tendency": "刚硬务实的实干型人物",
             "plot": ["打硬仗", "掌握财权", "军功立身"], "taboo": ["忌刚愎自用", "忌为财失义"]},
    "天同": {"theme": "福泽深厚、随遇而安", "tendency": "有福缘的随和型人物",
             "plot": ["贵人提携", "化险为夷", "知足常乐"], "taboo": ["忌耽于安逸", "忌缺乏争心"]},
    "廉贞": {"theme": "执着善变、亦正亦邪", "tendency": "偏执多变的矛盾型人物",
             "plot": ["偏执追求", "情感纠葛", "双面身份"], "taboo": ["忌执念成魔", "忌情债缠身"]},
    "天府": {"theme": "库藏稳健、厚积薄发", "tendency": "稳健经营的山主型人物",
             "plot": ["积累资源", "守成经营", "坐镇一方"], "taboo": ["忌吝于放手", "忌固步自封"]},
    "太阴": {"theme": "阴柔内敛、润物无声", "tendency": "内敛细腻的谋定型人物",
             "plot": ["暗中经营", "润物无声", "母性庇护"], "taboo": ["忌阴郁自伤", "忌见不得光"]},
    "贪狼": {"theme": "欲望多才、长袖善舞", "tendency": "多才多欲的进取型人物",
             "plot": ["多方涉猎", "桃花机缘", "欲望驱动"], "taboo": ["忌贪多不烂", "忌纵欲失度"]},
    "巨门": {"theme": "口舌钻研、一语破的", "tendency": "善辩钻研的暗曜型人物",
             "plot": ["舌战群儒", "揭穿秘密", "口舌是非"], "taboo": ["忌口业招祸", "忌暗昧不白"]},
    "天相": {"theme": "辅佐平衡、印绶护身", "tendency": "忠诚辅佐的调停型人物",
             "plot": ["辅佐明主", "调和矛盾", "印信加持"], "taboo": ["忌缺乏主见", "忌两边讨好"]},
    "天梁": {"theme": "荫庇老成、仗义执言", "tendency": "老成持重的庇护型人物",
             "plot": ["庇护弱小", "仗义执言", "老成定策"], "taboo": ["忌倚老卖老", "忌是非缠身"]},
    "七杀": {"theme": "杀伐决断、破阵先锋", "tendency": "孤勇决绝的杀伐型人物",
             "plot": ["破阵夺旗", "肃清内患", "孤军深入"], "taboo": ["忌滥杀失度", "忌孤注一掷"]},
    "破军": {"theme": "破旧立新、不破不立", "tendency": "敢破敢立的颠覆型人物",
             "plot": ["破局", "颠覆旧制", "另起炉灶"], "taboo": ["忌只破不立", "忌反复无常"]},
}

# 五行局 → 情绪曲线底色
_JU_EMOTION = {
    2: "流动→渗透→成势",   # 水二局
    3: "萌芽→生长→成林",   # 木三局
    4: "磨砺→锐利→断金",   # 金四局
    5: "沉稳→累积→成山",   # 土五局
    6: "炽烈→燎原→余烬",   # 火六局
}


def cast(seeds: dict) -> dict:
    """命宫 → 五行局 → 紫微/天府 → 十四主星。纯函数。"""
    yue = seeds.get("yue")
    shi = seeds.get("shi")
    ri = seeds.get("ri")
    nian_gan = seeds.get("nian_gan", "甲")
    rule = seeds.get("ziwei_rule", "gejue")
    # 2026-09-13: bool 是 int 子类，True 会被当 1 静默入参
    if not (isinstance(yue, int) and not isinstance(yue, bool) and 1 <= yue <= 12):
        raise ValueError("紫微 seeds.yue 必须是 1-12 生月")
    if not (isinstance(shi, int) and not isinstance(shi, bool) and 1 <= shi <= 12):
        raise ValueError("紫微 seeds.shi 必须是 1-12 生时（子=1）")
    if not (isinstance(ri, int) and not isinstance(ri, bool) and 1 <= ri <= 30):
        raise ValueError("紫微 seeds.ri 必须是 1-30 生日")
    if nian_gan not in _GANS:
        raise ValueError(f"紫微 seeds.nian_gan 必须是十天干之一，收到 {nian_gan!r}")
    if rule not in ("gejue", "mod"):
        raise ValueError("紫微 seeds.ziwei_rule 只支持 'gejue'(歌诀口径,默认)/'mod'(异说口径)")

    # 命宫/身宫：寅(2)起正月顺数至生月；生月宫起子时，逆数安命、顺数安身
    yue_gong = (2 + (yue - 1)) % 12
    ming = (yue_gong - (shi - 1)) % 12
    shen = (yue_gong + (shi - 1)) % 12

    # 十二宫：命宫起逆数
    shier = [(_SHENG_XIAO_GONG[i], (ming - i) % 12) for i in range(12)]

    # 宫干：五虎遁（寅干起，顺推至命宫）
    yin_gan = _GANS.index(_WUHU[nian_gan])
    ming_gan = _GANS[(yin_gan + (ming - 2)) % 10]

    # 纳音 → 五行局
    wx = _nayin(_GANS.index(ming_gan), ming)
    ju = _JU_BY_WUXING[wx]

    # 安紫微（两口径）
    if rule == "gejue":
        ziwei = _ziwei_gejue(ri, ju)
    else:
        ziwei = _ziwei_mod(ri, ju)
    tianfu = _TIANFU_DUI[ziwei]

    # 十四主星分布
    stars: dict[int, list[str]] = {}
    for name, d in _ZIWEI_XI:
        stars.setdefault((ziwei + d) % 12, []).append(name)
    for name, d in _TIANFU_XI:
        stars.setdefault((tianfu + d) % 12, []).append(name)

    chart = {
        "ming_gong": _ZHIS[ming],
        "shen_gong": _ZHIS[shen],
        "ming_ganzhi": f"{ming_gan}{_ZHIS[ming]}",
        "wuxing_ju": f"{wx}{ju}局",
        "ju": ju,
        "ziwei": _ZHIS[ziwei],
        "tianfu": _ZHIS[tianfu],
        "shier_gong": [{"gong": n, "zhi": _ZHIS[g]} for n, g in shier],
        "stars": {_ZHIS[g]: s for g, s in sorted(stars.items())},
        "ziwei_rule": rule,
    }

    pack = _interpret(chart)
    return {"chart": chart, "constraint_pack": pack}


def _nayin(gan: int, zhi: int) -> str:
    """六十甲子纳音五行（公式查表，0=金 1=火 2=木 3=土 4=水）。"""
    g, z = gan // 2, zhi // 2
    if z in (0, 3):
        w = _NAYIN_BASE[g]
    elif z in (1, 4):
        w = (_NAYIN_BASE[g] + _NAYIN_OFF_14[g]) % 5
    else:
        w = (_NAYIN_BASE[g] + _NAYIN_OFF_25[g]) % 5
    return _WUXING[w]


def _ziwei_gejue(ri: int, ju: int) -> int:
    """安紫微（歌诀口径）：局数除日数，商从寅顺数；整除即安；
    余数（欠缺数）为奇逆回、为偶顺行。返回地支 0-based 索引。"""
    q = (ri + ju - 1) // ju      # ceil
    r = q * ju - ri              # 欠缺数（整除为 0）
    p = (2 + (q - 1)) % 12       # 寅起顺数 q 宫
    if r == 0:
        return p
    return (p - r) % 12 if r % 2 == 1 else (p + r) % 12


def _ziwei_mod(ri: int, ju: int) -> int:
    """安紫微（mod 异说口径）：x=(局-生日%局)%局；偶商加 x、奇商减 x，
    "寅为 1 顺数至 y"（寅宫计第 1 步）。返回地支 0-based 索引。"""
    x = (ju - ri % ju) % ju
    if x % 2 == 0:
        y = x + ri // ju
    else:
        y = ri // ju - x
    if y < 0:
        y += 12
    return (1 + y) % 12  # 寅(2) 计第 1 步：寅 + (y-1) 步


def _interpret(chart: dict) -> dict:
    """命宫主星 → 人物约束；五行局 → 情绪曲线。"""
    ming_zhi = chart["ming_gong"]
    ming_stars = chart["stars"].get(ming_zhi, [])
    ju = chart["ju"]

    if ming_stars:
        main = ming_stars[0]
        sp = _STAR_PACK[main]
        theme = sp["theme"]
        tendency = sp["tendency"]
        plot = list(sp["plot"])
        taboo = list(sp["taboo"])
        if len(ming_stars) > 1:
            second = _STAR_PACK[ming_stars[1]]
            theme += f"；兼{ming_stars[1]}（{second['theme'].split('、')[0]}）"
            plot.append(second["plot"][0])
            taboo.append(second["taboo"][0])
    else:
        # 命宫无主星：借对宫（简化口径声明）
        dui = (_ZHIS.index(ming_zhi) + 6) % 12
        dui_zhi = _ZHIS[dui]
        dui_stars = chart["stars"].get(dui_zhi, [])
        if dui_stars:
            main = dui_stars[0]
            sp = _STAR_PACK[main]
            theme = f"命宫无主星、借对宫{main}：{sp['theme']}"
            tendency = f"借{main}之性：{sp['tendency']}"
            plot = sp["plot"][:2] + ["借势他宫而发"]
            taboo = sp["taboo"]
        else:
            theme = "命宫无主星、对宫亦空：命由环境塑造"
            tendency = "随环境塑形的开放型人物"
            plot = ["环境塑造", "借势成长", "他宫借星"]
            taboo = ["忌无根漂移", "忌随波逐流"]

    return {
        "theme": theme,
        "emotion_curve": _JU_EMOTION[ju],
        "character_tendency": tendency,
        "plot_pool": plot,
        "taboos": taboo,
    }
