"""
大六壬起局模块（纯查表，确定性）。三式之一，强项：谋略决断、事态发展过程。

排盘口径声明：
- 地盘十二支固定（子→亥顺布）；天盘按"月将加时，顺行十二辰"起（通行口径）。
- 四课按通行寄宫表起课：甲课在寅、乙课在辰、丙戊在巳、丁己在未、
  庚在申、辛在戌、壬在亥、癸在丑（子午卯酉四正不寄）。
- 三传按九宗门次序取（2026-08-19 起九宗门齐备）：
  ① 贼克法（下贼上=重审课，上克下=元首课）
  ② 比用法（多课有克取与日干阴阳比者，知一课）
  ③ 涉害法（俱比俱不比取受克最深者发用；并列取孟=见机课、仲=察微课、
     再并列取干上神=缀瑕课）
  ④ 遥克法（无克时神克日干=蒿矢、干克神=弹射）
  ⑤ 昴星法（无克无遥且四课全备：阳日取地盘酉上神=虎视格，
     阴日取天盘酉下神=冬蛇掩目格）
  ⑥ 别责法（四课三备：阳日取干五合之干上神，阴日取日支三合顺下一字上神）
  ⑦ 八专法（干支同宫四课两备：阳日干上神顺行三位、阴日支上神逆行三位，
     连本位数；中末俱取干上神）
  ⑧ 伏吟法（月将=占时：有克仍按克，无克阳日取干上神=自任、阴日取支上神
     =自信；中传取初传所刑，初传自刑则中传颠倒日辰，中传又自刑则末传取冲）
  ⑨ 反吟法（月将与占时相冲：有克仍按克、中传取冲末传取刑；无克为井栏射，
     取驿马发用、中传支上神、末传干上神）
- 涉害深度口径：从受克之神所在宫起顺行地盘回归本位（12 宫），数途中
  所乘天盘字克此受克之神者，多者为初传（通行口径）。
- 伏吟/反吟有克时中末传的"先冲后刑"细口径各书有异，本实现采用
  上列通行歌诀口径并在课名中标注，不作唯一权威声明。

seeds 结构：{ri_gan: "甲"~"癸", ri_zhi: "子"~"亥", shi: "子"~"亥"(占时),
            yuejiang: "子"~"亥"(月将)}
同 seeds 必得同盘局。

已知标准盘局（教材标准课，用作测试断言）：
1. 丁丑日子时申将 → 元首课，初巳中丑末酉。
2. 丙戌日巳时申将 → 重审课，初申中亥末寅。
3. 甲寅日寅将寅时 → 伏吟课（自任），初寅中巳末申（六甲伏吟寅巳申）。
4. 辛丑日午时子将 → 反吟课（井栏射），初亥中未末辰（驿马亥）。
5. 戊寅日辰将子时 → 昴星课（虎视），初丑中午末酉。
6. 丁亥日寅时巳将 → 昴星课（冬蛇掩目），初午中戌末寅。
7. 丙辰日午将巳时 → 别责课，初亥中末俱午。
8. 丁未日未将申时 → 八专课，初卯中末俱午。
"""

from __future__ import annotations

SEEDS_HELP = ("{ri_gan: '甲'~'癸' 日干, ri_zhi: '子'~'亥' 日支, "
              "shi: '子'~'亥' 占时, yuejiang: '子'~'亥' 月将}")

# 缺省盘局：甲子日子时子将（固定常数，确定性优先——随机起局被禁用）
DEFAULT_SEEDS = {"ri_gan": "甲", "ri_zhi": "子", "shi": "子", "yuejiang": "子"}

_ZHIS = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
_GANS = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]

# 五行：天干/地支 → 五行
_GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
           "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
_ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
           "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}

# 十干寄宫（通行口径；子午卯酉四正不寄）
_JIGONG = {"甲": "寅", "乙": "辰", "丙": "巳", "丁": "未", "戊": "巳",
           "己": "未", "庚": "申", "辛": "戌", "壬": "亥", "癸": "丑"}

# 十二支冲/刑/三合/驿马（通行表）
_CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑", "寅": "申", "申": "寅",
          "卯": "酉", "酉": "卯", "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳"}
_XING = {"子": "卯", "卯": "子", "寅": "巳", "巳": "申", "申": "寅",
         "丑": "戌", "戌": "未", "未": "丑",
         "辰": "辰", "午": "午", "酉": "酉", "亥": "亥"}  # 辰午酉亥自刑
# 三合局"顺下一字"（别责阴日"支前三合取"：酉→丑，教材口径）
_SANHE_NEXT = {"申": "子", "子": "辰", "辰": "申", "寅": "午", "午": "戌",
               "戌": "寅", "巳": "酉", "酉": "丑", "丑": "巳", "亥": "卯",
               "卯": "未", "未": "亥"}
# 驿马（申子辰→寅，寅午戌→申，巳酉丑→亥，亥卯未→巳）
_YIMA = {"申": "寅", "子": "寅", "辰": "寅", "寅": "申", "午": "申", "戌": "申",
         "巳": "亥", "酉": "亥", "丑": "亥", "亥": "巳", "卯": "巳", "未": "巳"}
# 天干五合
_WUHE = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛", "辛": "丙",
         "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}
# 孟仲季（涉害并列取用序）
_MENG = set("寅申巳亥")
_ZHONG = set("子午卯酉")

# 地支类象（简化创作向）：{象, 情节, 禁忌}——三传翻译用
_ZHI_MEANING: dict[str, dict] = {
    "子": {"xiang": "暗流初动", "plot": ["暗线启动", "夜间行动"], "taboo": "忌见不得光"},
    "丑": {"xiang": "田宅积累", "plot": ["盘踞经营", "蓄养实力"], "taboo": "忌困守一隅"},
    "寅": {"xiang": "文书功曹", "plot": ["文书契约", "官面交涉"], "taboo": "忌文书疏漏"},
    "卯": {"xiang": "门户出行", "plot": ["出行动身", "越门而入"], "taboo": "忌门户不防"},
    "辰": {"xiang": "抗争天罡", "plot": ["正面冲突", "压服对手"], "taboo": "忌轻启战端"},
    "巳": {"xiang": "惊变腾蛇", "plot": ["突发惊变", "虚惊一场"], "taboo": "忌被假象迷惑"},
    "午": {"xiang": "公开朱雀", "plot": ["公开亮相", "传檄四方"], "taboo": "忌口舌招祸"},
    "未": {"xiang": "宴乐小吉", "plot": ["宴饮交际", "庆功休整"], "taboo": "忌乐极生悲"},
    "申": {"xiang": "道路传送", "plot": ["长途传讯", "转机在途"], "taboo": "忌途中断链"},
    "酉": {"xiang": "酒宴阴谋", "plot": ["宴中设局", "暗盟密约"], "taboo": "忌酒色误事"},
    "戌": {"xiang": "欺诈天魁", "plot": ["欺瞒骗局", "诈降反间"], "taboo": "忌轻信于人"},
    "亥": {"xiang": "暗昧登明", "plot": ["暗昧之事", "隐情浮出"], "taboo": "忌暗昧不清"},
}


def _zhi_index(z: str) -> int:
    if z not in _ZHIS:
        raise ValueError(f"非法地支: {z!r}（可用：{''.join(_ZHIS)}）")
    return _ZHIS.index(z)


def _ke(w1: str, w2: str) -> bool:
    """五行 w1 克 w2。"""
    KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    return KE[w1] == w2


def cast(seeds: dict) -> dict:
    """月将加时 → 四课 → 三传（九宗门）。纯函数。"""
    ri_gan = seeds.get("ri_gan")
    ri_zhi = seeds.get("ri_zhi")
    shi = seeds.get("shi")
    yuejiang = seeds.get("yuejiang")
    if ri_gan not in _GANS:
        raise ValueError(f"seeds.ri_gan 必须是十天干之一，收到 {ri_gan!r}")
    if ri_zhi not in _ZHIS or shi not in _ZHIS or yuejiang not in _ZHIS:
        raise ValueError("seeds.ri_zhi/shi/yuejiang 必须是十二地支之一")
    # 2026-09-13 修复：六十甲子要求干支奇偶同配——"甲丑日"历法上不存在，
    # 此前静默接受并起出完整错盘（random_seeds 生成侧有校验，输入侧没有）
    if (_GANS.index(ri_gan) - _zhi_index(ri_zhi)) % 2 != 0:
        raise ValueError(
            f"六壬 seeds.ri_gan/ri_zhi 干支奇偶不配：{ri_gan}{ri_zhi} 不是合法六十甲子日干支")

    g = _zhi_index(yuejiang)
    s = _zhi_index(shi)
    z = _zhi_index(ri_zhi)

    # 天盘：月将加时，顺行十二辰。tianpan[p] = 地盘 p 位所乘天盘字。
    tianpan = [_ZHIS[(g + (p - s)) % 12] for p in range(12)]

    # 四课：干上/干阴/支上/支阴
    jigong = _zhi_index(_JIGONG[ri_gan])
    gan_shang = tianpan[jigong]
    gan_yin = tianpan[_zhi_index(gan_shang)]
    zhi_shang = tianpan[z]
    zhi_yin = tianpan[_zhi_index(zhi_shang)]
    sike = [
        {"ke": 1, "xia": ri_gan, "shang": gan_shang},
        {"ke": 2, "xia": gan_shang, "shang": gan_yin},
        {"ke": 3, "xia": ri_zhi, "shang": zhi_shang},
        {"ke": 4, "xia": zhi_shang, "shang": zhi_yin},
    ]

    sanchuan = _sanchuan(ri_gan, ri_zhi, yuejiang, shi, sike, tianpan)

    chart = {
        "yuejiang": yuejiang,
        "zhan_shi": shi,
        "ri": f"{ri_gan}{ri_zhi}",
        "tianpan": dict(zip(_ZHIS, tianpan)),
        "sike": sike,
        "sanchuan": sanchuan,
    }

    pack = _interpret(sanchuan)
    return {"chart": chart, "constraint_pack": pack}


# ── 九宗门 ────────────────────────────────────────────────

def _sanchuan(ri_gan: str, ri_zhi: str, yuejiang: str, shi: str,
              sike: list[dict], tianpan: list[str]) -> dict:
    """九宗门起三传（贼克/比用/涉害/遥克/昴星/别责/八专/伏吟/反吟）。"""
    gan_yang = _GANS.index(ri_gan) % 2 == 0  # 甲丙戊庚壬=阳

    zei, ke = _find_ke(sike)

    # 伏吟/反吟课优先判定（有克仍按克取初传）
    if yuejiang == shi:
        return _fuyin(ri_gan, ri_zhi, sike, tianpan, zei, ke, gan_yang)
    if _CHONG[yuejiang] == shi:
        return _fanyin(ri_gan, ri_zhi, sike, tianpan, zei, ke, gan_yang)

    # 贼克/比用/涉害
    if zei or ke:
        pool = zei if zei else ke
        chu, ke_name = _ze_kb_shehai(pool, tianpan, gan_yang, is_zei=bool(zei))
        zhong = tianpan[_zhi_index(chu)]
        mo = tianpan[_zhi_index(zhong)]
        return {"chu": chu, "zhong": zhong, "mo": mo, "ke_name": ke_name,
                "zongmen": "贼克法" if len(pool) == 1 else
                           ("比用法" if len(pool) == 2 else "涉害法")}

    # 遥克
    gan_wx = _GAN_WX[ri_gan]
    shen_ke = [k for k in sike if _ke(_ZHI_WX[k["shang"]], gan_wx)]
    gan_ke = [k for k in sike if _ke(gan_wx, _ZHI_WX[k["shang"]])]
    if shen_ke or gan_ke:
        pool = shen_ke if shen_ke else gan_ke
        chu, ke_name = _ze_kb_shehai(pool, tianpan, gan_yang, is_zei=bool(shen_ke))
        if shen_ke:
            ke_name = "蒿矢课（遥克）" if len(shen_ke) == 1 else ke_name
        else:
            ke_name = "弹射课（遥克）" if len(gan_ke) == 1 else ke_name
        zhong = tianpan[_zhi_index(chu)]
        mo = tianpan[_zhi_index(zhong)]
        return {"chu": chu, "zhong": zhong, "mo": mo, "ke_name": ke_name,
                "zongmen": "遥克法"}

    # 无克无遥：按四课备数取昴星/别责/八专
    shangs = [k["shang"] for k in sike]
    bei = len(set(shangs))
    if bei == 4:
        return _maoxing(ri_gan, sike, tianpan)
    if bei == 3:
        return _bieze(ri_gan, ri_zhi, sike, tianpan)
    return _bazhuan(ri_gan, sike, tianpan)


def _find_ke(sike: list[dict]) -> tuple[list[dict], list[dict]]:
    """四课找克：zei=下克上（贼），ke=上克下（克）。"""
    zei, ke = [], []
    for k in sike:
        xia_wx = _ZHI_WX[k["xia"]] if k["xia"] in _ZHIS else _GAN_WX[k["xia"]]
        shang_wx = _ZHI_WX[k["shang"]]
        if xia_wx == shang_wx:
            continue
        if _ke(xia_wx, shang_wx):
            zei.append(k)
        elif _ke(shang_wx, xia_wx):
            ke.append(k)
    return zei, ke


_YANG_ZHI = set(_ZHIS[0::2])  # 阳支：子寅辰午申戌


def _ze_kb_shehai(pool: list[dict], tianpan: list[str],
                  gan_yang: bool, is_zei: bool = True) -> tuple[str, str]:
    """贼克→比用→涉害：返回 (初传上神, 课名)。"""
    if len(pool) == 1:
        return pool[0]["shang"], ("重审课（下贼上）" if is_zei
                                  else "元首课（上克下）")
    # 比用：取与日干阴阳比者（阳日用阳支，阴日用阴支）
    hits = ([k for k in pool if k["shang"] in _YANG_ZHI] if gan_yang
            else [k for k in pool if k["shang"] not in _YANG_ZHI])
    if len(hits) == 1:
        return hits[0]["shang"], "比用课（知一）"
    # 涉害：取受克最深者
    return _shehai(pool, tianpan)


def _shehai(pool: list[dict], tianpan: list[str]) -> tuple[str, str]:
    """涉害法：受克最深者发用；并列取孟（见机）→仲（察微）→干上神（缀瑕）。"""

    def shouke_of(k: dict) -> str:
        # 受克者：下贼上→上神受克；上克下→下神受克。
        # 2026-09-18 修复（17号单深挖）：受克者为**天干**（第一课下=日干）
        # 时不能直接返回干字符——下游 _zhi_index/_ZHI_WX 当即崩。受克
        # 判定仍按干五行（谁克谁不变），落位深数按**寄宫**地支计
        #（通行口径：干寄宫于支）。此前该路径被随机种子的奇偶拒绝掩盖。
        xia = k["xia"]
        xia_is_gan = xia not in _ZHIS
        xia_wx = _GAN_WX[xia] if xia_is_gan else _ZHI_WX[xia]
        if _ke(xia_wx, _ZHI_WX[k["shang"]]):
            return k["shang"]
        return _JIGONG[xia] if xia_is_gan else xia

    depths = []
    for k in pool:
        sk = shouke_of(k)
        start = _zhi_index(sk)
        cnt = 0
        for i in range(12):
            p = (start + i) % 12
            if _ke(_ZHI_WX[tianpan[p]], _ZHI_WX[sk]):
                cnt += 1
        depths.append((k, cnt))
    maxd = max(d for _, d in depths)
    best = [k for k, d in depths if d == maxd]
    if len(best) == 1:
        return best[0]["shang"], "涉害课"
    # 孟仲取（见机/察微）
    for cls, name in ((_MENG, "见机课（涉害）"), (_ZHONG, "察微课（涉害）")):
        hits = [k for k in best if shouke_of(k) in cls]
        if len(hits) == 1:
            return hits[0]["shang"], name
        if hits:
            best = hits
    return best[0]["shang"], "缀瑕课（涉害取干上神）"


def _maoxing(ri_gan: str, sike: list[dict], tianpan: list[str]) -> dict:
    """昴星法：阳日地盘酉上神（虎视），阴日天盘酉下神（冬蛇掩目）。"""
    if _GANS.index(ri_gan) % 2 == 0:
        chu = tianpan[_zhi_index("酉")]
        zhong, mo = sike[2]["shang"], sike[0]["shang"]
        name = "昴星课（虎视格）"
    else:
        chu = _ZHIS[tianpan.index("酉")]
        zhong, mo = sike[0]["shang"], sike[2]["shang"]
        name = "昴星课（冬蛇掩目格）"
    return {"chu": chu, "zhong": zhong, "mo": mo, "ke_name": name,
            "zongmen": "昴星法"}


def _bieze(ri_gan: str, ri_zhi: str, sike: list[dict],
           tianpan: list[str]) -> dict:
    """别责法：阳日干五合之干上神；阴日日支三合顺下一字上神。中末俱干上神。"""
    if _GANS.index(ri_gan) % 2 == 0:
        chu = tianpan[_zhi_index(_JIGONG[_WUHE[ri_gan]])]
    else:
        chu = tianpan[_zhi_index(_SANHE_NEXT[ri_zhi])]
    return {"chu": chu, "zhong": sike[0]["shang"], "mo": sike[0]["shang"],
            "ke_name": "别责课", "zongmen": "别责法"}


def _bazhuan(ri_gan: str, sike: list[dict], tianpan: list[str]) -> dict:
    """八专法：阳日干上神顺行三位、阴日支上神逆行三位（连本位数）。中末俱干上神。"""
    if _GANS.index(ri_gan) % 2 == 0:
        p = _zhi_index(sike[0]["shang"])
        chu = tianpan[(p + 2) % 12]
    else:
        p = _zhi_index(sike[2]["shang"])
        chu = tianpan[(p - 2) % 12]
    return {"chu": chu, "zhong": sike[0]["shang"], "mo": sike[0]["shang"],
            "ke_name": "八专课", "zongmen": "八专法"}


def _fuyin(ri_gan: str, ri_zhi: str, sike: list[dict], tianpan: list[str],
           zei: list[dict], ke: list[dict], gan_yang: bool) -> dict:
    """伏吟法：有克仍按克；无克刚干柔支。中末按刑链（自刑则颠倒日辰/取冲）。"""
    if zei or ke:
        pool = zei if zei else ke
        chu, ke_name = _ze_kb_shehai(pool, tianpan, gan_yang, is_zei=bool(zei))
        name = f"伏吟课（有克，{ke_name}）"
    else:
        if gan_yang:
            chu, name = sike[0]["shang"], "伏吟课（自任格）"
        else:
            chu, name = sike[2]["shang"], "伏吟课（自信格）"
    zhong = _XING[chu]
    if zhong == chu:  # 初传自刑 → 中传颠倒日辰（阳取支上、阴取干上）
        zhong = sike[2]["shang"] if gan_yang else sike[0]["shang"]
    mo = _XING[zhong]
    if mo == zhong:  # 中传又自刑 → 末传取冲
        mo = _CHONG[zhong]
    return {"chu": chu, "zhong": zhong, "mo": mo, "ke_name": name,
            "zongmen": "伏吟法"}


def _fanyin(ri_gan: str, ri_zhi: str, sike: list[dict], tianpan: list[str],
            zei: list[dict], ke: list[dict], gan_yang: bool) -> dict:
    """反吟法：有克仍按克（中冲末刑）；无克井栏射（驿马发用，中支末干）。"""
    if zei or ke:
        pool = zei if zei else ke
        chu, ke_name = _ze_kb_shehai(pool, tianpan, gan_yang, is_zei=bool(zei))
        zhong = _CHONG[chu]
        mo = _XING[zhong]
        if mo == zhong:
            mo = _CHONG[zhong]
        return {"chu": chu, "zhong": zhong, "mo": mo,
                "ke_name": f"反吟课（有克，{ke_name}）", "zongmen": "反吟法"}
    chu = _YIMA[ri_zhi]
    return {"chu": chu, "zhong": sike[2]["shang"], "mo": sike[0]["shang"],
            "ke_name": "反吟课（井栏射）", "zongmen": "反吟法"}


# ── 解盘翻译 ──────────────────────────────────────────────

def _interpret(sanchuan: dict) -> dict:
    """三传 → constraint_pack：初传=起因、中传=过程、末传=结果。"""
    if not sanchuan.get("chu"):
        return {
            "theme": "课象幽深、机缘未显（三传待宗门扩展）",
            "emotion_curve": "悬而未决→暗流涌动→待揭晓",
            "character_tendency": "身处迷雾、静观其变",
            "plot_pool": ["等待契机", "暗中查探", "避实就虚"],
            "taboos": ["忌强行推进", "忌轻举妄动"],
        }
    c, z, m = sanchuan["chu"], sanchuan["zhong"], sanchuan["mo"]
    cm, zm, mm = _ZHI_MEANING[c], _ZHI_MEANING[z], _ZHI_MEANING[m]
    pack = {
        "theme": f"起于{cm['xiang']}，终于{mm['xiang']}（{sanchuan['ke_name']}）",
        "emotion_curve": f"{cm['xiang']}→{zm['xiang']}→{mm['xiang']}",
        "character_tendency": f"以'{cm['xiang']}'入局者，经'{zm['xiang']}'，向'{mm['xiang']}'",
        "plot_pool": cm["plot"] + zm["plot"][:1] + mm["plot"][:1],
        "taboos": [cm["taboo"], zm["taboo"], mm["taboo"]],
    }
    return pack
