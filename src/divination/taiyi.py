"""
太乙神数起局模块（纯查表，确定性）。三式之首，强项：势力对抗、主客形势、大局。

排盘口径声明（流派分歧已参数化）：
- 上元积年基准 base 默认 10153917（通行算法之一；另有 1937281 等异说，可经
  seeds.base 切换）。
- 太乙游宫宫序默认 order="qian_li"（乾→离→艮→震→兑→坤→坎→巽 顺行八宫、
  不入中五，古籍通行口径；有 2004 年"太乙在艮3宫第3年"古籍原例可验）。
  另一异说 order="qian_kan"（乾→坎→艮→震→巽→离→坤→兑，按后天方位顺行）
  可切换。dun="yin" 时按宫序逆行（阴局简化口径）。
- 太乙入宫：积年%24 得余，每 3 年移一宫，24 年一周；入宫第 1/2/3 年分别
  理天/理地/理人。
- 文昌：积年%18，阳局自武德(申)起顺行十六神，遇乾、坤各重数一次（通行口径）；
  阴局自吕申(寅)起顺行十六神，遇艮、巽各重数一次。十六神方位序为
  子丑艮寅卯辰巽巳午未坤申酉戌乾亥（乾在戌后、亥前，据通行宫位图）。
- 主算/客算/定算：从文昌(主)/始击(客)/定目(定)所在宫起，沿方位顺行至
  太乙前一宫止，途经八正宫（子午卯酉乾坤艮巽）累加其宫分
  （乾1离2艮3震4兑6坤7坎8巽9），间神不计；若在间神则起算为 1。
  此口径与《太乙金镜式经》"主算二十九"原例吻合（"间隔辰多算1"之异说
  未采用，特此声明）。
- 主大将/客大将/定大将：算数弃十用个位；若为整十则以 9 为除数取余（通行口径）。
- 主参将/客参将/定参将：大将宫数×3，弃十用个位；整十以 9 为除数取余
  （《太乙金镜式经》原例：主算29→主大将9宫→主参将27取7宫，有测试断言）。
- 计神：阳局从寅起逆行十二支，阴局从申起逆行十二支（以太岁定）。
- 合神：按地支六合取（子丑、寅亥、卯戌、辰酉、巳申、午未）。
- 始击：计神加于和德(艮)上顺行十六神，文昌所乘之位即始击。
- 定目：合神加于太岁上，文昌随转所乘之位即定目（通行推步）。

seeds 结构：{year: 公元年(必填), base: 10153917(默认), order: "qian_li"(默认)|
            "qian_kan", dun: "yang"(默认)|"yin"}
同 seeds 必得同盘局。

已知标准盘局（古籍原例，测试断言）：
  公元 2004 年（积年 10155921）→ 太乙在艮 3 宫第 3 年（理人）。
"""

from __future__ import annotations

SEEDS_HELP = ("{year: 公元年, base: 10153917(默认,通行口径之一), "
              "order: 'qian_li'(默认)|'qian_kan', dun: 'yang'(默认)|'yin'}")

# 缺省盘局：公元 2026 年（固定常数，确定性优先——随机/当前时间起局被禁用）
DEFAULT_SEEDS = {"year": 2026}

# 太乙宫序（顺行八宫，不入中五）
_GONG_ORDER = {
    "qian_li": ["乾", "离", "艮", "震", "兑", "坤", "坎", "巽"],
    "qian_kan": ["乾", "坎", "艮", "震", "巽", "离", "坤", "兑"],
}
# 太乙宫分（各宫固定数；间神无宫分）
_GONG_FEN = {"乾": 1, "离": 2, "艮": 3, "震": 4, "兑": 6, "坤": 7, "坎": 8, "巽": 9}

# 十六神（方位顺行序，子起）：宫位 → 神名
_SHILIUSHEN = ["地主", "阳德", "和德", "吕申", "高丛", "太阳", "大炅", "大神",
               "大威", "天道", "大武", "武德", "太簇", "阴主", "大义", "阴德"]
# 十二地支序（0-based，0=子）
_DIZHIS = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
# 方位序对应的宫名（与十六神一一对应）
_FANGWEI = ["子", "丑", "艮", "寅", "卯", "辰", "巽", "巳", "午", "未", "坤",
            "申", "酉", "戌", "乾", "亥"]
# 八正宫（有宫分者）
_ZHENGGONG = set("子午卯酉乾坤艮巽")
# 太乙宫名 → 方位序宫名（离/坎/震/兑 在方位序中记为 午/子/卯/酉）
_GONG_TO_FANGWEI = {"离": "午", "坎": "子", "震": "卯", "兑": "酉"}
# 方位序宫名 → 太乙宫名（取宫分用）
_FW_TO_GONG = {"午": "离", "子": "坎", "卯": "震", "酉": "兑"}

# 文昌起数序（18 格）：
# 阳局自武德(申)起沿方位序顺行，遇乾(阴德)、坤(大武)各重数一次：
#   申酉戌乾乾亥子丑艮寅卯辰巽巳午未坤坤
# 阴局自吕申(寅)起顺行，遇艮(和德)、巽(大炅)各重数一次：
#   寅卯辰巽巽巳午未坤申酉戌乾亥子丑艮艮
_WENCHANG_SEQ_YANG = ["武德", "太簇", "阴主", "阴德", "阴德", "大义", "地主",
                      "阳德", "和德", "吕申", "高丛", "太阳", "大炅", "大神",
                      "大威", "天道", "大武", "大武"]
_WENCHANG_SEQ_YIN = ["吕申", "高丛", "太阳", "大炅", "大炅", "大神", "大威",
                     "天道", "大武", "武德", "太簇", "阴主", "阴德", "大义",
                     "地主", "阳德", "和德", "和德"]

# 地支六合（合神）
_LIUHE = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯",
          "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}
# 神名 → 方位序宫名
_SHEN_TO_GONG = {"地主": "子", "阳德": "丑", "和德": "艮", "吕申": "寅",
                 "高丛": "卯", "太阳": "辰", "大炅": "巽", "大神": "巳",
                 "大威": "午", "天道": "未", "大武": "坤", "武德": "申",
                 "太簇": "酉", "阴主": "戌", "大义": "亥", "阴德": "乾"}

# 十六神 → 创作向短象（挑贴题者进 plot_pool/taboos）
_SHEN_MEANING = {
    "地主": {"xiang": "根基之地", "taboo": "忌动摇根基"},
    "阳德": {"xiang": "恩泽广布", "taboo": "忌吝于施恩"},
    "和德": {"xiang": "和合之机", "taboo": "忌破坏和局"},
    "吕申": {"xiang": "文书盟约", "taboo": "忌文书疏漏"},
    "高丛": {"xiang": "聚集之众", "taboo": "忌乌合之众"},
    "太阳": {"xiang": "公开之势", "taboo": "忌过度曝光"},
    "大炅": {"xiang": "火患之危", "taboo": "忌引火烧身"},
    "大神": {"xiang": "神变之事", "taboo": "忌逆神而行"},
    "大威": {"xiang": "威慑之力", "taboo": "忌威极必反"},
    "天道": {"xiang": "顺天之势", "taboo": "忌逆势强为"},
    "大武": {"xiang": "兵戈之象", "taboo": "忌穷兵黩武"},
    "武德": {"xiang": "武功之德", "taboo": "忌以武凌人"},
    "太簇": {"xiang": "乐律之和", "taboo": "忌曲高和寡"},
    "阴主": {"xiang": "暗中之主", "taboo": "忌暗主失位"},
    "大义": {"xiang": "义举之名", "taboo": "忌义名蒙尘"},
    "阴德": {"xiang": "暗积之德", "taboo": "忌阴德外露"},
}

# 太乙八宫 → theme
_GONG_THEME = {
    "乾": "天纲独断、君临全局",
    "离": "光明正大、阳谋昭彰",
    "艮": "山止蓄势、据险而守",
    "震": "雷霆变革、破旧立新",
    "兑": "言说盟约、口舌定局",
    "坤": "厚载养民、以众御敌",
    "坎": "险陷危机、以奇制胜",
    "巽": "风行渗透、以柔克刚",
}


def _taisui(year: int) -> int:
    """公元年 → 地支 0-based 索引（0=子）。2004→申(8)。"""
    return (year - 4) % 12


def cast(seeds: dict) -> dict:
    """积年 → 太乙入宫 → 文昌/计神/始击 → 主客算。纯函数。"""
    year = seeds.get("year")
    base = seeds.get("base", 10153917)
    order_key = seeds.get("order", "qian_li")
    dun = seeds.get("dun", "yang")
    # 2026-09-13: bool 是 int 子类，True 会被当 1 静默入参
    if not isinstance(year, int) or isinstance(year, bool) or year < 0:
        raise ValueError("太乙 seeds.year 必须是公元年整数")
    if not isinstance(base, int) or isinstance(base, bool) or base <= 0:
        raise ValueError("太乙 seeds.base 必须是正整数（上元积年基准）")
    if order_key not in _GONG_ORDER:
        raise ValueError(f"太乙 seeds.order 只支持 {sorted(_GONG_ORDER)}")
    if dun not in ("yang", "yin"):
        raise ValueError("太乙 seeds.dun 只支持 'yang'/'yin'")

    order = list(_GONG_ORDER[order_key])
    if dun == "yin":
        order = list(reversed(order))  # 阴局逆行（简化口径）

    ji_nian = base + year

    # 太乙入宫：积年%24，3 年一宫
    r24 = ji_nian % 24
    if r24 == 0:
        pos, nian = 8, 3
    else:
        pos = (r24 + 2) // 3
        nian = r24 - (pos - 1) * 3
    gong = order[pos - 1]

    # 文昌：积年%18（0→18），阳局自武德(申)起、阴局自吕申(寅)起，各 18 格
    r18 = ji_nian % 18 or 18
    seq = _WENCHANG_SEQ_YANG if dun == "yang" else _WENCHANG_SEQ_YIN
    wenchang = seq[r18 - 1]

    # 计神：阳局寅起逆行，阴局申起逆行（以太岁定）
    taisui = _taisui(year)
    if dun == "yang":
        jishen = (2 - taisui) % 12      # 2=寅(0-based)
    else:
        jishen = (8 - taisui) % 12      # 8=申
    jishen_zhi = _DIZHIS[jishen]

    # 合神：太岁地支六合
    taisui_zhi = _DIZHIS[taisui]
    heshen = _LIUHE[taisui_zhi]

    # 始击：计神加于和德(艮,方位序2)上顺行十六神，文昌所乘即始击
    cpos = _FANGWEI.index(jishen_zhi)        # 计神在方位序中的位置
    wpos = _FANGWEI.index(_SHEN_TO_GONG[wenchang])
    delta = cpos - _FANGWEI.index("艮")      # 计神相对和德的位移
    shiji_gong = _FANGWEI[(wpos + delta) % 16]
    shiji = _SHILIUSHEN[_FANGWEI.index(shiji_gong)]

    # 定目：合神加于太岁上，文昌随转所乘即定目
    hepos = _FANGWEI.index(heshen)
    tpos_fw = _FANGWEI.index(taisui_zhi)
    dingmu_gong = _FANGWEI[(wpos + (tpos_fw - hepos)) % 16]
    dingmu = _SHILIUSHEN[_FANGWEI.index(dingmu_gong)]

    # 主算/客算/定算 + 大小将参将（《太乙金镜式经》通行推步）
    gong_fw = _GONG_TO_FANGWEI.get(gong, gong)  # 太乙宫 → 方位序宫名
    zhu_suan = _suan(_SHEN_TO_GONG[wenchang], gong_fw)
    ke_suan = _suan(shiji_gong, gong_fw)
    ding_suan = _suan(dingmu_gong, gong_fw)
    zhu_dajiang = _dajiang(zhu_suan)
    ke_dajiang = _dajiang(ke_suan)
    ding_dajiang = _dajiang(ding_suan)
    zhu_canjiang = _canjiang(zhu_dajiang)
    ke_canjiang = _canjiang(ke_dajiang)
    ding_canjiang = _canjiang(ding_dajiang)

    # 主客形势
    if zhu_suan > ke_suan:
        zhuke = "主算居上：主角居主位、掌握主动"
    elif ke_suan > zhu_suan:
        zhuke = "客算居上：主角以客入局、以客击主"
    else:
        zhuke = "主客相持：势均力敌、胶着互耗"
    # 主客倒置判定：客大将克主大将宫（按太乙宫分五行简判）
    if zhu_dajiang != ke_dajiang and _ke_gong(ke_dajiang, zhu_dajiang):
        zhuke += "；客大将克主大将——主客倒置之象（明为主、实为客，以客入局、以主收局）"

    chart = {
        "ji_nian": ji_nian,
        "taiyi_gong": gong,
        "taiyi_pos": pos,
        "taiyi_nian": nian,
        "sancai": ["理天", "理地", "理人"][nian - 1],
        "wenchang": wenchang,
        "jishen": jishen_zhi,
        "heshen": heshen,
        "shiji": shiji,
        "dingmu": dingmu,
        "zhu_suan": zhu_suan,
        "ke_suan": ke_suan,
        "ding_suan": ding_suan,
        "zhu_dajiang": zhu_dajiang,
        "ke_dajiang": ke_dajiang,
        "ding_dajiang": ding_dajiang,
        "zhu_canjiang": zhu_canjiang,
        "ke_canjiang": ke_canjiang,
        "ding_canjiang": ding_canjiang,
        "zhuke": zhuke,
        "order": order_key,
        "dun": dun,
    }

    # 十六神挑 2~3 个贴题的（文昌与始击 + 太乙宫对位神）
    shen_picked = [wenchang, shiji]
    taisui_shen = _SHILIUSHEN[taisui % 16]
    if taisui_shen not in shen_picked:
        shen_picked.append(taisui_shen)

    pack = {
        "theme": f"太乙入{gong}宫：{_GONG_THEME[gong]}",
        "emotion_curve": f"{'天时高悬' if nian == 1 else '地利渐固' if nian == 2 else '人事角力'}→"
                         f"{'格局落定' if dun == 'yang' else '格局逆转'}→{_GONG_THEME[gong].split('、')[1]}",
        "character_tendency": zhuke,
        "plot_pool": [_SHEN_MEANING[s]["xiang"] for s in shen_picked[:2]]
                     + [f"太乙{_sancai_word(nian)}之局"],
        "taboos": [_SHEN_MEANING[s]["taboo"] for s in shen_picked[:2]]
                  + ["忌主客不明"],
    }
    return {"chart": chart, "constraint_pack": pack}


def _sancai_word(nian: int) -> str:
    return {1: "理天", 2: "理地", 3: "理人"}[nian]


def _suan(start_gong: str, taiyi_gong: str) -> int:
    """主/客算（简化教学口径）：从 start_gong 顺行至太乙前一宫，正宫累加宫分。

    start_gong 落间神则起算为 1；途经正宫加宫分，间神不计。
    """
    if start_gong not in _FANGWEI:
        raise ValueError(f"非法宫位: {start_gong}")
    s = _FANGWEI.index(start_gong)
    t = _FANGWEI.index(taiyi_gong)
    gong_fen = lambda g: _GONG_FEN[_FW_TO_GONG.get(g, g)]
    total = 1 if start_gong not in _ZHENGGONG else gong_fen(start_gong)
    p = (s + 1) % 16
    while True:
        g = _FANGWEI[p]
        if p == t:            # 数至太乙宫（不含）止
            break
        if g in _ZHENGGONG:
            total += gong_fen(g)
        p = (p + 1) % 16
    return total


def _dajiang(suan: int) -> int:
    """主/客/定大将：弃十用个位；整十则以 9 为除数取余（通行口径）。"""
    if suan % 10 == 0:
        d = (suan // 10) % 9
        return d if d != 0 else 9
    return suan % 10


def _canjiang(dajiang: int) -> int:
    """主/客/定参将：大将宫数×3，弃十用个位；整十以 9 为除数取余。
    《太乙金镜式经》原例：主算29→主大将9宫→主参将27取7宫。"""
    return _dajiang(dajiang * 3)


def _ke_gong(g1: int, g2: int) -> bool:
    """宫数五行相克（太乙宫分五行简判：乾兑金、离火、震巽木、坎水、艮坤土）。"""
    wx = {1: "金", 2: "火", 3: "土", 4: "木", 6: "金", 7: "土", 8: "水", 9: "木"}
    KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    return wx.get(g1) is not None and wx.get(g2) is not None and KE[wx[g1]] == wx[g2]
