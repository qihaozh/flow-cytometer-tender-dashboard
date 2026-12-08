from scraper.extract import (extract_award, extract_brand_model,
                             extract_buyer, normalize)
from scraper.filters import classify_title

# Real layouts seen on ggzy.gov.cn (trimmed).
ZJ_MULTI = """原文链接地址
三、中标（成交）信息
1.中标结果：序号
中标（成交）金额(元)
中标供应商名称
中标供应商地址
评审总得分
1
总价：1968000（元）
浙江纳德科学仪器有限公司
杭州市余杭区
82.46
2
总价：942800（元）
浙江纳德科学仪器有限公司
杭州市余杭区
90.76
四、主要标的信息
货物类主要标的信息：序号
标项名称
标的名称
品牌
规格型号
数量
单价(元)
1
实验设备（一）
流式细胞分析仪
贝克曼
CytoFLEX
1
796000
2
实验设备（二）
多通道智能膜融合制备仪
迈安纳
XNano Prime X3
1
696000
五、评审专家名单"""

GX_SPLIT = """原文链接地址
五、
成交
信息
序号
中标
供应商
名称
中标
金额
（
元
）
1
广东省科控仪器设备有限公司
采购流式细胞仪
551680
.
00
六
、代理服务费收费标准"""

FAILED = """原文链接地址
三、采购结果
采购包1(流式细胞仪):
废标理由：福建省科学器材进出口有限公司对招标文件实质性要求的响应存在重大偏离，符合性审查不通过。
四、主要标的信息
主要标的信息：无（废标）"""


def test_multi_package_picks_flow_package():
    r = extract_award(normalize(ZJ_MULTI))
    assert r["award_amount"] == 1968000
    assert r["amount_note"] == "flow-package"
    assert r["winners"] == ["浙江纳德科学仪器有限公司"]


def test_brand_and_model_from_subject_table():
    brands, models = extract_brand_model(normalize(ZJ_MULTI))
    assert brands == ["贝克曼库尔特"]
    assert models == ["CytoFLEX"]


def test_amount_split_across_spans():
    r = extract_award(normalize(GX_SPLIT))
    assert r["award_amount"] == 551680
    assert r["winners"] == ["广东省科控仪器设备有限公司"]


def test_yuan_symbol_and_wan_units():
    t = normalize("原文链接地址\n三、中标（成交）信息\n供应商名称：广东永富供应链有限公司\n"
                  "中标金额：人民币肆佰玖拾玖万柒仟元整（\n¥\n4,997,000.00）\n四、主要标的信息")
    assert extract_award(t)["award_amount"] == 4997000
    t2 = normalize("原文链接地址\n三、中标（成交）信息\n中标供应商名称:北京晟瑞仪器有限公司\n中标金额：149.65万元\n四、主要标的信息")
    assert extract_award(t2)["award_amount"] == 1496500


def test_rejected_suppliers_are_not_winners():
    assert extract_award(normalize(FAILED))["winners"] == []


def test_buyer_prefers_unit_over_address():
    assert extract_buyer("采购人名称：江西省南昌市红谷滩区复兴大道西2699号",
                         "南昌医学院一体化科研平台设备采购项目") == "南昌医学院"


def test_brands_not_inherited_from_sibling_notices():
    from scraper.build import _link_projects
    tender = {"project_code": "X1", "brands": [], "models": [], "budget": 600000, "buyer": "某医院"}
    award = {"project_code": "X1", "brands": ["棱镜泰克"], "models": ["LTLumiFloX2060A"],
             "budget": None, "buyer": None}
    _link_projects([tender, award])
    assert tender["brands"] == [] and tender["models"] == []
    assert award["budget"] == 600000 and award["buyer"] == "某医院"


def test_instrument_classification():
    from scraper.instruments import classify, CLC, RUO, SPECTRAL, CONVENTIONAL, MASS
    r = classify("某大学流式细胞仪采购", "货物类\n流式细胞仪\n贝克曼\nCytoFLEX SRT\n1",
                 ["CytoFLEX SRT"], ["贝克曼库尔特"], "某大学")
    assert r["series"] == ["Beckman CytoFLEX SRT"] and r["device_types"] == [CONVENTIONAL]
    assert (r["usage"], r["usage_basis"]) == (RUO, "型号注册属性")
    r = classify("某医院流式细胞仪中标公告", "", ["DxFLEX 3激光13色"], [], "某医院")
    assert r["series"] == ["Beckman DxFLEX"] and r["usage"] == CLC
    r = classify("某医院全光谱流式细胞分析仪招标公告", "", [], [], None)
    assert r["series"] == [] and r["device_types"] == [SPECTRAL] and r["usage"] == CLC
    assert classify("组织成像质谱流式细胞仪采购", "", [], [], None)["device_types"] == [MASS]
    # Upgrade/compatibility remarks in long spec text must not set type or series.
    spec = "▲1.7系统具备进一步升级的能力，可升级至6激光，也可以升级到光谱流式，可以在常规流式与光谱流式自由切换使用。兼容 FACSAria 数据格式"
    r = classify("成像型流式细胞仪采购项目招标公告", spec, [], [], "某海洋大学")
    assert r["series"] == [] and r["device_types"] == [] and r["usage"] == RUO


def test_title_filter():
    assert classify_title("河池市第一人民医院流式细胞仪项目采购成交公告")[0]
    assert not classify_title("乐山市人民医院流式细胞仪等一批设备维保服务中标结果公告")[0]
    assert not classify_title("新疆维吾尔自治区妇幼保健院流式细胞仪试剂及耗材采购项目合同")[0]
    assert not classify_title("CD34检测试剂盒（流式细胞仪法）采购项目中标结果公告")[0]
    assert not classify_title("黄山市人民医院流式细胞抗体采购项目成交结果公告")[0]
