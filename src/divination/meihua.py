"""
梅花易数起局模块（纯查表，确定性）。

排盘口径声明：
- 八卦取数采用【先天八卦数】通行口径：乾1 兑2 离3 震4 巽5 坎6 艮7 坤8。
- 体用判定采用【动爻定体用】通行口径：动爻在下卦(1-3爻)→下卦为用、上卦为体；
  动爻在上卦(4-6爻)→上卦为用、下卦为体。另一异说"以世应定体用"（纳甲法，
  用于无动爻之静卦）本版未实现：seeds 传 tiyong="static_yao" 会显式报错。
- 互卦取本卦二三四爻为下互、三四五爻为上互（通行取法）。
- 体用生克按五行：体生用=泄(付出)、用生体=得助、体克用=可成(费力)、
  用克体=受制、比和=相携。

seeds 结构：{shang: 1-8 上卦先天数, xia: 1-8 下卦先天数, yao: 1-6 动爻,
            tiyong?: "moving_line"(默认，唯一支持口径)}
同 seeds 必得同盘局（纯查表，无随机、无时间依赖）。

已知标准盘局（观梅占，辰年十二月十七日申时）：
  上卦数2(兑)、下卦数3(离)、动爻1 → 本卦泽火革、互卦天风姤、变卦泽山咸。
"""

from __future__ import annotations

SEEDS_HELP = (
    "{shang: 上卦先天数1-8, xia: 下卦先天数1-8, yao: 动爻1-6, "
    "tiyong: 'moving_line'(默认,动爻定体用;static_yao纳甲法未实现)}"
)

# 缺省盘局：乾为天动初爻（固定常数，确定性优先——随机起局被禁用）
DEFAULT_SEEDS = {"shang": 1, "xia": 1, "yao": 1}

# 先天八卦：数 → (名, 五行, 爻象[下→上, 1阳0阴], 性情)
_BAGUA: dict[int, dict] = {
    1: {"name": "乾", "wuxing": "金", "yao": [1, 1, 1], "xing": "刚健进取"},
    2: {"name": "兑", "wuxing": "金", "yao": [1, 1, 0], "xing": "喜悦善言"},
    3: {"name": "离", "wuxing": "火", "yao": [1, 0, 1], "xing": "光明热烈"},
    4: {"name": "震", "wuxing": "木", "yao": [1, 0, 0], "xing": "震动果决"},
    5: {"name": "巽", "wuxing": "木", "yao": [0, 1, 1], "xing": "柔顺渗透"},
    6: {"name": "坎", "wuxing": "水", "yao": [0, 1, 0], "xing": "险陷多智"},
    7: {"name": "艮", "wuxing": "土", "yao": [0, 0, 1], "xing": "静止稳重"},
    8: {"name": "坤", "wuxing": "土", "yao": [0, 0, 0], "xing": "承载包容"},
}

# 六十四卦组合名：{上卦名: {下卦名: 卦名}}（通行卦名表，
# 已对照《周易》六十四卦序全量校验，测试 TestMeihuaGuaNameTable 兜底防写反）
_GUA_NAME: dict[str, dict[str, str]] = {
    "乾": {"乾": "乾为天", "兑": "天泽履", "离": "天火同人", "震": "天雷无妄",
           "巽": "天风姤", "坎": "天水讼", "艮": "天山遁", "坤": "天地否"},
    "兑": {"乾": "泽天夬", "兑": "兑为泽", "离": "泽火革", "震": "泽雷随",
           "巽": "泽风大过", "坎": "泽水困", "艮": "泽山咸", "坤": "泽地萃"},
    "离": {"乾": "火天大有", "兑": "火泽睽", "离": "离为火", "震": "火雷噬嗑",
           "巽": "火风鼎", "坎": "火水未济", "艮": "火山旅", "坤": "火地晋"},
    "震": {"乾": "雷天大壮", "兑": "雷泽归妹", "离": "雷火丰", "震": "震为雷",
           "巽": "雷风恒", "坎": "雷水解", "艮": "雷山小过", "坤": "雷地豫"},
    "巽": {"乾": "风天小畜", "兑": "风泽中孚", "离": "风火家人", "震": "风雷益",
           "巽": "巽为风", "坎": "风水涣", "艮": "风山渐", "坤": "风地观"},
    "坎": {"乾": "水天需", "兑": "水泽节", "离": "水火既济", "震": "水雷屯",
           "巽": "水风井", "坎": "坎为水", "艮": "水山蹇", "坤": "水地比"},
    "艮": {"乾": "山天大畜", "兑": "山泽损", "离": "山火贲", "震": "山雷颐",
           "巽": "山风蛊", "坎": "山水蒙", "艮": "艮为山", "坤": "山地剥"},
    "坤": {"乾": "地天泰", "兑": "地泽临", "离": "地火明夷", "震": "地雷复",
           "巽": "地风升", "坎": "地水师", "艮": "地山谦", "坤": "坤为地"},
}

# 生克 → (theme 主词, emotion 曲线, 立场词, 禁忌)
_SHENGKE: dict[str, dict] = {
    "体生用": {"theme": "主动付出、先舍后得", "emotion": "充实→消耗→回馈",
               "stance": "主动付出的给予者", "taboos": ["忌只出不进", "忌强求回报"]},
    "用生体": {"theme": "贵人相助、外力滋养", "emotion": "困顿→获助→滋润",
               "stance": "受外力扶持的受益者", "taboos": ["忌依赖成性", "忌错失良机"]},
    "体克用": {"theme": "主动掌控、事可成但费力", "emotion": "压力→攻坚→成事",
               "stance": "掌握主动的攻坚者", "taboos": ["忌轻敌冒进", "忌半途而废"]},
    "用克体": {"theme": "被动受制、以守为攻", "emotion": "压制→隐忍→转机",
               "stance": "被压制的守势者", "taboos": ["忌硬碰硬", "忌沉不住气"]},
    "比和":  {"theme": "同道相携、势均力敌", "emotion": "平和→共振→共进",
               "stance": "与对手/盟友同频者", "taboos": ["忌内耗", "忌无所作为"]},
}

# 八卦 → (意象, 情节池, 落点词)
_GUA_MEANING: dict[str, dict] = {
    "乾": {"yi": "天纲独断", "plot": ["正面出击", "登顶立威", "力排众议"], "luo": "登顶立威收局"},
    "兑": {"yi": "言说盟约", "plot": ["社交结盟", "言辞交锋", "欢聚生变"], "luo": "言和聚势收局"},
    "离": {"yi": "光明炽烈", "plot": ["高光时刻", "真相曝光", "燎原之势"], "luo": "光明正大收场"},
    "震": {"yi": "雷霆惊变", "plot": ["突发惊变", "奇兵突袭", "破而后立"], "luo": "惊雷定局"},
    "巽": {"yi": "风行渗透", "plot": ["暗线渗透", "潜移默化", "情报暗战"], "luo": "渗透成势收局"},
    "坎": {"yi": "险陷危机", "plot": ["身陷绝境", "连环危机", "险中求存"], "luo": "险中脱困"},
    "艮": {"yi": "山止蓄势", "plot": ["蛰伏守静", "以静制动", "据险而守"], "luo": "止步立基"},
    "坤": {"yi": "厚载包容", "plot": ["隐忍积累", "以柔克刚", "暗中布局"], "luo": "厚积收官"},
}


def _bao_to_name(yao: list[int]) -> str:
    """三爻位型 → 八卦名。"""
    for num, info in _BAGUA.items():
        if info["yao"] == yao:
            return info["name"]
    raise ValueError(f"非法爻位型: {yao}")


def cast(seeds: dict) -> dict:
    """排盘 + 解盘翻译。纯函数：同 seeds 必得同盘局。"""
    shang = seeds.get("shang")
    xia = seeds.get("xia")
    yao = seeds.get("yao")
    tiyong = seeds.get("tiyong", "moving_line")

    # 2026-09-13: bool 是 int 子类，True 会被当 1 静默入参（乾卦）
    if isinstance(shang, bool) or isinstance(xia, bool) \
            or shang not in _BAGUA or xia not in _BAGUA:
        raise ValueError("梅花 seeds.shang/xia 必须是 1-8 的先天八卦数")
    if isinstance(yao, bool) or not isinstance(yao, int) or not 1 <= yao <= 6:
        raise ValueError("梅花 seeds.yao 必须是 1-6 的动爻")
    if tiyong != "moving_line":
        raise ValueError(
            "本实现采用'动爻定体用'口径（moving_line）；"
            "'以世应定体用'为纳甲法异说，本版未实现")

    shang_g = _BAGUA[shang]
    xia_g = _BAGUA[xia]
    ben = _GUA_NAME[shang_g["name"]][xia_g["name"]]

    # 体用：动爻所在卦为用，另一卦为体
    if yao <= 3:
        ti, yong = shang_g, xia_g   # 动爻在下卦 → 下卦为用、上卦为体
        ti_pos, yong_pos = "上卦", "下卦"
    else:
        ti, yong = xia_g, shang_g   # 动爻在上卦 → 上卦为用、下卦为体
        ti_pos, yong_pos = "下卦", "上卦"

    # 互卦：本卦六爻(下卦+上卦)，二三四爻=下互，三四五爻=上互
    yao_list = xia_g["yao"] + shang_g["yao"]  # 下→上共 6 爻
    hu_xia = _bao_to_name(yao_list[1:4])      # 爻2、3、4
    hu_shang = _bao_to_name(yao_list[2:5])    # 爻3、4、5
    hu = _GUA_NAME[hu_shang][hu_xia]

    # 变卦：动爻所在卦（=用卦）对应爻变，另一卦不动
    idx = yao - 1 if yao <= 3 else yao - 4  # 动爻在动卦中的位置(0-2)
    dong_yao = yong["yao"]  # 动卦=用卦
    changed = list(dong_yao)
    changed[idx] = 1 - changed[idx]
    changed_name = _bao_to_name(changed)
    if yao <= 3:
        bian = _GUA_NAME[shang_g["name"]][changed_name]
    else:
        bian = _GUA_NAME[changed_name][xia_g["name"]]

    # 体用生克
    relation = _shengke(ti["wuxing"], yong["wuxing"])

    chart = {
        "ben_gua": ben,
        "hu_gua": hu,
        "bian_gua": bian,
        "ti_gua": ti["name"],
        "yong_gua": yong["name"],
        "ti_pos": ti_pos,
        "dong_yao": yao,
        "shengke": relation,
    }

    sk = _SHENGKE[relation]
    # 上下卦意象去重：上下同卦（如乾+乾）只取一次，避免「天纲独断+天纲独断」
    yi_up = _GUA_MEANING[shang_g['name']]['yi']
    yi_down = _GUA_MEANING[xia_g['name']]['yi']
    ben_yi = yi_up if yi_up == yi_down else f"{yi_up}·{yi_down}"
    luo = _GUA_MEANING[changed_name]["luo"]
    pack = {
        # theme 去「本卦X：」括号冗余（本卦名 chart 已存）、去重复意象，
        # 融合卦意象与生克主词——对齐 cast_oracle 的精炼风格
        "theme": f"{ben_yi}，{sk['theme']}",
        # emotion_curve 去「变卦X：」括号，保留生克情绪弧
        "emotion_curve": sk['emotion'],
        # 人物倾向以 stance 为核心，体卦性情收进括注
        "character_tendency": f"{sk['stance']}（体{ti['name']}·{ti['xing']}）",
        # 末条由机械的「落点前的最后一段」改为变卦落点本身（情节走向）
        "plot_pool": (
            _GUA_MEANING[hu_xia]["plot"][:2]
            + _GUA_MEANING[hu_shang]["plot"][:1]
            + [luo]),
        # 去自指的「X卦落点（Y）」，直接对落点设禁忌
        "taboos": sk["taboos"] + [f"忌偏离{luo}"],
    }
    return {"chart": chart, "constraint_pack": pack}


def _shengke(w1: str, w2: str) -> str:
    """体 w1 对用 w2 的生克关系。"""
    if w1 == w2:
        return "比和"
    sheng = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    if sheng[w1] == w2:
        return "体生用"
    if sheng[w2] == w1:
        return "用生体"
    ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    if ke[w1] == w2:
        return "体克用"
    return "用克体"
