"""
回归测试 — 术数模块校准例锁定 + 崩溃/错盘入参防御（2026-09-13）。

背景：审计发现全部"有测试断言"的声称均为虚构（术数模块此前零测试），
且存在值符静默消失错盘、三条崩溃路径、布尔入参等缺陷（均已修复）。
本文件把两件事锁住：
    1. 各模块 docstring 声称的教科书级校准例 → 固化为断言，防算法漂移；
    2. 修复前会崩溃/错盘的非法入参 → 断言抛 ValueError（而非 KeyError/
       TypeError 炸穿工具层或静默产出错盘）。

依赖：Python 3.10+，无第三方依赖（纯查表模块）。离线可跑。
"""

from __future__ import annotations

import pytest

from divination import (
    liuren,
    meihua,
    qimen,
    taiyi,
    xiaoliuren,
    ziwei,
)


def check(label: str, ok: bool) -> None:
    """断言助手：对齐 test_ground.py 风格。"""
    assert ok, f"检查失败: {label}"
    print(f"  [ok] {label}")


# ═══════════════════════════════════════════════════════════════
# Test 1: 大六壬 8 个教材标准课（docstring 声称，全部锁定）
# ═══════════════════════════════════════════════════════════════

_LIUREN_CASES = [
    # (seeds, 课名, 初传, 中传, 末传)
    ({"ri_gan": "丁", "ri_zhi": "丑", "shi": "子", "yuejiang": "申"},
     "元首", "巳", "丑", "酉"),
    ({"ri_gan": "丙", "ri_zhi": "戌", "shi": "巳", "yuejiang": "申"},
     "重审", "申", "亥", "寅"),
    ({"ri_gan": "甲", "ri_zhi": "寅", "shi": "寅", "yuejiang": "寅"},
     "伏吟", "寅", "巳", "申"),
    ({"ri_gan": "辛", "ri_zhi": "丑", "shi": "午", "yuejiang": "子"},
     "反吟", "亥", "未", "辰"),
    ({"ri_gan": "戊", "ri_zhi": "寅", "shi": "子", "yuejiang": "辰"},
     "昴星", "丑", "午", "酉"),
    ({"ri_gan": "丁", "ri_zhi": "亥", "shi": "寅", "yuejiang": "巳"},
     "昴星", "午", "戌", "寅"),
    ({"ri_gan": "丙", "ri_zhi": "辰", "shi": "巳", "yuejiang": "午"},
     "别责", "亥", "午", "午"),
    ({"ri_gan": "丁", "ri_zhi": "未", "shi": "申", "yuejiang": "未"},
     "八专", "卯", "午", "午"),
]


@pytest.mark.parametrize("seeds,ke,chu,zhong,mo", _LIUREN_CASES)
def test_liuren_standard_courses(seeds, ke, chu, zhong, mo) -> None:
    """六壬 8 个教材标准课的三传与课名锁定。"""
    sc = liuren.cast(seeds)["chart"]["sanchuan"]
    check(f"{seeds['ri_gan']}{seeds['ri_zhi']}日 → {ke}课 {chu}{zhong}{mo}",
          sc["chu"] == chu and sc["zhong"] == zhong and sc["mo"] == mo
          and ke in sc["ke_name"])


# ═══════════════════════════════════════════════════════════════
# Test 2: 奇门缺省盘局 + 修复回归
# ═══════════════════════════════════════════════════════════════

def test_qimen_default_plate() -> None:
    """阳遁一局甲子时教科书盘：戊落坎、值符天蓬落坎、值使休门落坎。"""
    c = qimen.cast({"dun": "yang", "ju": 1, "ganzhi": "甲子"})["chart"]
    check("戊落坎1宫", c["dipan"]["坎"] == "戊")
    check("值符天蓬落坎", c["zhifu"] == "天蓬" and c["zhifu_gong"] == "坎")
    check("值使休门落坎", "休门" in c["zhishi"] and c["zhishi_gong"] == "坎")
    check("八神值符落坎",
          [k for k, v in c["shenpan"].items() if v == "值符"] == ["坎"])


def test_qimen_shenpan_skip_center_fixed() -> None:
    """修复回归：时干落中五宫时八神各得一宫、值符不消失（此前仅 7 神）。"""
    c = qimen.cast({"dun": "yang", "ju": 2, "ganzhi": "辛未"})["chart"]
    check("神盘 8 神", len(c["shenpan"]) == 8)
    check("值符在盘上", "值符" in c["shenpan"].values())


def test_qimen_fei_center_gan_no_crash() -> None:
    """修复回归：飞盘 + 时干落中五宫不崩溃（寄坤二宫）。"""
    c = qimen.cast({"dun": "yang", "ju": 2, "ganzhi": "辛未",
                    "rotation": "fei"})["chart"]
    check("飞盘产出完整盘", len(c["tianpan"]) == 9 and len(c["renpan"]) == 8)


# ── 2026-09-19 转盘口径修正回归（引擎缺陷_奇门转盘口径_20260919.md）──
# 此前 zhuan 分支为洛书数序飞泊配对，非转盘绕行。以下三例按传统转盘
# 口径手推锁定；证据卦档 9bdb3cd1（阳2/己未）/ 7ed19688（阴2/戊午）。

def test_qimen_zhuan_ring_9bdb3cd1() -> None:
    """转盘绕行回归①：阳遁2局己未（值符天柱落震、值使惊门落震）。

    人盘应为：惊震 开巽 休离 生坤 伤兑 杜乾 景坎 死艮。
    天盘应为：柱震 心巽 蓬离 任坤 冲兑 辅乾 英坎 芮艮（禽附芮=艮）。
    旧飞泊口径此局为 惊震 生巽 景坤 休乾 死兑 伤艮 杜离 开坤——
    除值使外 7 门全错位，即缺陷现场。
    """
    c = qimen.cast({"dun": "yang", "ju": 2, "ganzhi": "己未"})["chart"]
    check("值符天柱落震", c["zhifu"] == "天柱" and c["zhifu_gong"] == "震")
    check("值使惊门落震", "惊门" in c["zhishi"] and c["zhishi_gong"] == "震")
    check("人盘绕行逐门",
          c["renpan"] == {"惊门": "震", "开门": "巽", "休门": "离",
                          "生门": "坤", "伤门": "兑", "杜门": "乾",
                          "景门": "坎", "死门": "艮"})
    check("天盘绕行逐星+禽附芮",
          c["tianpan"] == {"天柱": "震", "天心": "巽", "天蓬": "离",
                           "天任": "坤", "天冲": "兑", "天辅": "乾",
                           "天英": "坎", "天芮": "艮", "天禽": "艮"})
    check("口径版本锚", c["algo"] == "zhuan_ring_v2")


def test_qimen_zhuan_ring_7ed19688() -> None:
    """转盘绕行回归②：阴遁2局戊午（值符天心落坤、值使开门落坤）。

    旧飞泊口径下本局与阳2/己未（9bdb3cd1）人盘逐字相同——因两局
    （旬首仪宫→时干宫）恰为同一洛书平移（乾6→坤2 与 兑7→震3，阴逆4
    ≡阳顺5 mod 9），曾被误报为"八门不随局转"。转盘绕行序下洛书平移
    不再是不变量，两局人盘不同——本测试同时锁死该误报不再复发。
    """
    c = qimen.cast({"dun": "yin", "ju": 2, "ganzhi": "戊午"})["chart"]
    check("值符天心落坤", c["zhifu"] == "天心" and c["zhifu_gong"] == "坤")
    check("值使开门落坤", "开门" in c["zhishi"] and c["zhishi_gong"] == "坤")
    check("人盘绕行逐门",
          c["renpan"] == {"开门": "坤", "休门": "兑", "生门": "乾",
                          "伤门": "坎", "杜门": "艮", "景门": "震",
                          "死门": "巽", "惊门": "离"})
    other = qimen.cast({"dun": "yang", "ju": 2, "ganzhi": "己未"})["chart"]
    check("两证据局人盘不同（旧口径为逐字相同）", c["renpan"] != other["renpan"])


def test_qimen_zhuan_zhishi_center_jikun() -> None:
    """2026-09-19 补：值使落中五宫寄坤二（阳遁6局丁巳）。

    旬首甲寅遁癸落坤2（值使死门原位坤），丁巳为旬内第4辰，
    阳顺飞泊 2→3→4→5 落中五 → 寄坤二。此前 zhishi_gong 显示"中"
    且绕行排布对中五无定义。
    """
    c = qimen.cast({"dun": "yang", "ju": 6, "ganzhi": "丁巳"})["chart"]
    check("值使死门寄坤", "死门" in c["zhishi"] and c["zhishi_gong"] == "坤")
    check("值符天芮落震（时干丁在震）", c["zhifu"] == "天芮"
          and c["zhifu_gong"] == "震")
    check("人盘无中宫且死门踞坤",
          "中" not in c["renpan"].values() and c["renpan"]["死门"] == "坤"
          and c["renpan"]["惊门"] == "兑")


# ═══════════════════════════════════════════════════════════════
# Test 3: 紫微两口径原例
# ═══════════════════════════════════════════════════════════════

def test_ziwei_two_rules() -> None:
    """13 日火六局：gejue=亥 / mod=戌（docstring 原例），两口径可切换。"""
    base = {"yue": 1, "shi": 1, "ri": 13}
    g = ziwei.cast(dict(base))["chart"]
    m = ziwei.cast({**base, "ziwei_rule": "mod"})["chart"]
    check("火六局判定", g["wuxing_ju"].startswith("火"))
    check("gejue 口径紫微在亥", g["ziwei"] == "亥")
    check("mod 口径紫微在戌", m["ziwei"] == "戌")


# ═══════════════════════════════════════════════════════════════
# Test 4: 梅花观梅占
# ═══════════════════════════════════════════════════════════════

def test_meihua_guanmei() -> None:
    """观梅占：兑上离下初爻动 → 本卦革 / 互卦姤 / 变卦咸。"""
    c = meihua.cast({"shang": 2, "xia": 3, "yao": 1})["chart"]
    check("本卦泽火革", c["ben_gua"] == "泽火革")
    check("互卦天风姤", c["hu_gua"] == "天风姤")
    check("变卦泽山咸", c["bian_gua"] == "泽山咸")


def test_meihua_pack_no_mechanical_splice() -> None:
    """约束包去机械拼接（2026-10-05）：theme/emotion 无「（本卦/变卦X：）」括号
    冗余，上下同卦意象不重复（无 +），taboos 无自指「X卦落点」，五字段契约齐全。"""
    cases = [
        {"shang": 2, "xia": 3, "yao": 1},   # 观梅占（上下不同卦）
        {"shang": 1, "xia": 1, "yao": 1},   # 乾为天（上下同卦）
        {"shang": 4, "xia": 4, "yao": 3},   # 震为雷（上下同卦）
        {"shang": 7, "xia": 2, "yao": 6},   # 艮上兑下
    ]
    for seeds in cases:
        p = meihua.cast(dict(seeds))["constraint_pack"]
        assert "（本卦" not in p["theme"], p["theme"]
        assert "（变卦" not in p["emotion_curve"], p["emotion_curve"]
        assert "卦落点" not in " ".join(p["taboos"]), p["taboos"]
        assert "+" not in p["theme"], p["theme"]  # 上下同卦意象去重
        assert p["theme"] and p["emotion_curve"] and p["character_tendency"]
        assert len(p["plot_pool"]) >= 3 and len(p["taboos"]) >= 1


# ═══════════════════════════════════════════════════════════════
# Test 5: 太乙 2004 盘 + 金镜式经算术链
# ═══════════════════════════════════════════════════════════════

def test_taiyi_2004() -> None:
    """2004 年盘（默认积年基准）：艮 3 宫第 3 年理人；主算链自洽。"""
    c = taiyi.cast({"year": 2004})["chart"]
    check("太乙落艮3宫", c["taiyi_gong"] == "艮")
    check("第3年理人",
          c["taiyi_nian"] == 3 and c["sancai"] == "理人")
    check("主算24→主大将4", c["zhu_suan"] == 24 and c["zhu_dajiang"] == 4)
    # 金镜式经原例算术链：算29 → 大将9宫 → 参将9*3=27取7宫
    # （docstring 声称的口径；引擎内无 seeds 复现"主算29"原例，
    #  锁算术函数本身）
    check("金镜式经算术链 29→9→7",
          taiyi._dajiang(29) == 9 and taiyi._canjiang(9) == 7)


# ═══════════════════════════════════════════════════════════════
# Test 6: 确定性——同 seeds 必得同盘局（核心承诺）
# ═══════════════════════════════════════════════════════════════

def test_determinism_same_seeds_same_plate() -> None:
    """各术数同 seeds 两次起局逐字节一致（纯查表零随机承诺）。"""
    cases = [
        (qimen, {"dun": "yang", "ju": 3, "ganzhi": "丙寅"}),
        (liuren, {"ri_gan": "庚", "ri_zhi": "午", "shi": "卯", "yuejiang": "戌"}),
        (ziwei, {"yue": 5, "shi": 3, "ri": 17}),
        (meihua, {"shang": 1, "xia": 6, "yao": 4}),
        (taiyi, {"year": 1997}),
        (xiaoliuren, {"yue": 3, "ri": 15, "shi": 7}),
    ]
    for mod, seeds in cases:
        r1 = mod.cast(dict(seeds))
        r2 = mod.cast(dict(seeds))
        check(f"{mod.__name__} 同 seeds 同盘局", r1 == r2)


# ═══════════════════════════════════════════════════════════════
# Test 7: 非法入参防御（修复前：KeyError/TypeError 炸穿 / 静默错盘）
# ═══════════════════════════════════════════════════════════════

_BAD_INPUTS = [
    ("奇门干支奇偶不配(旧:KeyError)", qimen.cast,
     {"dun": "yang", "ju": 2, "ganzhi": "甲丑"}),
    ("奇门 ju=True(旧:当1局)", qimen.cast, {"dun": "yang", "ju": True}),
    ("奇门非法日期(旧:静默错盘)", qimen.cast,
     {"date": "2026-02-30", "hour": 10}),
    ("奇门 hour=12.5(旧:TypeError)", qimen.cast,
     {"date": "2026-05-01", "hour": 12.5}),
    ("奇门 hour='12'(旧:TypeError)", qimen.cast,
     {"date": "2026-05-01", "hour": "12"}),
    ("六壬干支奇偶不配(旧:静默错盘)", liuren.cast,
     {"ri_gan": "甲", "ri_zhi": "丑", "shi": "子", "yuejiang": "子"}),
    ("梅花布尔入参(旧:乾为天)", meihua.cast,
     {"shang": True, "xia": True, "yao": True}),
    ("紫微布尔入参(旧:当1月)", ziwei.cast, {"yue": True, "shi": 2, "ri": 5}),
    ("小六壬布尔入参", xiaoliuren.cast, {"yue": True, "ri": 2, "shi": 3}),
    ("太乙布尔入参", taiyi.cast, {"year": True}),
]


@pytest.mark.parametrize("label,fn,seeds", _BAD_INPUTS)
def test_bad_inputs_raise_valueerror(label, fn, seeds) -> None:
    """全部非法入参必须抛 ValueError（不炸穿、不错盘）。"""
    with pytest.raises(ValueError):
        fn(seeds)
    check(label, True)


def test_liuren_random_couple_sampling():
    """17号单验收：六壬随机起局 100% 合法（日干支六十甲子耦合抽样）。"""
    print("=" * 60)
    print("17号单: 六壬随机干支耦合抽样")
    print("=" * 60)
    from divination import cast, random_seeds

    _gan = "甲乙丙丁戊己庚辛壬癸"
    _zhi = "子丑寅卯辰巳午未申酉戌亥"
    ok = 0
    for _ in range(500):
        seeds = random_seeds("liuren")
        g, z = _gan.index(seeds["ri_gan"]), _zhi.index(seeds["ri_zhi"])
        # 六十甲子合法对：干支同奇偶
        assert g % 2 == z % 2, (
            f"非法干支配对: {seeds['ri_gan']}{seeds['ri_zhi']}")
        r = cast("liuren", seeds, reason="随机耦合抽样回归")
        assert not r.get("error"), r
        ok += 1
    print(f"  [ok] 500/500 随机起局全部合法且可起局")
    check = True
    assert check
    print()
