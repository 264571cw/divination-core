"""
奇门遁甲起局模块（纯查表，确定性）。三式之一，强项：破局时机、方位危机。

排盘口径声明（流派分歧已参数化）：
- 局数两条路径：①显式给出 seeds.dun + seeds.ju（默认）；②时间起局
  seeds.date="YYYY-MM-DD" + seeds.hour(0-23) + seeds.qiju，由节气+日干支
  推算阴阳遁与局数，qiju 三口径（均实现，结果不同的已知异说）：
    - "chaibu"（拆补法，默认）：元按甲己符头链排（子午卯酉符头=上元、
      寅申巳亥=中元、辰戌丑未=下元，五日一元），局用该日所在节气的
      对应元局；节气边界处上中下元可拆借（残上/残中/残下）。
    - "zhichun"（置闰法）：局用该日所属"上元符头对齐的节气"的对应元局，
      允许超神（符头先于节气即先用本节气局）；接气（符头晚于节气）时
      沿用上一节气局直至上元符头；超神超 9 天且节气为芒种/大雪时置闰
      （15 天链取模继续，标注"置闰段"）。
    - "maoshan"（茅山法，无闰顺延）：以交节日为上元第 1 天，每 5 天换元
      （上→中→下），不理会符头。
- 节气交节时刻采用【天文历精确计算】：太阳视黄经（Meeus 低精度公式 +
  光行差/章动主项，误差约 ±1 分钟量级）二分求 24 节气交节时刻（UTC，
  转北京时间）；近似表仅作二分搜索中心。日干支按儒略日公式推算
  （(JDN+49)%60）。
- 地盘排布采用通行口诀：阳遁"戊己庚辛壬癸丁丙乙"、阴遁"戊乙丙丁癸壬辛庚己"，
  一律按洛书宫序顺飞，N 局从 N 宫起戊（古籍原法"顺布六仪逆布三奇"的等价形式）。
- 值符/值使：按六甲旬首（甲子戊/甲戌己/甲申庚/甲午辛/甲辰壬/甲寅癸）所落
  地盘宫定其原位九星/八门。
- rotation="zhuan"（转盘，默认）：天盘八星按转盘绕行序（坎艮震巽离坤兑乾）
  随值符整体旋转、天禽随天芮同行（禽附芮，不入中宫）；人盘八门按同一
  绕行序随值使整体旋转。值符落宫=时干宫、值使落宫=旬首宫起随时辰
  洛书飞泊（阳顺阴逆），落中五均寄坤二。八神从值符落宫阳顺阴逆排
  （通行排法）。
  【2026-09-19 修正】此前 zhuan 分支实为洛书数序飞泊配对（星门按 1..9
  数序同步平移），非转盘绕行——除值符/值使落宫推步正确外，其余星门
  与传统转盘口径错位。修正后新盘带 chart.algo 字段；旧版卦档（历史记录
  中无 algo 字段者）按旧飞泊口径理解，详见引擎根目录
  《引擎缺陷_奇门转盘口径_20260919.md》。
  rotation="fei"（飞盘，另一异说）：天禽星固定中五宫、其余八星绕飞；
  八门按洛书数序飞泊配对（即修正前的 zhuan 门排法）。两口径盘局不同，
  测试有参数切换断言。
- 八神不入中宫：排至中五宫时跳过；星门遇中宫寄坤二宫（通行简化口径）。
- 问事类别 ask（用神）仅影响解盘翻译措辞，不改变盘局。

seeds 结构：{dun: "yang"|"yin", ju: 1-9, ganzhi: "甲子"式时干支(必填,
           缺省"甲子"), rotation: "zhuan"(默认)|"fei", ask: 问事类别(可选)}
同 seeds 必得同盘局。

已知标准盘局（教科书级，测试断言）：
  阳遁一局甲子时 → 戊落坎1宫；值符天蓬星落坎1宫；值使休门落坎1宫；
  八神值符落坎1宫。
"""

from __future__ import annotations

import datetime as _dt
import math

SEEDS_HELP = ("{dun: 'yang'|'yin', ju: 1-9, ganzhi: '甲子'式时干支(缺省'甲子'), "
              "rotation: 'zhuan'(默认)|'fei', ask: 问事类别(可选,仅影响措辞)}；"
              "或时间起局 {date: 'YYYY-MM-DD', hour: 0-23, "
              "qiju: 'chaibu'(默认)|'zhichun'|'maoshan'}")

# 缺省盘局：阳遁一局甲子时（固定常数，确定性优先——随机起局被禁用）
DEFAULT_SEEDS = {"dun": "yang", "ju": 1, "ganzhi": "甲子"}

# 洛书宫序（飞序）：宫数 1..9（坎1坤2震3巽4中5乾6兑7艮8离9）
_GONGS = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
_GONG_MING = {v: k for k, v in _GONGS.items()}

# 地盘三奇六仪序（阳顺/阴逆的等价口诀）
_YI_YANG = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]
_YI_YIN = ["戊", "乙", "丙", "丁", "癸", "壬", "辛", "庚", "己"]

# 九星/八门固定宫位（地盘静止位）
_STARS = {1: "天蓬", 2: "天芮", 3: "天冲", 4: "天辅", 5: "天禽",
          6: "天心", 7: "天柱", 8: "天任", 9: "天英"}
_DOORS = {1: "休门", 2: "死门", 3: "伤门", 4: "杜门", 5: None,
          6: "开门", 7: "惊门", 8: "生门", 9: "景门"}
_BASHEN = ["值符", "螣蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]

_GAN_INDEX = {g: i for i, g in enumerate("甲乙丙丁戊己庚辛壬癸")}
_ZHI_INDEX = {z: i for i, z in enumerate("子丑寅卯辰巳午未申酉戌亥")}
_GAN_STR = "甲乙丙丁戊己庚辛壬癸"
_ZHI_STR = "子丑寅卯辰巳午未申酉戌亥"
# 六甲旬首：旬首支(0-based) → 旬首仪
_XUNSHOU_YI = {0: "戊", 10: "己", 8: "庚", 6: "辛", 4: "壬", 2: "癸"}
_XUNSHOU_MING = {0: "甲子", 10: "甲戌", 8: "甲申", 6: "甲午", 4: "甲辰", 2: "甲寅"}

# 值符九星 → theme
_STAR_THEME = {
    "天蓬": "险中求变、以奇制胜", "天芮": "病弊缠身、刮骨疗毒",
    "天冲": "冲劲十足、正面破阵", "天辅": "文教辅佐、以智取胜",
    "天禽": "中正统领、执一御众", "天心": "仁心妙手、绝处回春",
    "天柱": "毁折立新、破而后立", "天任": "担当承重、任重道远",
    "天英": "虚华灼目、名盛于实",
}
# 九星 → 人物倾向
_STAR_TENDENCY = {
    "天蓬": "险中行事的赌徒式人物", "天芮": "背负沉疴仍前行的隐忍人物",
    "天冲": "锐不可当的冲锋者", "天辅": "运筹帷幄的谋士型人物",
    "天禽": "居中调度的统帅型人物", "天心": "救死扶伤的医者式人物",
    "天柱": "敢破敢立的颠覆者", "天任": "负重前行的担当者",
    "天英": "声名在外而内里空虚者",
}
# 八门 → (情节池, 禁忌)
_DOOR_PACK = {
    "开门": (["机遇之门洞开", "贵人引路", "破局机会降临"], ["忌闭门造车", "忌错失良机"]),
    "休门": (["喘息休整", "暗渡陈仓", "退一步蓄力"], ["忌恋战", "忌虚度休整期"]),
    "生门": (["生机萌发", "财路初通", "成长线启动"], ["忌杀鸡取卵", "忌竭泽而渔"]),
    "伤门": (["受创挂彩", "争斗见血", "付出代价"], ["忌硬拼强攻", "忌伤而不养"]),
    "杜门": (["困局围堵", "信息堵塞", "隐遁藏形"], ["忌强攻突围", "忌闭关自守"]),
    "景门": (["舆论造势", "虚华表象", "真相曝光"], ["忌华而不实", "忌被表象迷惑"]),
    "死门": (["身陷绝境", "死局无解", "绝处逢生"], ["忌轻易脱困", "忌认命放弃"]),
    "惊门": (["惊变突至", "恐慌蔓延", "意外搅局"], ["忌自乱阵脚", "忌杯弓蛇影"]),
}
# 八门 → 情绪曲线
_DOOR_EMOTION = {
    "开门": "压抑→松动→开启", "休门": "紧绷→喘息→复原",
    "生门": "枯竭→萌发→生长", "伤门": "对峙→受创→止血",
    "杜门": "堵塞→困守→寻隙", "景门": "炫目→疑云→见真",
    "死门": "绝望→绝境→一线生机", "惊门": "平静→惊变→镇定",
}


# ── 时间起局（置闰/拆补/茅山） ────────────────────────────

# 24 节气近似交节日（通行历法简表；与真太阳时交节时刻可有 ±1 天出入）
_JIEQI: list[tuple[str, tuple[int, int]]] = [
    ("小寒", (1, 6)), ("大寒", (1, 20)), ("立春", (2, 4)), ("雨水", (2, 19)),
    ("惊蛰", (3, 6)), ("春分", (3, 21)), ("清明", (4, 5)), ("谷雨", (4, 20)),
    ("立夏", (5, 6)), ("小满", (5, 21)), ("芒种", (6, 6)), ("夏至", (6, 21)),
    ("小暑", (7, 7)), ("大暑", (7, 23)), ("立秋", (8, 8)), ("处暑", (8, 23)),
    ("白露", (9, 8)), ("秋分", (9, 23)), ("寒露", (10, 8)), ("霜降", (10, 23)),
    ("立冬", (11, 7)), ("小雪", (11, 22)), ("大雪", (12, 7)), ("冬至", (12, 22)),
]
# 节气 → (阴阳遁, 上元局, 中元局, 下元局)（通行歌诀）
_JIEQI_JU: dict[str, tuple] = {
    "冬至": ("yang", 1, 7, 4), "小寒": ("yang", 2, 8, 5), "大寒": ("yang", 3, 9, 6),
    "立春": ("yang", 8, 5, 2), "雨水": ("yang", 9, 6, 3), "惊蛰": ("yang", 1, 7, 4),
    "春分": ("yang", 3, 9, 6), "清明": ("yang", 4, 1, 7), "谷雨": ("yang", 5, 2, 8),
    "立夏": ("yang", 4, 1, 7), "小满": ("yang", 5, 2, 8), "芒种": ("yang", 6, 3, 9),
    "夏至": ("yin", 9, 3, 6), "小暑": ("yin", 8, 2, 5), "大暑": ("yin", 7, 1, 4),
    "立秋": ("yin", 2, 5, 8), "处暑": ("yin", 1, 4, 7), "白露": ("yin", 9, 3, 6),
    "秋分": ("yin", 7, 1, 4), "寒露": ("yin", 6, 9, 3), "霜降": ("yin", 5, 8, 2),
    "立冬": ("yin", 6, 9, 3), "小雪": ("yin", 5, 8, 2), "大雪": ("yin", 4, 7, 1),
}
_SHANGYUAN_FZ = {0, 3, 6, 9}  # 上元符头地支：子午卯酉
# 节气链序（自冬至起 24 个，置闰法全局符头链用）
_CHAIN_JQ = ["冬至", "小寒", "大寒", "立春", "雨水", "惊蛰", "春分", "清明",
             "谷雨", "立夏", "小满", "芒种", "夏至", "小暑", "大暑", "立秋",
             "处暑", "白露", "秋分", "寒露", "霜降", "立冬", "小雪", "大雪"]
_JIEQI_MD = dict(_JIEQI)


def _jdn(year: int, month: int, day: int) -> int:
    """公历 → 儒略日数（天文标准公式；JDN 整数=该日正午 UT）。"""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


# ── 天文历：太阳视黄经 → 24 节气精确交节时刻 ──────────────

def _sun_apparent_longitude(jd_utc: float) -> float:
    """太阳视黄经（度，0-360）。Meeus《Astronomical Algorithms》低精度
    公式 + 光行差与章动主项。精度约 0.01°，交节时刻误差约 ±1 分钟量级
    （对奇门定局绰绰有余）。纯计算确定性，无外部依赖。"""
    T = (jd_utc - 2451545.0) / 36525.0
    L0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    M = 357.52911 + 35999.05029 * T - 0.0001537 * T * T
    Mr = math.radians(M % 360.0)
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(Mr)
         + (0.019993 - 0.000101 * T) * math.sin(2 * Mr)
         + 0.000289 * math.sin(3 * Mr))
    omega = math.radians(125.04 - 1934.136 * T)
    apparent = L0 + C - 0.00569 - 0.00478 * math.sin(omega)
    return apparent % 360.0


# 24 节气太阳黄经（自冬至起，与 _CHAIN_JQ 一一对应）
_JIEQI_LONGS = [270, 285, 300, 315, 330, 345, 0, 15, 30, 45, 60, 75,
                90, 105, 120, 135, 150, 165, 180, 195, 210, 225, 240, 255]


def _solar_crossing(target_long: float, jd_center: float) -> float:
    """太阳黄经过 target_long(度) 的时刻（JD, UTC）。
    在 jd_center（近似交节日正午 UT）±6 天内二分，黄经单调递增保证收敛。"""
    def f(jd: float) -> float:
        d = (_sun_apparent_longitude(jd) - target_long) % 360.0
        return d - 360.0 if d > 180.0 else d

    lo, hi = jd_center - 6.0, jd_center + 6.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _jieqi_jd(year: int, chain_idx: int) -> float:
    """year 年第 chain_idx 节气（0=冬至）的精确交节时刻（JD, UTC）。
    二分中心用近似表日期（误差 ±1 天，窗口 ±6 天足够覆盖）。"""
    m, d = _JIEQI_MD[_CHAIN_JQ[chain_idx]]
    center = float(_jdn(year, m, d))
    return _solar_crossing(_JIEQI_LONGS[chain_idx], center)


def _bj_jdn(jd_utc: float) -> int:
    """JD(UTC) 时刻对应的北京日期 JDN（整数）。bj_jdn = floor(jd + 5/6)。"""
    return int(math.floor(jd_utc + 5.0 / 6.0))


def _prev_jieqi(jd_target: float, year: int) -> tuple[int, str, float]:
    """jd_target 之前最近一次交节：(链序, 节气名, 交节JD)。"""
    best = None
    for yy in (year - 1, year):
        for ci in range(24):
            jd = _jieqi_jd(yy, ci)
            if jd <= jd_target and (best is None or jd > best[2]):
                best = (ci, _CHAIN_JQ[ci], jd)
    return best  # type: ignore[return-value]


def _jieqi_of(month: int, day: int, year: int) -> tuple[int, str, int]:
    """(月, 日, 年) → (节气序 0-23, 节气名, 交节日JDN)。1/1-1/5 属上一年冬至。
    仅作天文历二分中心与降级备用（精确判定走 _prev_jieqi）。"""
    md = (month, day)
    idx = -1
    for i, (_, jmd) in enumerate(_JIEQI):
        if jmd <= md:
            idx = i
        else:
            break
    if idx == -1:  # 1/1-1/5 → 上一年冬至
        idx = 23
        jq_year = year - 1
    else:
        jq_year = year
    name = _JIEQI[idx][0]
    m, d = _JIEQI[idx][1]
    return idx, name, _jdn(jq_year, m, d)


def _yuan_of_gz(gz: int) -> tuple[int, int]:
    """日干支序 → (符头干支序, 符头元序 0上/1中/2下)。
    符头地支：子午卯酉=上元、寅申巳亥=中元、辰戌丑未=下元。"""
    futou = gz - gz % 5
    fz = futou % 12
    if fz in _SHANGYUAN_FZ:
        yuan = 0
    elif fz in {2, 5, 8, 11}:   # 寅申巳亥
        yuan = 1
    else:                        # 辰戌丑未
        yuan = 2
    return futou, yuan


def _dongzhi_shangyuan(y: int, m: int, d: int) -> int:
    """置闰法全局符头链锚点：冬至交节（天文历精确时刻）前最近的
    上元符头日 JDN。候选取上年/同年两个冬至锚，选使当日落在链第 0-23 段者。"""
    jdn = _jdn(y, m, d)
    cands = []
    for yy in (y - 1, y):
        dj = _bj_jdn(_jieqi_jd(yy, 0))  # yy 年冬至交节的北京日期
        for back in range(15):
            g = (dj - back + 49) % 60
            if g % 5 == 0 and g % 12 in _SHANGYUAN_FZ:
                cands.append(dj - back)
                break
    for a in sorted(cands):
        if 0 <= (jdn - a) // 15 < 24:
            return a
    return sorted(cands)[-1]


def _jq_jdn_near(year: int, name: str, target: float) -> float:
    """某节气在 target 附近（上一年/同年/下一年）最近一次的交节时刻（JD）。"""
    ci = _CHAIN_JQ.index(name)
    return min((_jieqi_jd(yy, ci) for yy in (year - 1, year, year + 1)),
               key=lambda j: abs(j - target))


def _resolve_time(date: str, hour: int, qiju: str) -> dict:
    """公历日期+时辰 → {dun, ju, yuan, jieqi, ganzhi, note, jieqi_jd}。

    节气交节时刻用天文历（太阳视黄经二分，±1 分钟量级）；qiju 三口径：
    chaibu 拆补（默认）/ zhichun 置闰 / maoshan 茅山顺延。
    """
    if qiju not in ("chaibu", "zhichun", "maoshan"):
        raise ValueError("奇门 seeds.qiju 只支持 'chaibu'(拆补,默认)/'zhichun'(置闰)/'maoshan'(茅山)")
    try:
        y, m, d = (int(x) for x in date.split("-"))
        # 2026-09-13 修复：此前只 try int 转换——"2026-02-30"/"2026-13-01"
        # 等历法上不存在的日期静默接受并产出完整错盘。用 date() 构造校验。
        _dt.date(y, m, d)
        jdn = _jdn(y, m, d)
    except (ValueError, AttributeError, TypeError):
        raise ValueError(f"seeds.date 必须是合法的 'YYYY-MM-DD'，收到 {date!r}")
    # 2026-09-13: hour 加类型校验（此前 12.5/"12" 在下标处以 TypeError 崩溃）
    if isinstance(hour, bool) or not isinstance(hour, int) or not 0 <= hour <= 23:
        raise ValueError(f"seeds.hour 必须是 0-23 的整数，收到 {hour!r}")

    gz = (jdn + 49) % 60
    # 北京时间 hour 时刻 → JD(UTC)：jd = JDN + (hour-8-12)/24；拆补/置闰按日
    jd_d = jdn + (hour - 20) / 24.0
    idx, jq, jq_jd = _prev_jieqi(jd_d if qiju == "maoshan" else float(jdn), y)
    dun, ju_shang, ju_zhong, ju_xia = _JIEQI_JU[jq]
    note = ""

    if qiju == "maoshan":
        offset = (jd_d - jq_jd) / 5.0
        # 节气间隔可略超 15 天：末尾未交节时仍属本气下元
        yuan = min(int(offset + 1e-9), 2)
        note = f"茅山法：{jq}第{int(offset * 5.0) + 1}天"
    else:
        futou, fyuan = _yuan_of_gz(gz)
        fz = futou % 12
        if qiju == "chaibu":
            yuan = (fyuan + (gz - futou) // 5) % 3
            note = f"拆补法：{jq}（符头{_GAN_STR[futou % 10]}{_ZHI_STR[fz]}）"
        else:  # zhichun 置闰：全局符头链（见 docstring：超神/接气/置闰段）
            anchor = _dongzhi_shangyuan(y, m, d)
            k = (jdn - anchor) // 15
            off = (jdn - anchor) % 15  # Python 取余恒 ≥0
            idx = k % 24
            # 置闰段：前一段节气为芒种/大雪且超神超 9 天 → 当前日仍属该节气
            prev_idx = (k - 1) % 24
            prev_jq = _CHAIN_JQ[prev_idx]
            if prev_jq in ("芒种", "大雪"):
                prev_anchor = anchor + (k - 1) * 15
                chaoshen_days = (_bj_jdn(_jq_jdn_near(y, prev_jq, float(prev_anchor)))
                                 - prev_anchor)
                if chaoshen_days > 9:
                    idx, off = prev_idx, off + 15
            jq = _CHAIN_JQ[idx]
            dun, ju_shang, ju_zhong, ju_xia = _JIEQI_JU[jq]
            if off >= 15:
                off %= 15
                note = f"置闰法：{jq}置闰段"
            else:
                chaoshen_days = (_bj_jdn(_jq_jdn_near(y, jq, float(anchor + k * 15)))
                                 - (anchor + k * 15))
                if chaoshen_days > 0:
                    note = f"置闰法：{jq}超神{chaoshen_days}天"
                elif chaoshen_days < 0:
                    note = f"置闰法：{jq}接气{-chaoshen_days}天"
                else:
                    note = f"置闰法：{jq}正授"
            yuan = off // 5

    ju = (ju_shang, ju_zhong, ju_xia)[yuan]
    # 时干支：时干=(日干%5)*2+时支序；时支=(hour+1)//2%12
    z = (hour + 1) // 2 % 12
    gan_shi = (gz % 10 % 5) * 2 + z
    ganzhi = _GAN_STR[gan_shi % 10] + _ZHI_STR[z]
    return {"dun": dun, "ju": ju, "yuan": ["上元", "中元", "下元"][yuan],
            "jieqi": jq, "ganzhi": ganzhi, "ri_ganzhi": _GAN_STR[gz % 10] + _ZHI_STR[gz % 12],
            "qiju": qiju, "note": note, "jieqi_jd": jq_jd}


def cast(seeds: dict) -> dict:
    """四盘排布（地盘/天盘/人盘/神盘）+ 值符值使。纯函数。

    局数两条路径：显式 {dun, ju, ganzhi}；或时间起局 {date, hour, qiju}
    （qiju=chaibu 拆补/zhichun 置闰/maoshan 茅山，三口径均已实现）。
    """
    rotation = seeds.get("rotation", "zhuan")
    ask = seeds.get("ask", "")
    time_info = None

    if "date" in seeds:
        time_info = _resolve_time(seeds["date"], seeds.get("hour", 0),
                                  seeds.get("qiju", "chaibu"))
        dun, ju, ganzhi = time_info["dun"], time_info["ju"], time_info["ganzhi"]
    else:
        dun = seeds.get("dun")
        ju = seeds.get("ju")
        ganzhi = seeds.get("ganzhi", "甲子")
        if dun not in ("yang", "yin"):
            raise ValueError("奇门 seeds.dun 只支持 'yang'/'yin'")
        # 2026-09-13: bool 是 int 子类，ju=True 会被当 1 局静默接受
        if isinstance(ju, bool) or not isinstance(ju, int) or not 1 <= ju <= 9:
            raise ValueError("奇门 seeds.ju 必须是 1-9 的局数（或给 seeds.date 走时间起局）")

    if rotation not in ("zhuan", "fei"):
        raise ValueError("奇门 seeds.rotation 只支持 'zhuan'(转盘)/'fei'(飞盘)")
    if len(ganzhi) != 2 or ganzhi[0] not in _GAN_INDEX or ganzhi[1] not in _ZHI_INDEX:
        raise ValueError(f"奇门 seeds.ganzhi 必须是'甲子'式时干支，收到 {ganzhi!r}")

    g, z = _GAN_INDEX[ganzhi[0]], _ZHI_INDEX[ganzhi[1]]
    # 2026-09-13 修复：六十甲子要求干支奇偶同配——"甲丑"这类历法上不
    # 存在的组合此前静默接受并产出错盘（z0 为奇数时 _XUNSHOU_YI 取键
    # KeyError 还会炸穿 MCP 工具层）。
    if (g - z) % 2 != 0:
        raise ValueError(
            f"奇门 seeds.ganzhi 干支奇偶不配：{ganzhi!r} 不是合法六十甲子时干支")
    # 旬首：甲 + (时支 - 时干序) 取支
    z0 = (z - g) % 12
    xunshou_yi = _XUNSHOU_YI[z0]
    xunshou_ming = _XUNSHOU_MING[z0]

    # 地盘：N 局起戊，按口诀顺飞（洛书宫序）
    seq = _YI_YANG if dun == "yang" else _YI_YIN
    dipan = {}
    for i, yi in enumerate(seq):
        dipan[_GONGS[(ju - 1 + i) % 9 + 1]] = yi
    yi_gong = {yi: gong for gong, yi in dipan.items()}  # 仪 → 宫

    # 值符星/值使门：旬首仪所落宫的原位九星/八门
    # 中五宫无门：值使门寄坤二宫（死门）——通行口径
    xunshou_gong_num = _GONG_MING[yi_gong[xunshou_yi]]
    zhifu_star = _STARS[xunshou_gong_num]
    zhishi_door = _DOORS[xunshou_gong_num]
    zhishi_orig_gong = xunshou_gong_num if zhishi_door else 2  # 中宫寄坤

    # 天盘：值符星随时干落宫（甲遁于旬首仪下，落旬首宫）
    if ganzhi[0] == "甲":
        shi_gan_gong_num = xunshou_gong_num
    else:
        shi_gan_gong_num = _GONG_MING[yi_gong[ganzhi[0]]]
    if shi_gan_gong_num == 5:
        # 2026-09-13 修复：时干落中五宫寄坤二宫——此前飞盘分支
        # gongs.index(5) 直接 ValueError 崩溃（实测 yang/ju2/辛未/fei）
        shi_gan_gong_num = 2
    star_pos = _fly_star(xunshou_gong_num, shi_gan_gong_num, rotation)
    tianpan = {star: _GONGS[star_pos[star]] for star in _STARS.values()}

    # 人盘：值使门随时支（从旬首支起，阳顺阴逆），其余门随值使顺转
    steps = (z - z0) % 12
    if dun == "yang":
        zhishi_gong_num = (zhishi_orig_gong - 1 + steps) % 9 + 1
    else:
        zhishi_gong_num = (zhishi_orig_gong - 1 - steps) % 9 + 1
    if zhishi_gong_num == 5:
        # 2026-09-19 补：值使落中五宫寄坤二——与值符落中（412-415）、
        # 人盘中宫寄坤同口径；此前 zhishi_gong 可显示为"中"且绕行排布
        # 对中五无定义（ring.index(5) 会 ValueError）
        zhishi_gong_num = 2
    door_pos = _fly_door(zhishi_orig_gong, zhishi_gong_num, rotation)
    renpan = {door: _GONGS[door_pos[door]] for door in _DOORS.values() if door}

    # 神盘：值符落值符星落宫，阳顺阴逆排八神（不入中宫）
    # 2026-09-13 修复（错盘级）：此前跳中宫只把当前神后移一格，下一个神
    # 仍取同一格且 dict 赋值直接覆盖前神——值符可从盘上完全消失、诸神
    # 错位（实测 yang/ju2/辛未 神盘仅 7 项）。改为在剔除中五宫的 8 宫
    # 序列上排布，八神各得一宫，与八门跳中宫同口径。
    shenpan = {}
    gong_seq8 = [n for n in (range(1, 10) if dun == "yang" else range(9, 0, -1))
                 if n != 5]
    start8 = gong_seq8.index(shi_gan_gong_num)
    for i, shen in enumerate(_BASHEN):
        shenpan[_GONGS[gong_seq8[(start8 + i) % 8]]] = shen

    chart = {
        "dun": dun,
        "ju": ju,
        "shi_ganzhi": ganzhi,
        "xunshou": xunshou_ming,
        "dipan": dipan,
        "zhifu": zhifu_star,
        "zhishi": zhishi_door if zhishi_door else "死门（中五寄坤二）",
        "zhifu_gong": _GONGS[shi_gan_gong_num],
        "zhishi_gong": _GONGS[zhishi_gong_num],
        "tianpan": tianpan,
        "renpan": renpan,
        "shenpan": shenpan,
        "rotation": rotation,
        # 口径版本锚（2026-09-19）：旧卦档无此字段=洛书飞泊配对的旧 zhuan；
        # 新档 zhuan=转盘绕行。复现历史盘局时以有无此字段判读口径。
        "algo": ("zhuan_ring_v2" if rotation == "zhuan" else "fei_v1"),
        "time": time_info,
    }

    pack = _interpret(chart, ask)
    return {"chart": chart, "constraint_pack": pack}


# 转盘绕行宫序（顺时针八宫，剔中五；星门整体旋转的轨道）
_GONG_RING = [1, 8, 3, 4, 9, 2, 7, 6]  # 坎艮震巽离坤兑乾


def _fly_star(orig: int, land: int, rotation: str) -> dict:
    """九星落宫。

    转盘（zhuan，2026-09-19 修正）：八星按绕行序随值符整体旋转，
    天禽随天芮同行（禽附芮，不入中宫）；值符星落 land。
    飞盘（fei，异说）：天禽星固定中五宫，其余八星从值符落宫起
    按宫序绕飞（跳过中五）。

    land 由调用方保证非 5（时干落中已寄坤）；orig=5（旬首仪落中）
    时以坤二为锚（天禽不占轨，从芮起绕行）。
    """
    pos = {}
    if rotation == "zhuan":
        stars8 = [_STARS[n] for n in _GONG_RING]   # 蓬任冲辅英芮柱心
        anchor = 2 if orig == 5 else orig           # 中五寄坤（防御）
        start_star = _GONG_RING.index(anchor)
        start_gong = _GONG_RING.index(land)
        for i in range(8):
            pos[stars8[(start_star + i) % 8]] = _GONG_RING[(start_gong + i) % 8]
        pos["天禽"] = pos["天芮"]                    # 禽附芮（通行口径）
    else:
        pos["天禽"] = 5
        gongs = [n for n in range(1, 10) if n != 5]
        start = gongs.index(land)
        stars = [s for s in (_STARS.values()) if s != "天禽"]
        for i, star in enumerate(stars):
            pos[star] = gongs[(start + i) % 8]
    return pos


def _fly_door(orig: int, land: int, rotation: str) -> dict:
    """八门落宫。

    转盘（zhuan，2026-09-19 修正）：八门按绕行序随值使整体旋转；
    值使门落 land（land 由调用方寄坤保证非 5）。
    飞盘（fei，异说）：洛书数序飞泊配对（即修正前的 zhuan 门排法），
    八门遇中宫寄坤二宫（通行简化口径）。
    """
    pos = {}
    if rotation == "zhuan":
        doors8 = [_DOORS[n] for n in _GONG_RING]   # 休生伤杜景死惊开
        anchor = 2 if orig == 5 else orig           # 值使原位中五调用方已寄坤（防御）
        start_door = _GONG_RING.index(anchor)
        start_gong = _GONG_RING.index(land)
        for i in range(8):
            pos[doors8[(start_door + i) % 8]] = _GONG_RING[(start_gong + i) % 8]
        return pos
    doors = [_DOORS[(orig - 1 + i) % 9 + 1] for i in range(9)]
    for i in range(9):
        door = doors[i]
        if door is None:
            continue
        gong = (land - 1 + i) % 9 + 1
        if gong == 5:  # 中宫无门，寄坤二宫
            gong = 2
        pos[door] = gong
    return pos


# 问事类别 → 用神门（ask 命中即把该门所在宫位与情节补进 constraint_pack）
_ASK_DOOR = {
    "破局": "开门", "机遇": "开门", "危机": "死门", "绝境": "死门",
    "争斗": "伤门", "战争": "伤门", "谋略": "杜门", "隐藏": "杜门",
    "休整": "休门", "喘息": "休门", "消息": "景门", "名声": "景门",
    "生机": "生门", "财": "生门", "惊变": "惊门",
}


def _interpret(chart: dict, ask: str) -> dict:
    """值符→theme，九星→人物倾向，八门→情节池/禁忌；ask 定用神门。"""
    star = chart["zhifu"]
    door = chart["zhishi"].split("（")[0]  # 中五寄坤显示串归一为门名
    dp = _DOOR_PACK[door]
    theme = f"值符{star}：{_STAR_THEME[star]}"
    plot = list(dp[0][:3])
    taboos = list(dp[1])

    yong_door = None
    if ask:
        for kw, d in _ASK_DOOR.items():
            if kw in ask:
                yong_door = d
                break
        theme += f"（问：{ask}）"
    if yong_door and yong_door != door:
        gong = chart["renpan"].get(yong_door, "?")
        theme += f"；用神{yong_door}落{gong}宫"
        plot.append(f"{yong_door}所在{gong}宫一线")
        yp = _DOOR_PACK[yong_door]
        taboos += yp[1][:1]

    return {
        "theme": theme,
        "emotion_curve": _DOOR_EMOTION[door],
        "character_tendency": _STAR_TENDENCY[star],
        "plot_pool": plot,
        "taboos": taboos,
    }
