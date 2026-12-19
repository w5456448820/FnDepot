# -*- coding: utf-8 -*-
"""
证件号生成器 · fnOS Web 版联网更新
来源：https://github.com/w5456448820/id-number-generator
移植自桌面版 V3.2.5 的 _http_get() / _gh_get() / parse_mca_html() /
build_pca_from_mca() / build_banks() / build_nations() / build_phone() /
build_phone_zdb() / do_update()，加工口径与上游逐行一致。

与桌面版的差异（Web 版落地方式）：
  1) 写入目录由「用户选择的保存文件夹」改为 fnOS 的 $TRIM_PKGVAR/data
     （即 idgen.USER_DATA_DIR），随包内置数据保持不变，更新失败可随时回落；
  2) 每份数据先写临时文件再原子替换，写完立即 reload 校验，校验不过自动回滚；
  3) 更新过程状态保存在进程内，前端通过 /api/update/status 轮询进度。
"""
import io
import json
import os
import re
import socket
import struct
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from datetime import date

import idgen
from idgen import (BANKS_BIN_PATH, BANKS_NAME_PATH, DIRECT_CITY_NAMES, GH_MIRRORS,
                   ISP_MAP, MCA_URL, NET_TIMEOUT, NATION_GH_PATHS, NATION_VERSION,
                   PHONE_LIMIT, PHONE_TXT_PATH, PHONE_ZDB_PATH, TIER_AUX,
                   TIER_AUX_FILL, TIER_OFFICIAL_AUX, nation_short)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36 ZJHSQL-fnOS/1.1")


# =============================================================================
# 一、网络层（源自 V3.2.5 §5.1）
# =============================================================================

class UpdateError(RuntimeError):
    """数据源不可达或数据不合法"""


def _http_get(url, timeout=None):
    """GET 一个 URL，返回 bytes；网络异常统一抛 UpdateError"""
    timeout = timeout or NET_TIMEOUT
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        raise UpdateError("HTTP %s" % e.code)
    except Exception as e:
        raise UpdateError(str(e) or e.__class__.__name__)


def _gh_get(path, timeout=None):
    """按 GH_MIRRORS 顺序尝试 GitHub 文件，全部失败抛 UpdateError"""
    last = None
    for tpl in GH_MIRRORS:
        url = tpl % path
        try:
            return _http_get(url, timeout)
        except Exception as e:
            last = e
    raise UpdateError("镜像均不可用（%s）" % (last or "unknown"))


def net_available(timeout=3.0):
    """粗判外网可达：民政部与 GitHub raw 任一 443 可连即可"""
    for host in ("www.mca.gov.cn", "raw.githubusercontent.com"):
        try:
            with socket.create_connection((host, 443), timeout=timeout):
                return True
        except Exception:
            continue
    return False


# =============================================================================
# 二、数据加工（源自 V3.2.5 §5.3 ~ §5.5，逐行一致）
# =============================================================================

def _clean_cell(cell):
    t = __import__("re").sub(r"(?is)<[^>]+>", "", cell)
    t = (t.replace("&nbsp;", " ").replace("&#160;", " ")
          .replace("\u3000", " ").replace("\xa0", " ")
          .replace("&amp;", "&"))
    return t.strip().strip("*").strip()


def parse_mca_html(html):
    import re
    prov, city, dist = {}, {}, {}
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", html or ""):
        cells = [_clean_cell(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", row)]
        cells = [c for c in cells if c]
        if len(cells) < 2:
            continue
        m = re.fullmatch(r"(\d{6})", cells[0].replace(" ", ""))
        if not m:
            continue
        code, name = m.group(1), cells[1]
        if not name:
            continue
        if code.endswith("0000"):
            prov[code[:2]] = name
        elif code.endswith("00"):
            city[code[:4]] = name
        else:
            dist[code] = name
    return prov, city, dist


def build_pca_from_mca(html):
    prov, city, dist = parse_mca_html(html)
    if not prov or not dist:
        raise UpdateError("民政部页面解析为空，页面结构可能已调整")
    out = []
    for pcode in sorted(prov):
        city_nodes = []
        for ccode in sorted([c for c in city if c[:2] == pcode]):
            subs = sorted([d for d in dist if d[:4] == ccode])
            city_nodes.append({"code": ccode, "name": city[ccode],
                               "children": [{"code": d, "name": dist[d]} for d in subs]})
        groups = {}
        for d in sorted([x for x in dist if x[:2] == pcode and x[:4] not in city]):
            groups.setdefault(d[:4], []).append(d)
        for gcode in sorted(groups):
            gname = DIRECT_CITY_NAMES.get(gcode)
            if not gname:
                gname = ("市辖区" if pcode in ("11", "12", "31", "50")
                         else "省直辖县级行政区划")
            city_nodes.append({"code": gcode, "name": gname,
                               "children": [{"code": d, "name": dist[d]}
                                            for d in groups[gcode]]})
        if not city_nodes:
            continue
        out.append({"code": pcode, "name": prov[pcode], "children": city_nodes})
    if len(out) < 25:
        raise UpdateError("解析到的省级行政区数量异常：%d 个" % len(out))
    return out


def build_banks(bin_csv, name_csv):
    names = {}
    for line in name_csv.splitlines()[1:]:
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 2 and parts[0]:
            names[parts[0]] = parts[1]
    table = {}
    for line in bin_csv.splitlines()[1:]:
        parts = [x.strip() for x in line.split(",")]
        if len(parts) != 4:
            continue
        bin6, bank, typ, ln = parts
        if not bin6.isdigit() or not ln.isdigit():
            continue
        item = table.setdefault(bank, {"name": names.get(bank, bank), "bins": []})
        item["bins"].append([bin6, typ, int(ln)])
    return {"meta": {"updated": date.today().isoformat(), "source": "conf2t/bcbc",
                     "source_label": "GitHub 开源库 conf2t/bcbc（辅助源）",
                     "official": False, "tier": TIER_AUX},
            "banks": [{"code": k, "name": v["name"], "bins": v["bins"]}
                      for k, v in table.items()]}


def build_nations(raw):
    txt = raw.decode("utf-8", "ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
    data = json.loads(txt)
    if isinstance(data, dict):
        items = data.get("data") or data.get("nations") or data.get("list") or []
    else:
        items = data
    out, seen = [], set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        code = str(it.get("code") or it.get("id") or "").strip()
        full = str(it.get("name") or it.get("nation") or "").strip()
        short = nation_short(full)
        if not short or short in seen:
            continue
        seen.add(short)
        out.append({"code": code, "name": full or (short + "族"), "short": short})
    if len(out) != 56:
        raise UpdateError("民族数据不完整：解析到 %d 项" % len(out))
    if not {"汉", "蒙古", "回", "藏", "维吾尔", "壮"} <= seen:
        raise UpdateError("民族数据缺少关键条目")
    out.sort(key=lambda x: x["code"] or "99")
    return {"meta": {"updated": date.today().isoformat(),
                     "source": NATION_VERSION,
                     "source_label": "国家标准 %s（官方标准）+ 第三方转载明细" % NATION_VERSION,
                     "official": False, "tier": TIER_OFFICIAL_AUX, "nations": len(out)},
            "nations": out}


def build_phone(txt):
    per = {}
    for line in txt.splitlines():
        parts = line.split("|")
        if len(parts) < 6 or len(parts[0]) != 7:
            continue
        isp = ISP_MAP.get(parts[5])
        if not isp:
            continue
        prov = per.setdefault(parts[1], {})
        city = prov.setdefault(parts[2], {})
        segs = city.setdefault(isp, [])
        if len(segs) < PHONE_LIMIT and parts[0] not in segs:
            segs.append(parts[0])
    total = sum(len(v) for p in per.values() for c in p.values() for v in c.values())
    return {"meta": {"updated": date.today().isoformat(),
                     "source": "ALI1416/phone2region",
                     "source_label": "GitHub 开源库 ALI1416/phone2region（辅助源）",
                     "official": False, "tier": TIER_AUX_FILL, "segments": total},
            "data": per}


def build_phone_zdb(raw):
    """解析 phone2region.zdb（ZIP 内二进制索引库），逻辑与上游一致"""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            names = zf.namelist()
            if not names:
                raise UpdateError("手机号段库为空")
            db = zf.read(names[0])
    except Exception as e:
        raise UpdateError("手机号段库解压失败（%s）" % e)
    if len(db) < 32:
        raise UpdateError("手机号段库过短")
    crc32, _ver = struct.unpack_from("<II", db, 0)
    if (zlib.crc32(db[4:]) & 0xFFFFFFFF) != crc32:
        raise UpdateError("手机号段库校验失败")
    vec2, vec1 = struct.unpack_from("<II", db, 12)

    un = struct.unpack_from
    per = {}
    for k in range(700000):
        left, right = un("<II", db, vec2 + ((k >> 8) << 2))
        if left == right:
            continue
        right -= 5
        target = k & 0xFF
        num = -1
        mid = left
        while left <= right:
            mid = (left + right) >> 1
            remain = (mid - vec1) % 5
            if mid - vec1 < 5:
                mid -= remain
            elif remain:
                mid += 5 - remain
            num = db[mid]
            if target < num:
                right = mid - 5
            elif target > num:
                left = mid + 5
            else:
                break
        if num != target:
            continue
        off = un("<I", db, mid + 1)[0]
        ln = db[off]
        try:
            rec = db[off + 1:off + 1 + ln].decode("utf-8")
        except Exception:
            continue
        parts = rec.split("|")
        if len(parts) < 5:
            continue
        isp = ISP_MAP.get(parts[4])
        if not isp:
            continue
        seg = "%07d" % (1300000 + k)
        prov = per.setdefault(parts[0], {})
        city = prov.setdefault(parts[1], {})
        segs = city.setdefault(isp, [])
        if len(segs) < PHONE_LIMIT and seg not in segs:
            segs.append(seg)
    total = sum(len(v) for p in per.values() for c in p.values() for v in c.values())
    if not per or not total:
        raise UpdateError("手机号段库解析为空")
    return {"meta": {"updated": date.today().isoformat(),
                     "source": "ALI1416/phone2region",
                     "source_label": "GitHub 开源库 ALI1416/phone2region（辅助源）",
                     "official": False, "tier": TIER_AUX_FILL, "segments": total},
            "data": per}


# =============================================================================
# 三、落盘与校验（Web 版新增）
# =============================================================================

def _write_json(name, obj):
    """原子写入用户数据目录：先写 .tmp 再 os.replace，避免半截文件"""
    os.makedirs(idgen.USER_DATA_DIR, exist_ok=True)
    target = os.path.join(idgen.USER_DATA_DIR, name)
    tmp = target + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, target)
    return target


def _drop_user_copy(name):
    """删除用户目录副本，回落随包内置数据"""
    p = os.path.join(idgen.USER_DATA_DIR, name)
    try:
        if os.path.isfile(p):
            os.remove(p)
            return True
    except Exception:
        pass
    return False


def _verify(name):
    """写盘后重载校验：返回 (是否通过, 说明)"""
    idgen.reload_all()
    if name == "pca-code.json":
        n = len(idgen.ALL_DISTRICT_CODES)
        return (n > 2000, "地址码 %d 个" % n)
    if name == "banks.json":
        n = len(idgen.BANKS)
        return (n > 20, "银行 %d 家" % n)
    if name == "phonearea.json":
        n = sum(len(s) for p in idgen.PHONE_DATA.values()
                for c in p.values() for s in c.values())
        return (n > 1000, "号段 %d 条" % n)
    n = len(idgen.NATIONS)
    return (n >= 50, "民族 %d 项" % n)


# =============================================================================
# 四、更新主流程（源自 V3.2.5 §5.6 do_update）
# =============================================================================

_LOCK = threading.Lock()
_STATE = {"running": False, "started": "", "finished": "", "step": "",
          "done": [], "failed": [], "log": []}


def status():
    with _LOCK:
        return {"running": _STATE["running"],
                "started": _STATE["started"],
                "finished": _STATE["finished"],
                "step": _STATE["step"],
                "done": list(_STATE["done"]),
                "failed": list(_STATE["failed"]),
                "log": list(_STATE["log"])[-40:],
                "data_status": idgen.data_status()}


def _set(**kw):
    with _LOCK:
        _STATE.update(kw)


def _log(msg):
    with _LOCK:
        _STATE["log"].append("%s %s" % (time.strftime("%H:%M:%S"), msg))
        _STATE["step"] = msg


def _save(name, obj, label):
    """写盘 + 校验 + 失败回滚，返回 (ok, 说明)"""
    _write_json(name, obj)
    ok, note = _verify(name)
    if ok:
        return True, note
    _drop_user_copy(name)
    idgen.reload_all()
    return False, "校验未通过（%s），已回滚内置数据" % note


def run_update(force=False):
    """执行四类数据联网更新，返回 (done, failed, log)"""
    with _LOCK:
        if _STATE["running"]:
            return [], ["已有更新任务在执行"], []
        _STATE.update({"running": True, "done": [], "failed": [], "log": [],
                       "step": "准备中", "finished": "",
                       "started": time.strftime("%Y-%m-%d %H:%M:%S")})

    done, failed = [], []
    try:
        if not idgen.NET_UPDATE_ENABLED:
            return [], ["联网更新已被禁用"], []
        if not force and not net_available():
            _log("网络不可达，继续使用内置数据")
            return [], ["网络不可达（已回落内置数据）"], status()["log"]

        # 1) 行政区划：民政部官网（官方来源）
        _log("正在下载民政部行政区划代码…")
        try:
            raw = _http_get(MCA_URL, 240)
            html = None
            for enc in ("utf-8", "gb18030", "gbk"):
                try:
                    html = raw.decode(enc)
                    break
                except Exception:
                    continue
            if html is None:
                raise UpdateError("页面编码无法识别")
            pca = build_pca_from_mca(html)
            ok, note = _save("pca-code.json", pca, "地区")
            if ok:
                done.append("地区（官方）· " + note)
            else:
                failed.append("地区：" + note)
        except Exception as e:
            failed.append("地区：%s" % e)
        _set(done=done, failed=failed)

        # 2) 银行卡 BIN：第三方开源库
        _log("正在下载银行卡 BIN 数据（辅助源）…")
        try:
            bin_csv = _gh_get(BANKS_BIN_PATH).decode("utf-8", "ignore")
            name_csv = _gh_get(BANKS_NAME_PATH).decode("utf-8", "ignore")
            banks = build_banks(bin_csv, name_csv)
            if not banks.get("banks"):
                raise UpdateError("银行数据为空")
            ok, note = _save("banks.json", banks, "银行")
            if ok:
                done.append("银行（辅助）· " + note)
            else:
                failed.append("银行：" + note)
        except Exception as e:
            failed.append("银行：%s" % e)
        _set(done=done, failed=failed)

        # 3) 手机号段：优先二进制库，失败退回文本库
        _log("正在下载手机号段数据（辅助源）…")
        try:
            try:
                phone = build_phone_zdb(_gh_get(PHONE_ZDB_PATH))
            except Exception:
                phone = build_phone(_gh_get(PHONE_TXT_PATH).decode("utf-8", "ignore"))
            if not phone.get("data"):
                raise UpdateError("号段数据为空")
            ok, note = _save("phonearea.json", phone, "手机号段")
            if ok:
                done.append("手机号段（辅助补充）· " + note)
            else:
                failed.append("手机号段：" + note)
        except Exception as e:
            failed.append("手机号段：%s" % e)
        _set(done=done, failed=failed)

        # 4) 民族：国标代码表（多源依次尝试）
        _log("正在下载民族代码表（官方标准 + 辅助转载）…")
        try:
            nations, last = None, None
            for _path in NATION_GH_PATHS:
                try:
                    nations = build_nations(_gh_get(_path))
                    break
                except Exception as e:
                    last = e
            if not nations:
                raise last or UpdateError("数据源不可用")
            ok, note = _save("nations.json", nations, "民族")
            if ok:
                done.append("民族（官方+辅助）· " + note)
            else:
                failed.append("民族：" + note)
        except Exception as e:
            failed.append("民族：%s" % e)

        _log("更新完成：成功 %d 项，失败 %d 项" % (len(done), len(failed)))
        return done, failed, status()["log"]
    finally:
        _set(running=False, done=done, failed=failed,
             finished=time.strftime("%Y-%m-%d %H:%M:%S"))


def start_async(force=False):
    """后台线程执行更新，立即返回是否已启动（供前端非阻塞轮询）"""
    with _LOCK:
        if _STATE["running"]:
            return False
    t = threading.Thread(target=run_update, kwargs={"force": force}, daemon=True)
    t.start()
    return True


def reset_data():
    """清除全部联网更新副本，整体回落随包内置数据"""
    removed = []
    for name in idgen.DATA_FILES:
        if _drop_user_copy(name):
            removed.append(name)
    idgen.reload_all()
    return removed


# =============================================================================
# 五、软件版本检查（源自 V3.2.5 §5.2 fetch_latest_release，Web 版只做提示）
# =============================================================================

def _ver_tuple(text):
    """把 '3.2.5' 解析为可比较的整数元组"""
    out = []
    for part in str(text or "").strip().lstrip("vV").split("."):
        num = ""
        for ch in part:
            if ch.isdigit():
                num += ch
            else:
                break
        out.append(int(num) if num else 0)
    while len(out) < 3:
        out.append(0)
    return tuple(out[:4])


def _rel_version(rel):
    """从 Release 记录解析本应用的包版本号；非本应用的 tag 返回 None"""
    tag = str(rel.get("tag_name") or "").strip()
    m = idgen.RELEASE_TAG_RE.match(tag)
    return m.group(1) if m else None


def check_release(timeout=20):
    """查询 FnDepot 自己的 Releases，与本机 FPK 包版本比较

    fnOS 版的升级走应用包（FPK），所以比较对象是包版本 PKG_VERSION，
    与算法内核版本 APP_VERSION 无关；只回报「是否有更新 + 发布页链接」，
    由用户到 FnDepot / 应用中心升级。
    """
    last = None
    for tpl in idgen.API_MIRRORS:
        url = tpl % idgen.RELEASE_API
        try:
            raw = _http_get(url, timeout)
            data = json.loads(raw.decode("utf-8", "ignore"))
            if isinstance(data, dict):
                data = [data]
            best = None
            for rel in data or []:
                if not isinstance(rel, dict) or rel.get("draft"):
                    continue
                ver = _rel_version(rel)
                if not ver:
                    continue
                if best is None or _ver_tuple(ver) > _ver_tuple(best[0]):
                    best = (ver, rel)
            if best is None:
                raise UpdateError("未找到本应用的应用包发布记录")
            ver, rel = best
            tag = str(rel.get("tag_name") or ("v" + ver)).strip()
            return {"ok": True,
                    "tag": tag,
                    "version": ver,
                    "current": idgen.PKG_VERSION,
                    "kernel": idgen.APP_VERSION,
                    "pkg_version": idgen.PKG_VERSION,
                    "is_newer": _ver_tuple(ver) > _ver_tuple(idgen.PKG_VERSION),
                    "prerelease": bool(rel.get("prerelease")),
                    "name": rel.get("name") or tag,
                    "notes": (rel.get("body") or "")[:4000],
                    "published": rel.get("published_at") or "",
                    "page": rel.get("html_url") or idgen.RELEASE_PAGE,
                    "repo": idgen.REPO_URL}
        except Exception as e:
            last = e
    return {"ok": False,
            "error": "版本信息获取失败（%s）" % (last or "数据源不可达"),
            "current": idgen.PKG_VERSION,
            "pkg_version": idgen.PKG_VERSION,
            "kernel": idgen.APP_VERSION,
            "page": idgen.RELEASE_PAGE,
            "repo": idgen.REPO_URL}
