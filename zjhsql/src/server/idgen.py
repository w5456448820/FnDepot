# -*- coding: utf-8 -*-
"""
证件号生成器 · fnOS Web 版算法内核
来源：https://github.com/w5456448820/id-number-generator
桌面版 V3.2.5 的单文件 id_generator.py，按行抽取其中的常量、数据加载与号码生成算法，
未改动任何校验位算法。桌面专属的 Tkinter 界面在 Web 版中由 app/www 前端取代；
证件照（app/server/photo）与联网更新（app/server/datasync.py）已同步移植。

【声明】本工具生成的所有号码均为随机虚构，仅供软件测试、系统联调、数据脱敏演示，
严禁用于伪造证件或绕过实名认证。
"""
import json
import os
import random
import re
from datetime import date, datetime, timedelta

APP_VERSION = "3.2.5"                 # 上游桌面版算法内核版本
APP_VERSION_TAG = "V" + APP_VERSION
APP_NAME = "ZhengJianHaoGenerator"
UPSTREAM_REPO_URL = "https://github.com/w5456448820/id-number-generator"  # 上游桌面版源码（发行版 / 检查更新）
REPO_URL = "https://github.com/w5456448820/FnDepot"                        # 应用界面展示的项目仓库
FEEDBACK_URL = REPO_URL + "/issues/new"                                     # 问题反馈：走应用源仓库，与页脚展示一致

# 数据目录：app/server（与四个 JSON 同目录，随包分发）
DATA_DIR = os.path.dirname(os.path.abspath(__file__))


def _user_data_dir():
    """联网更新结果的持久化目录（可选层）

    优先级：环境变量 ZJH_DATA_DIR（由 cmd/main 设为 fnOS 的 $TRIM_PKGVAR/data）
            > server/../var/data 兜底。
    该目录存在同名 JSON 时优先于随包内置数据，实现「更新成功用新数据、
    删除即回落内置数据」的可逆语义。
    """
    p = os.environ.get("ZJH_DATA_DIR", "").strip()
    if p:
        return p
    return os.path.join(os.path.dirname(DATA_DIR), "var", "data")


USER_DATA_DIR = _user_data_dir()

DISCLAIMER = ("本工具生成的所有号码均为随机虚构，仅供软件测试、系统联调、数据脱敏演示使用；"
              "严禁用于伪造证件、冒用他人身份或绕过实名认证等非法用途，由此产生的法律责任由使用者自负。")

# =============================================================================
# 一、常量（源自 V3.2.5 §1.1 ~ §1.7，逐行一致）
# =============================================================================


check_dict = {
    '0': 0, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9,
    'A': 10, 'B': 11, 'C': 12, 'D': 13, 'E': 14, 'F': 15, 'G': 16, 'H': 17, 'J': 18, 'K': 19,
    'L': 20, 'M': 21, 'N': 22, 'P': 23, 'Q': 24, 'R': 25, 'T': 26, 'U': 27, 'W': 28,
    'X': 29, 'Y': 30}
dict_check = {value: key for key, value in check_dict.items()}
area_code = [
    110000, 120000, 130000, 140000, 150000, 210000, 220000, 230000, 310000,
    320000, 330000, 340000, 350000, 360000, 370000, 410000, 420000, 430000,
    440000, 450000, 460000, 500000, 510000, 520000, 530000, 540000, 610000,
    620000, 630000, 640000, 650000, 710000, 810000, 820000]
manage_code = [9]
type_code = [1, 2, 3, 9]

weight_code = [1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28]



# ---- 1.2 居民身份证号码 ----
ID_WEIGHT = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
ID_CHECK = "10X98765432"


MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


# 出生年份允许范围：下限 1900，上限 = 系统当前年份 + 10 年（下拉框最大年份同此值）
YEAR_MIN = 1900
YEAR_MAX = date.today().year + 10



# ---- 1.5 行政区划内存数据与索引 ----
# 直辖市与省直辖县级单位在民政部页面上没有独立的市级记录，联网更新解析时
# 按 6 位码前 4 位合成市级节点，名称与内置 pca-code.json 保持一致。
DIRECT_CITY_NAMES = {
    "1101": "市辖区", "1102": "县",
    "1201": "市辖区", "1202": "县",
    "3101": "市辖区", "3102": "县",
    "5001": "市辖区", "5002": "县",
    "4190": "省直辖县级行政区划",
    "4290": "省直辖县级行政区划",
    "4690": "省直辖县级行政区划",
    "6590": "自治区直辖县级行政区划",
}

DISTRICTS = []
PROVINCES = []
PROV_BY_NAME = {}
ALL_DISTRICT_CODES = []
PROV_CODES = {}
CITY_CODES = {}


# ---- 1.6 银行卡 BIN 数据 ----
BANKS = []
CARD_TYPES = {"DC": "借记卡", "CC": "信用卡", "SCC": "准贷记卡", "PC": "预付费卡"}

CARD_TYPE_CODE = {v: k for k, v in CARD_TYPES.items()}


# ---- 1.7 手机号段数据 ----
PHONE_DATA = {}
PHONE_ISPS = ["移动", "联通", "电信", "广电", "虚拟"]
PHONE_LIMIT = 40
ISP_MAP = {"移动": "移动", "联通": "联通", "电信": "电信", "广电": "广电",
           "移动虚拟": "虚拟", "联通虚拟": "虚拟", "电信虚拟": "虚拟"}

# ---- 1.7.1 民族数据（GB/T 3304-1991 全部 56 个民族，身份证件面用简称） ----
# 证件面上的民族一律书写简称（「汉」「蒙古」「回」…），与二代身份证实际排版一致，
# 不写「汉族」「蒙古族」。
# V3.1.11：民族纳入「数据更新」体系 —— 内置 nations.json 随程序打包，运行时由
# reload_nations() 从数据文件加载（本机联网更新 > 程序内置）；下面这份常量只在
# 数据文件缺失或损坏时兜底，保证下拉候选永不为空。
NATIONS_DEFAULT = ["汉", "蒙古", "回", "藏", "维吾尔", "苗", "彝", "壮", "布依", "朝鲜",
                   "满", "侗", "瑶", "白", "土家", "哈尼", "哈萨克", "傣", "黎", "傈僳",
                   "佤", "畲", "高山", "拉祜", "水", "东乡", "纳西", "景颇", "柯尔克孜",
                   "土", "达斡尔", "仫佬", "羌", "布朗", "撒拉", "毛南", "仡佬", "锡伯",
                   "阿昌", "普米", "塔吉克", "怒", "乌孜别克", "俄罗斯", "鄂温克", "德昂",
                   "保安", "裕固", "京", "塔塔尔", "独龙", "鄂伦春", "赫哲", "门巴",
                   "珞巴", "基诺"]
NATIONS = list(NATIONS_DEFAULT)     # 当前生效的民族简称列表（reload_nations 填充）
NATION_ITEMS = []                   # 当前生效的民族明细 [{code, name, short}]

# 第三方转载的民族代码表里仍有个别旧标准用字，统一归一为现行民族名称
NATION_ALIAS = {"毛难族": "毛南", "毛南族": "毛南",
                "崩龙族": "德昂", "德昂族": "德昂"}
# 非民族条目（部分代码表附带「其他」「外国血统」等占位项）
NATION_SKIP = ("其他", "外国血统", "其他民族", "未知")


def nation_short(full):
    """把「蒙古族」等全称归一成证件面简称（「蒙古」）；非民族占位项返回空串"""
    name = str(full or "").strip()
    if not name or name in NATION_SKIP:
        return ""
    if name in NATION_ALIAS:
        return NATION_ALIAS[name]
    return name[:-1] if name.endswith("族") else name




# =============================================================================
# 二、数据路径与加载（源自 V3.2.5 §3.1 ~ §3.2）
#   桌面版从 resource_path() 查找随包资源，Web 版固定为 scripts 同目录。
# =============================================================================


# =============================================================================
# 一·补、联网更新与软件更新常量（源自 V3.2.5 §1.8 ~ §1.11）
#   桌面版用于刷新四份数据和自更新检查，Web 版沿用同一套数据源与镜像顺序。
# =============================================================================

_PKG_VERSION_FALLBACK = "1.2.2"   # 兜底值：找不到 manifest 时使用，打包升级时同步修改


def _detect_pkg_version():
    """读同包 manifest 的 version，避免包版本与界面显示脱节。"""
    here = os.path.dirname(os.path.abspath(__file__))
    for rel in ("../manifest", "../../manifest", "../../../manifest", "manifest"):
        path = os.path.normpath(os.path.join(here, rel))
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                kv = {}
                for line in f:
                    if "=" in line:
                        k, v = line.split("=", 1)
                        kv[k.strip()] = v.strip()
        except OSError:
            continue
        if kv.get("appname") == "zjhsql" and kv.get("version"):
            return kv["version"]
    return _PKG_VERSION_FALLBACK


PKG_VERSION = _detect_pkg_version()   # fnOS 应用包版本（与算法内核版本区分）

# 民政部《县以上行政区划代码》官方页面（行政区划数据的官方来源）
MCA_URL = "https://www.mca.gov.cn/mzsj/xzqh/2023/202301xzqh.html"

# 第三方数据下载：GitHub raw 直连失败时依次尝试公共镜像
GH_MIRRORS = ("https://raw.githubusercontent.com/%s",
              "https://ghproxy.net/https://raw.githubusercontent.com/%s",
              "https://gh-proxy.com/https://raw.githubusercontent.com/%s",
              "https://raw.gitmirror.com/%s")

BANKS_BIN_PATH = "conf2t/bcbc/master/data/bin.csv"
BANKS_NAME_PATH = "conf2t/bcbc/master/data/name.csv"
PHONE_TXT_PATH = "ALI1416/phone2region/master/data/phone2region.txt"
PHONE_ZDB_PATH = "ALI1416/phone2region/master/data/phone2region.zdb"
NATION_GH_PATHS = (
    "Lingtin/json-in-common-use/master/"
    "56%E4%B8%AA%E5%90%8D%E6%97%8F%E6%95%B0%E6%8D%AE.json",
    "percy507/useful_DB/master/"
    "%E4%B8%AD%E5%9B%BD-%E6%B0%91%E6%97%8F.json",
)

DISTRICT_VERSION = "2023 年版"
NATION_VERSION = "GB/T 3304-1991"
DATA_FILES = ("pca-code.json", "banks.json", "phonearea.json", "nations.json")
OFFLINE_NOTE = ("内置离线数据：四类数据随程序内置，断网即可生成全部六类号码；"
                "联网更新为可选增强，可随时点「立即更新」刷新，更新失败自动回落内置版本。")
NET_UPDATE_ENABLED = True

# 数据源优先级：以中国官方数据为主，其他数据源为辅；官方数据不全时由辅助数据补充
SOURCE_POLICY = "数据以中国官方数据为主，其他数据源为辅；官方数据不全时，由辅助数据补充。"
TIER_OFFICIAL = "official"
TIER_OFFICIAL_AUX = "official_aux"
TIER_AUX_FILL = "aux_fill"
TIER_AUX = "aux"
TIER_TEXT = {TIER_OFFICIAL: "官方", TIER_OFFICIAL_AUX: "官方+辅助",
             TIER_AUX_FILL: "辅助补充", TIER_AUX: "辅助"}
TIER_LEGEND = ("官方：国家部委官方发布；官方+辅助：以官方标准为准，公示明细由辅助源补齐；"
               "辅助补充 / 辅助：官方未公开发布该类明细，暂由辅助源提供。")

SOURCE_SHORT = {"pca-code.json": "民政部官网",
                "banks.json": "conf2t/bcbc",
                "phonearea.json": "phone2region",
                "nations.json": "GB/T 3304-1991"}
SOURCE_TIER = {"pca-code.json": TIER_OFFICIAL,
               "banks.json": TIER_AUX,
               "phonearea.json": TIER_AUX_FILL,
               "nations.json": TIER_OFFICIAL_AUX}
OPENSTD_GB3304 = ("https://openstd.samr.gov.cn/bzgk/gb/newGbInfo"
                  "?hcno=E5C3271B62636C5DA6853A0DA23EBBA9")
SOURCE_LINKS = {
    "pca-code.json": [("民政部", MCA_URL)],
    "banks.json": [("bcbc", "https://github.com/conf2t/bcbc")],
    "phonearea.json": [("phone2region", "https://github.com/ALI1416/phone2region")],
    "nations.json": [("GB/T 3304-1991", OPENSTD_GB3304),
                     ("转载", "https://github.com/Lingtin/json-in-common-use")],
}

# 软件自身版本更新：查 FnDepot 自己的 Releases（fnOS 应用包 = FPK，走包版本号）
RELEASE_PAGE = REPO_URL + "/releases/latest"
RELEASE_API = ("https://api.github.com/repos/w5456448820/FnDepot/"
               "releases?per_page=30")
# Release tag 命名：v1.1.9 / 1.1.9 / zjhsql-v1.1.9 均认，其它应用的包 tag 自动跳过
RELEASE_TAG_RE = re.compile(r"^(?:zjhsql|zjhsql[-_ ]fnos)?[-_ ]?[vV]?"
                            r"(\d+(?:\.\d+){0,3})$", re.I)
API_MIRRORS = ("%s", "https://ghfast.top/%s",
               "https://gh-proxy.com/%s", "https://ghproxy.net/%s")
NET_TIMEOUT = 60               # 单个数据源超时（秒），避免页面长时间等待


def data_path(name):
    """返回数据文件路径：联网更新过的用户副本优先，其次随包内置"""
    p = os.path.join(USER_DATA_DIR, name)
    if os.path.isfile(p):
        return p
    return os.path.join(DATA_DIR, name)



def load_json(name, default):
    """读取数据目录下的 JSON 文件，失败或内容非法时返回 default"""
    try:
        with open(data_path(name), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def load_districts():
    """读取内置行政区划数据 pca-code.json，返回省级列表"""
    raw = load_json("pca-code.json", [])
    return raw if isinstance(raw, list) else []


def normalize_districts(raw):
    """
    规整行政数据：只保留合法的 6 位区县码作为身份证地址码。
    东莞、中山、三沙、儋州、嘉峪关等不设区的地级市没有 6 位区县码，
    统一补一个“市本级”选项（市码 + 00，如 441900），保证这些市仍可选中。
    """
    out = []
    for p in raw:
        pcode = str(p.get("code", ""))
        if len(pcode) != 2 or not pcode.isdigit():
            continue
        cities = []
        for c in p.get("children") or []:
            ccode = str(c.get("code", ""))
            if len(ccode) != 4 or not ccode.isdigit():
                continue
            raw_children = c.get("children") or []
            valid = [d for d in raw_children
                     if len(str(d.get("code", ""))) == 6 and str(d.get("code")).isdigit()]
            dists = []
            if not valid or len(valid) != len(raw_children):
                dists.append({"code": ccode + "00", "name": "（市本级）" + c.get("name", "")})
            dists.extend({"code": d["code"], "name": d["name"]} for d in valid)
            cities.append({"code": ccode, "name": c.get("name", ""), "children": dists})
        out.append({"code": pcode, "name": p.get("name", ""), "children": cities})
    return out


def reload_regions():
    """（重新）加载行政区划数据并重建索引，联网更新地区数据后调用"""
    global DISTRICTS, PROVINCES, ALL_DISTRICT_CODES, PROV_CODES, CITY_CODES
    DISTRICTS = normalize_districts(load_districts())
    PROVINCES = [(p["code"], p["name"], p["children"]) for p in DISTRICTS]

    # 真实区县地址码索引：随机选择时只在真实存在的层级代码中抽取
    ALL_DISTRICT_CODES = [d["code"]
                          for _pc, _pn, _cs in PROVINCES
                          for _c in _cs
                          for d in (_c.get("children") or [])
                          if len(str(d.get("code", ""))) == 6 and str(d.get("code")).isdigit()]
    PROV_CODES = {}
    CITY_CODES = {}
    for _pc, _pn, _cs in PROVINCES:
        _prov_pool = []
        for _c in _cs:
            _dpool = [d["code"] for d in (_c.get("children") or [])
                      if len(str(d.get("code", ""))) == 6 and str(d.get("code")).isdigit()]
            if _dpool:
                CITY_CODES[_c["code"]] = _dpool
                _prov_pool.extend(_dpool)
        if _prov_pool:
            PROV_CODES[_pc] = _prov_pool

    PROV_BY_NAME.clear()
    for _pc, _pn, _cs in PROVINCES:
        PROV_BY_NAME[_pn] = (_pc, _cs)


def reload_banks():
    """加载银行卡 BIN 数据"""
    global BANKS
    raw = load_json("banks.json", {})
    lst = raw.get("banks") if isinstance(raw, dict) else None
    out = []
    for b in lst or []:
        bins = []
        for x in b.get("bins") or []:
            try:
                bin6, typ, ln = str(x[0]), str(x[1]), int(x[2])
            except Exception:
                continue
            if bin6.isdigit() and ln > len(bin6):
                bins.append((bin6, typ, ln))
        if bins:
            out.append({"code": str(b.get("code") or b.get("name") or ""),
                        "name": str(b.get("name") or b.get("code") or ""),
                        "bins": bins})
    out.sort(key=lambda x: x["name"])
    BANKS = out


def reload_phone():
    """加载手机号段数据"""
    global PHONE_DATA
    raw = load_json("phonearea.json", {})
    data = raw.get("data") if isinstance(raw, dict) else None
    PHONE_DATA = data if isinstance(data, dict) else {}


def reload_nations():
    """加载民族数据（nations.json），失败或数据不完整时回落到内置默认列表"""
    global NATIONS, NATION_ITEMS
    raw = load_json("nations.json", {})
    items = raw.get("nations") if isinstance(raw, dict) else None
    out, seen = [], set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        short = str(it.get("short") or nation_short(it.get("name")) or "").strip()
        if not short or short in seen:
            continue
        seen.add(short)
        out.append({"code": str(it.get("code") or ""),
                    "name": str(it.get("name") or (short + "族")),
                    "short": short})
    if len(out) >= 50:
        NATION_ITEMS = out
        NATIONS = [x["short"] for x in out]
    else:
        NATION_ITEMS = [{"code": "%02d" % (i + 1), "name": s + "族", "short": s}
                        for i, s in enumerate(NATIONS_DEFAULT)]
        NATIONS = list(NATIONS_DEFAULT)




# ---- 启动即加载（桌面版 §3.3 去除 init_save_root / init_update_dir） ----
def data_status():
    """四份数据文件的当前状态：路径、来源层级、大小、更新时间、是否用户更新副本"""
    out = []
    for name in DATA_FILES:
        builtin = os.path.join(DATA_DIR, name)
        user = os.path.join(USER_DATA_DIR, name)
        active = data_path(name)
        tier = SOURCE_TIER.get(name, "")
        item = {"file": name,
                "source": SOURCE_SHORT.get(name, ""),
                "tier": tier,
                "tier_text": TIER_TEXT.get(tier, ""),
                "links": [{"name": a, "url": b} for a, b in SOURCE_LINKS.get(name, [])],
                "user_override": os.path.isfile(user),
                "builtin_size": os.path.getsize(builtin) if os.path.isfile(builtin) else 0,
                "size": os.path.getsize(active) if os.path.isfile(active) else 0,
                "mtime": ""}
        try:
            item["mtime"] = datetime.fromtimestamp(
                os.path.getmtime(active)).strftime("%Y-%m-%d %H:%M")
        except Exception:
            item["mtime"] = ""
        raw = load_json(name, None)
        meta = raw.get("meta") if isinstance(raw, dict) else None
        item["meta"] = meta if isinstance(meta, dict) else {}
        if name == "pca-code.json":
            item["count"] = len(ALL_DISTRICT_CODES)
        elif name == "banks.json":
            item["count"] = len(BANKS)
        elif name == "phonearea.json":
            item["count"] = sum(len(segs) for p in PHONE_DATA.values()
                                for c in p.values() for segs in c.values())
        else:
            item["count"] = len(NATIONS)
        out.append(item)
    return out


def reload_all():
    """重载四类数据并重建索引（联网更新成功后调用）"""
    reload_regions()
    reload_banks()
    reload_phone()
    reload_nations()
    return data_status()


reload_all()


# =============================================================================
# 三、号码生成算法（源自 V3.2.5 §4，逐行一致）
# =============================================================================



def create_organization():
    """生成 9 位组织机构代码（8 位本体 + 1 位校验码）"""
    ww = [3, 7, 9, 10, 5, 8, 4, 2]
    cc = []
    dd = 0
    for i in range(8):
        cc.append(random.randint(1, 9))
        dd = dd + cc[i] * ww[i]
    for i in range(len(cc)):
        cc[i] = str(cc[i])
    C9 = 11 - dd % 11
    if C9 == 10:
        C9 = "X"
    elif C9 == 11:
        # 修正原版缺陷：GB11714 规定校验码为 11 时应取 "0"，原版返回空串导致后续越界
        C9 = "0"
    else:
        C9 = str(C9)
    cc.append(C9)
    return "".join(cc)


def create_social_credit(area6=""):
    """
    生成 18 位统一社会信用代码。
    area6：可选的 6 位登记管理机关行政区划码（第 3~8 位）；
           留空或非法时随机取一个省级区划码，保持随机生成的原有行为。
    """
    area6 = str(area6 or "").strip()
    if len(area6) != 6 or not area6.isdigit():
        area6 = str(random.choice(area_code))
    org_code = create_organization().replace("-", "")
    total = 0
    code = (str(random.choice(manage_code)) + str(random.choice(type_code))
            + area6 + org_code)
    for i in range(17):
        total = total + check_dict[code[i]] * weight_code[i]
    # 修正原版缺陷：total % 31 == 0 时 31-0=31 会触发 KeyError
    C18 = dict_check[(31 - total % 31) % 31]
    return code + C18


# ---- 4.2 营业执照注册号（15 位，ISO 7064 MOD 11-2） ----


def biz_check_code(body14):
    """
    计算 15 位工商登记注册号的第 15 位校验码。
    算法即 ISO 7064:1983 MOD 11-2（混合系统）：模数 11、基数 2，
    逐位做 n = ((d + n) % 10) * 2 % 11 迭代，末值换算为校验码。
    """
    n = 10
    for ch in body14:
        n = (int(ch) + n) % 10
        if n == 0:
            n = 10
        n = (n * 2) % 11
    if n == 0:
        return "1"
    if n == 1:
        return "0"
    return str(11 - n)


def create_business_license(area6=""):
    """
    生成 15 位营业执照注册号：
      6 位登记机关行政区划码 + 8 位顺序码 + 1 位校验码。
      顺序码首位不为 0；区划码默认取真实区县码，也可由界面地区选择传入。
    """
    area6 = str(area6 or "").strip()
    if len(area6) != 6 or not area6.isdigit():
        area6 = build_area6("", "", "")
    body = (area6 + str(random.randint(1, 9))
            + "".join(str(random.randint(0, 9)) for _ in range(7)))
    return body + biz_check_code(body)


# ---- 4.3 居民身份证号码（GB 11643-1999） ----


def id_check_code(body17):
    """按 GB 11643-1999 计算第 18 位校验码"""
    total = 0
    for i in range(17):
        total += int(body17[i]) * ID_WEIGHT[i]
    return ID_CHECK[total % 11]


def build_area6(prov, city, dist):
    """
    由三级选择的行政区划代码拼出 6 位地址码：
    prov/city/dist 分别为 2 / 4 / 6 位代码。
    选“随机”（空）时，从该层级下真实存在的区县码中随机抽取，不再拼凑随机数字，
    保证生成的地址码在 GB/T 2260 中有对应行政区划。
    """
    if dist:
        return dist
    if city:
        pool = CITY_CODES.get(city) or []
        if pool:
            return random.choice(pool)
        return city + "00"
    if prov:
        pool = PROV_CODES.get(prov) or []
        if pool:
            return random.choice(pool)
        return prov + "0000"
    if ALL_DISTRICT_CODES:
        return random.choice(ALL_DISTRICT_CODES)
    return "110101"


def days_in_month(y, m):
    """返回指定年月的天数（含闰年判断）"""
    if m == 2 and y % 4 == 0 and (y % 100 != 0 or y % 400 == 0):
        return 29
    return MONTH_DAYS[m - 1]


def valid_date(y, m, d):
    """判断年月日是否为真实存在的日期（含闰年、大小月）"""
    try:
        date(y, m, d)
        return True
    except ValueError:
        return False


def normalize_birth(raw):
    """
    把手输的多种日期写法规范为 8 位 YYYYMMDD：
      19900101 / 1990-1-1 / 1990.1.1 / 1990/01/01 / 1990年1月1日 / 900101（两位年）/ 1990（仅年份）
    空串返回 ""（表示随机生成）；无法识别返回 None
    """
    t = (raw or "").strip()
    if not t or t == "随机":
        return ""
    for sep in ("年", "月", "/", ".", "。", "\\", "－", "—", "_", "－"):
        t = t.replace(sep, "-")
    t = t.replace("日", "")
    groups = [g for g in re.split(r"[-\s,，、]+", t) if g]
    y = m = d = None
    if len(groups) >= 3 and all(g.isdigit() for g in groups[:3]):
        y, m, d = int(groups[0]), int(groups[1]), int(groups[2])
        if y < 100:
            y += 1900 if y > 40 else 2000
    elif len(groups) == 1 and groups[0].isdigit():
        dig = groups[0]
        if len(dig) == 8:
            y, m, d = int(dig[:4]), int(dig[4:6]), int(dig[6:8])
        elif len(dig) == 6:
            yy = int(dig[:2])
            y, m, d = (1900 if yy > 40 else 2000) + yy, int(dig[2:4]), int(dig[4:6])
        elif len(dig) == 4:
            y, m, d = int(dig), 1, 1
    if y is None:
        return None
    if not (YEAR_MIN <= y <= YEAR_MAX):
        return None
    if not valid_date(y, m, d):
        return None
    return "%04d%02d%02d" % (y, m, d)


def create_id_number(area="", birthday="", sex="随机"):
    """
    生成 18 位居民身份证号码（随机虚构，仅测试用）
    area     : 6 位地址码，留空则随机
    birthday : 8 位出生日期 YYYYMMDD，留空则随机 1960-01-01 ~ 2005-12-31
    sex      : "随机" / "男" / "女"，决定顺序码第 3 位的奇偶
    返回 (号码, 错误信息)
    """
    area = str(area).strip()
    if area == "":
        area = build_area6("", "", "")
    elif len(area) == 2 and area.isdigit():
        area = build_area6(area, "", "")
    elif len(area) == 4 and area.isdigit():
        area = build_area6("", area, "")
    elif not (len(area) == 6 and area.isdigit()):
        return "", "地区码需为 6 位数字"

    # 出生日期：与桌面版一致，允许 19900101 / 1990-1-1 / 1990.1.1 / 1990年1月1日 / 1990 等写法
    birth_norm = normalize_birth(birthday)
    if birth_norm is None:
        return "", "出生日期无法识别，示例：19900101、1990-1-1、1990年1月1日"
    if birth_norm == "":
        start = date(1960, 1, 1)
        span = (date(2005, 12, 31) - start).days
        d = start + timedelta(days=random.randint(0, span))
        birthday = d.strftime("%Y%m%d")
    else:
        birthday = birth_norm
        try:
            date(int(birthday[0:4]), int(birthday[4:6]), int(birthday[6:8]))
        except ValueError:
            return "", "出生日期不是有效日期"
        if not (YEAR_MIN <= int(birthday[0:4]) <= YEAR_MAX):
            return "", "出生年份超出合理范围"

    # 顺序码（第 17 位奇数为男、偶数为女）
    order = random.randint(1, 999)
    if sex == "男" and order % 2 == 0:
        order = order - 1 if order > 1 else order + 1
    elif sex == "女" and order % 2 == 1:
        order = order + 1 if order < 999 else order - 1
    body = area + birthday + "%03d" % order
    return body + id_check_code(body), ""


# ---- 4.4 银行卡号（Luhn 校验） ----


def luhn_digit(body):
    """计算 Luhn（ISO/IEC 7812）校验位：body 为不含校验位的卡号数字串"""
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def create_bank_card(bank_code="", card_type=""):
    """
    生成一张通过 Luhn 校验的银行卡号（随机虚构，不对应任何真实账户）。
    bank_code : 银行代码（如 ICBC），留空则从全部银行中随机
    card_type : DC / CC / SCC / PC，留空则不限卡类型
    返回 (卡号, 错误信息)
    """
    if not BANKS:
        return "", "缺少银行卡 BIN 数据（banks.json），请先联网更新数据"
    pool = BANKS if not bank_code else [b for b in BANKS if b["code"] == bank_code]
    cands = []
    for b in pool:
        for bin6, typ, ln in b["bins"]:
            if not card_type or typ == card_type:
                cands.append((bin6, ln))
    if not cands:
        return "", "该银行没有所选卡类型的卡号前缀数据，请调整后重试"
    bin6, ln = random.choice(cands)
    body = bin6 + "".join(str(random.randint(0, 9)) for _ in range(max(ln, len(bin6) + 1) - 1 - len(bin6)))
    return body + luhn_digit(body), ""


# ---- 4.5 手机号码（按号段归属地） ----


def create_phone(prov="", city="", isp=""):
    """
    按号段归属地生成 11 位手机号（随机虚构，不对应任何真实用户）。
    prov / city : 省 / 市名称（取自手机号段数据），留空则不限
    isp         : 移动 / 联通 / 电信 / 广电 / 虚拟，留空则不限
    返回 (号码, 错误信息)
    """
    if not PHONE_DATA:
        return "", "缺少手机号段数据（phonearea.json），请先联网更新数据"
    provinces = [prov] if prov else list(PHONE_DATA.keys())
    pool = []
    for p in provinces:
        for c, cos in (PHONE_DATA.get(p) or {}).items():
            if city and c != city:
                continue
            for name, segs in cos.items():
                if isp and name != isp:
                    continue
                pool.extend(segs)
    if not pool:
        return "", "该地区没有可用的号段数据，请调整地区或运营商"
    return random.choice(pool) + "".join(str(random.randint(0, 9)) for _ in range(4)), ""


# =============================================================================
# 四、Web 服务层（本文件新增：参数规整、批量生成、下拉数据）
# =============================================================================

KINDS = ("scc", "biz", "org", "id", "phone", "bank")
MAX_COUNT = 200


def _area6_of(prov="", city="", dist=""):
    """
    由省/市/区代码拼出 6 位行政区划码，与桌面版 biz_area() / current_area() 完全一致：
    未选（留空）时从真实区县码池随机抽取，选中某级时从该级下属真实区县码中随机。
    """
    dist = str(dist or "").strip()
    city = str(city or "").strip()
    prov = str(prov or "").strip()
    dist = dist if (len(dist) == 6 and dist.isdigit()) else ""
    city = city if (len(city) == 4 and city.isdigit()) else ""
    prov = prov if (len(prov) == 2 and prov.isdigit()) else ""
    return build_area6(prov, city, dist)


def generate(kind, count=1, prov="", city="", dist="",
             birthday="", sex="随机", org_format="dash",
             bank="", card_type="", phone_prov="", phone_city="", isp=""):
    """生成号码，返回 (号码列表, 错误信息)"""
    kind = str(kind or "").strip()
    if kind not in KINDS:
        return [], "未知的号码类型"
    try:
        count = int(count)
    except Exception:
        return [], "生成数量需为整数"
    count = max(1, min(MAX_COUNT, count))

    codes = []
    for _ in range(count):
        if kind == "scc":
            codes.append(create_social_credit(area6=_area6_of(prov, city, dist)))
        elif kind == "biz":
            codes.append(create_business_license(area6=_area6_of(prov, city, dist)))
        elif kind == "org":
            code = create_organization()
            fmt = str(org_format or "dash").strip().lower()
            if fmt == "plain":
                codes.append(code)
            else:
                codes.append(code[:8] + "-" + code[8:])
        elif kind == "id":
            code, err = create_id_number(area=_area6_of(prov, city, dist),
                                         birthday=birthday, sex=sex)
            if err:
                return [], err
            codes.append(code)
        elif kind == "phone":
            code, err = create_phone(prov=phone_prov, city=phone_city, isp=isp)
            if err:
                return [], err
            codes.append(code)
        elif kind == "bank":
            code, err = create_bank_card(bank_code=bank, card_type=card_type)
            if err:
                return [], err
            codes.append(code)
    return codes, ""


def districts_payload():
    """三级行政区划，供前端下拉联动"""
    return [{"code": pc, "name": pn,
             "cities": [{"code": c["code"], "name": c["name"],
                         "districts": [{"code": d["code"], "name": d["name"]}
                                       for d in (c.get("children") or [])]}
                        for c in cs]}
            for pc, pn, cs in PROVINCES]


def source_rows():
    """
    「数据来源与联网更新」表格行：数据类别 / 来源名称 / 来源链接 / 来源性质 / 记录数 / 生效版本日期。
    记录数与版本日期按当前生效数据实时统计，联网更新后自动变化。
    """
    n_prov = len(PROVINCES)
    n_city = sum(len(cs) for _pc, _pn, cs in PROVINCES)
    n_dist = sum(len(c.get("children") or []) for _pc, _pn, cs in PROVINCES for c in cs)
    n_bank = len(BANKS)
    n_bin = sum(len(b.get("bins") or []) for b in BANKS)
    n_seg = sum(len(segs) for p in PHONE_DATA.values()
                for c in p.values() for segs in c.values())
    phone_meta = (load_json("phonearea.json", {}) or {}).get("meta") or {}
    banks_meta = (load_json("banks.json", {}) or {}).get("meta") or {}

    def row(name, file, count, version):
        tier = SOURCE_TIER.get(file, "")
        links = SOURCE_LINKS.get(file) or [("", "")]
        return {"name": name,
                "source": SOURCE_SHORT.get(file, ""),
                "link": links[0][1],
                "tier": tier,
                "tier_text": TIER_TEXT.get(tier, ""),
                "count": count,
                "version": version or "-"}

    return [
        row("行政区划", "pca-code.json",
            "%d 省 / %d 市 / %d 区县" % (n_prov, n_city, n_dist), DISTRICT_VERSION),
        row("民族代码表", "nations.json", "%d 个民族" % len(NATIONS), NATION_VERSION),
        row("手机号段", "phonearea.json", "%d 个号段" % n_seg,
            str(phone_meta.get("updated") or "")),
        row("银行卡 BIN", "banks.json", "%d 家 / %d 个 BIN" % (n_bank, n_bin),
            str(banks_meta.get("updated") or "")),
    ]


def meta_payload():
    """下拉与元信息：版本、银行清单、卡类型、手机号段地区、民族"""
    phone = []
    for pname in sorted(PHONE_DATA.keys()):
        cities = []
        for cname in sorted((PHONE_DATA.get(pname) or {}).keys()):
            isps = [x for x in PHONE_ISPS if x in (PHONE_DATA[pname][cname] or {})]
            cities.append({"name": cname, "isps": isps})
        phone.append({"name": pname, "cities": cities})
    return {
        "version": APP_VERSION,
        "version_tag": APP_VERSION_TAG,
        "pkg_version": PKG_VERSION,
        "repo_url": REPO_URL,
        "feedback_url": FEEDBACK_URL,
        "release_page": RELEASE_PAGE,
        "disclaimer": DISCLAIMER,
        "banks": [{"code": b["code"], "name": b["name"]} for b in BANKS],
        "card_types": [{"code": k, "name": v} for k, v in CARD_TYPES.items()],
        "phone": phone,
        "phone_isps": list(PHONE_ISPS),
        "nations": list(NATIONS),
        "district_count": len(ALL_DISTRICT_CODES),
        "bank_count": len(BANKS),
        "max_count": MAX_COUNT,
        # 数据来源与联网更新（Web 版新增展示项）
        "offline_note": OFFLINE_NOTE,
        "source_policy": SOURCE_POLICY,
        "tier_text": dict(TIER_TEXT),
        "tier_legend": TIER_LEGEND,
        "sources": source_rows(),
        "net_update_enabled": NET_UPDATE_ENABLED,
        "district_version": DISTRICT_VERSION,
        "nation_version": NATION_VERSION,
        "data_status": data_status(),
    }
