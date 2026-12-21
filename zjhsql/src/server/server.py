# -*- coding: utf-8 -*-
"""
证件号生成器 · fnOS 版后端
仅使用 Python 标准库，无第三方依赖。
监听方式：优先 Unix socket（SOCKET_PATH，飞牛统一网关），否则 TCP 默认绑定
0.0.0.0（PORT，BIND_HOST 可显式覆盖），对局域网提供页面访问，端口不对公网放行。
写操作（数据更新 / 数据恢复）由「会话 Cookie + 令牌头双重校验 + 同源校验 +
写频率限制 + 审计日志」保护，并新增「仅允许内网来源」限制。
"""
import hmac
import ipaddress
import json
import os
import secrets
import socket
import socketserver
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import idgen

try:
    import pylib                        # Pillow 探测：系统优先，其次包内 vendor 副本
except Exception as _e:                  # noqa: BLE001
    pylib = None
    _PIL_STATE = {"ok": False, "source": "none", "detail": str(_e)}
else:
    _PIL_STATE = pylib.ensure_pillow()

try:
    import datasync                      # 联网更新（移植自桌面版 do_update）
except Exception as _e:                  # 缺依赖时不影响主功能
    datasync = None
    _DATA_ERR = str(_e)
else:
    _DATA_ERR = ""

try:
    import photosvc                     # 证件照（移植自 idphoto 子包）
except Exception as _e:
    photosvc = None
    _PHOTO_ERR = str(_e)
else:
    _PHOTO_ERR = ""

BASE = os.path.dirname(os.path.abspath(__file__))
WWW = os.path.join(BASE, "www")
if not os.path.isdir(WWW):
    WWW = os.path.join(os.path.dirname(BASE), "www")

PORT = 23180
for _k in ("PORT", "TRIM_SERVICE_PORT", "SERVICE_PORT"):
    if os.environ.get(_k):
        try:
            PORT = int(os.environ[_k])
            break
        except ValueError:
            pass
SOCKET_PATH = os.environ.get("SOCKET_PATH") or ""
PREFIX = (os.environ.get("GATEWAY_PREFIX") or "").rstrip("/")

# TCP 模式默认绑定 0.0.0.0：fnOS 桌面 iframe（ui/config 声明 port 23180）与浏览器
# 直连 http://<NAS_IP>:PORT 都需要监听非回环地址才能访问。端口不对公网放行，
# 由路由器/防火墙与内网来源白名单限制可达范围；可用 BIND_HOST 显式覆盖监听地址。
# 写操作不依赖网络位置做鉴权，仍受「会话 Cookie + 令牌头」双重校验、同源校验、
# 写频率限制与审计日志保护，并额外要求来源地址为内网（回环 / 私有 / 链路本地）。
HOST = (os.environ.get("BIND_HOST") or "0.0.0.0").strip() or "0.0.0.0"

# 写接口来源白名单：仅允许内网与回环地址发起数据更新 / 数据恢复
_INTERNAL_NETS_V4 = tuple(ipaddress.ip_network(n) for n in (
    "127.0.0.0/8",                            # IPv4 回环
    "10.0.0.0/8",                             # 私有网段 10/8
    "172.16.0.0/12",                          # 私有网段 172.16/12
    "192.168.0.0/16",                         # 私有网段 192.168/16
    "169.254.0.0/16",                         # IPv4 链路本地
))
_INTERNAL_NETS_V6 = tuple(ipaddress.ip_network(n) for n in (
    "::1/128",                                # IPv6 回环
    "fc00::/7",                               # IPv6 唯一本地地址
    "fe80::/10",                              # IPv6 链路本地
))


def _is_internal_ip(ip):
    """判断请求来源是否为内网 / 回环地址。

    IPv4-mapped IPv6（::ffff:192.168.1.10）先归一化为 IPv4 再判断；
    地址解析失败（空值、非法字面量）一律视为非内网。
    """
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return False
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped is not None:
        addr = mapped
    nets = _INTERNAL_NETS_V4 if addr.version == 4 else _INTERNAL_NETS_V6
    return any(addr in net for net in nets)

# ---------- 数据管理接口的身份验证与权限检查 ----------
# 数据更新 / 数据恢复属于写操作，会覆盖或删除 $TRIM_PKGVAR/data 下的持久数据，
# 因此必须校验调用方身份：
#   1) 来源同源校验：Origin/Referer 的主机必须与本次请求的 Host 一致，
#      阻止跨站伪造请求（CSRF）直接触发写操作；
#   2) 会话令牌：GET /api/session 下发一次性会话（HttpOnly Cookie）+ 与
#      会话绑定的令牌，写操作必须在请求头 X-ZJS-Token 中回传该令牌，
#      双提交（Cookie + Header）保证令牌不是被跨站读取的；
#   3) 频率限制：同一会话两次写操作之间至少间隔 WRITE_MIN_INTERVAL 秒，
#      写操作全部写审计日志（sys.stdout / fnOS 应用日志）。
COOKIE_NAME = "zjs_sid"
SESSION_TTL = 1800               # 会话与令牌有效期（秒），写操作会滑动续期
WRITE_MIN_INTERVAL = 2.0         # 同一会话两次写操作的最小间隔（秒）
MAX_BODY = 16 * 1024 * 1024      # 证件照上传头像上限（base64 后约 10MB）

SESSIONS = {}                    # sid -> {"token": str, "exp": float, "last": float}
SESSIONS_LOCK = threading.Lock()


def _sweep_sessions(now=None):
    """清理过期会话；持锁调用"""
    now = time.time() if now is None else now
    for sid in [k for k, v in SESSIONS.items() if v["exp"] < now]:
        SESSIONS.pop(sid, None)


def new_session():
    """建立会话，返回 (sid, token)"""
    sid = secrets.token_urlsafe(24)
    token = secrets.token_urlsafe(32)
    with SESSIONS_LOCK:
        now = time.time()
        _sweep_sessions(now)
        SESSIONS[sid] = {"token": token, "exp": now + SESSION_TTL, "last": 0.0}
    return sid, token

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".ico": "image/x-icon",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}

_DISTRICTS_CACHE = None
_META_CACHE = None
_DISTRICTS_STAMP = None
_META_STAMP = None


def _data_stamp():
    """四份数据文件的 mtime 组合，用于判断联网更新后缓存是否失效"""
    stamp = []
    for name in idgen.DATA_FILES:
        try:
            stamp.append(int(os.path.getmtime(idgen.data_path(name))))
        except OSError:
            stamp.append(0)
    return tuple(stamp)


def districts_json():
    global _DISTRICTS_CACHE, _DISTRICTS_STAMP
    stamp = _data_stamp()
    if _DISTRICTS_CACHE is None or stamp != _DISTRICTS_STAMP:
        _DISTRICTS_CACHE = json.dumps(
            {"provinces": idgen.districts_payload()},
            ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        _DISTRICTS_STAMP = stamp
    return _DISTRICTS_CACHE


def meta_json():
    """银行清单、卡类型、手机号段地区、民族与版本/数据状态信息"""
    global _META_CACHE, _META_STAMP
    stamp = _data_stamp()
    if _META_CACHE is None or stamp != _META_STAMP:
        _META_CACHE = json.dumps(
            idgen.meta_payload(),
            ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        _META_STAMP = stamp
    return _META_CACHE


class Handler(BaseHTTPRequestHandler):
    server_version = "ZJHSQL/3.2.5"

    def log_message(self, fmt, *args):
        sys.stdout.write("%s - %s\n" % (self.address_string(), fmt % args))
        sys.stdout.flush()

    # ---------- 工具 ----------
    def _strip_prefix(self, path):
        path = urllib.parse.unquote(path.split("?", 1)[0])
        if PREFIX and path.startswith(PREFIX):
            path = path[len(PREFIX):] or "/"
        if not path.startswith("/"):
            path = "/" + path
        return path

    def _send(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   MIME[".json"])

    def _static(self, path):
        if path in ("/", ""):
            path = "/index.html"
        rel = path.lstrip("/")
        target = os.path.normpath(os.path.join(WWW, rel))
        if not target.startswith(os.path.normpath(WWW)) or not os.path.isfile(target):
            self._send(404, "Not Found".encode("utf-8"), "text/plain; charset=utf-8")
            return
        ext = os.path.splitext(target)[1].lower()
        with open(target, "rb") as f:
            body = f.read()
        self._send(200, body, MIME.get(ext, "application/octet-stream"))

    # ---------- 身份验证与权限检查 ----------
    def _cookies(self):
        jar = {}
        for part in (self.headers.get("Cookie") or "").split(";"):
            if "=" in part:
                key, val = part.split("=", 1)
                jar[key.strip()] = val.strip()
        return jar

    @staticmethod
    def _pure_host(value):
        """取出 URL / Host 头中的主机名部分（去 scheme、端口、路径）"""
        value = (value or "").strip().lower()
        if "//" in value or value.startswith("/"):
            try:
                value = urllib.parse.urlsplit(value).netloc or ""
            except Exception:                      # noqa: BLE001
                return ""
        if value.startswith("["):                  # IPv6 字面量
            return value.split("]")[0] + "]"
        return value.split(":")[0]

    def _same_origin(self):
        """来源同源校验：Origin（优先）/ Referer 的主机必须与本次请求的 Host 一致。

        网关可能透传原始 Host，也可能改写为内部地址，故 Host 与 X-Forwarded-Host
        都接受；只比较主机名，不比较 scheme 与端口（网关常见 http→https 改写）。
        """
        src = (self.headers.get("Origin") or self.headers.get("Referer")
               or "").strip()
        if not src:
            return False
        src_host = self._pure_host(src)
        if not src_host:
            return False
        candidates = set()
        for head in ("X-Forwarded-Host", "Host"):
            host = self._pure_host(self.headers.get(head) or "")
            if host:
                candidates.add(host)
        return src_host in candidates

    def _deny_write(self, action, reason, code):
        sys.stdout.write("audit: deny write %s from %s (%s)\n"
                         % (action, self.address_string(), reason))
        sys.stdout.flush()
        self._json({"ok": False, "error": reason}, code)

    def _guard_write(self, action):
        """数据管理类（更新 / 恢复）接口的身份验证与权限检查。

        依次校验：内网来源 → 来源同源 → 会话有效 → 令牌匹配（双提交）→ 频率限制。
        通过返回 True 并刷新会话有效期，否则已回错误响应并返回 False。
        """
        client_ip = self.client_address[0] if self.client_address else ""
        if not _is_internal_ip(client_ip):
            self._deny_write(action,
                             "来源校验失败：仅允许内网地址发起写操作", 403)
            return False

        if not self._same_origin():
            self._deny_write(action,
                             "来源校验失败：仅允许从应用页面内部发起的写操作", 403)
            return False

        sid = self._cookies().get(COOKIE_NAME, "")
        token = (self.headers.get("X-ZJS-Token") or "").strip()
        now = time.time()
        deny = None
        with SESSIONS_LOCK:
            sess = SESSIONS.get(sid) if sid else None
            if not sess or sess["exp"] < now:
                deny = ("身份校验失败：会话无效或已过期，请刷新页面后重试", 401)
            elif not token or not hmac.compare_digest(sess["token"], token):
                deny = ("身份校验失败：请求令牌无效", 401)
            elif now - sess["last"] < WRITE_MIN_INTERVAL:
                deny = ("操作过于频繁，请稍后重试", 429)
            else:
                sess["last"] = now
                sess["exp"] = now + SESSION_TTL
        if deny:
            self._deny_write(action, deny[0], deny[1])
            return False
        sys.stdout.write("audit: allow write %s from %s\n"
                         % (action, self.address_string()))
        sys.stdout.flush()
        return True

    def _issue_session(self):
        """建立（或续期）浏览器会话：HttpOnly Cookie 存放会话号，
        响应体返回与该会话绑定的写操作令牌。"""
        sid = self._cookies().get(COOKIE_NAME, "")
        token = ""
        now = time.time()
        with SESSIONS_LOCK:
            sess = SESSIONS.get(sid) if sid else None
            if sess and sess["exp"] >= now:
                sess["exp"] = now + SESSION_TTL
                token = sess["token"]
        if not token:
            sid, token = new_session()
        cookie = ("%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d"
                  % (COOKIE_NAME, sid, SESSION_TTL))
        body = json.dumps({"ok": True, "token": token, "ttl": SESSION_TTL},
                          ensure_ascii=False).encode("utf-8")
        self._send(200, body, MIME[".json"], {"Set-Cookie": cookie})

    # ---------- 路由 ----------
    def do_GET(self):
        path = self._strip_prefix(self.path)
        if path == "/api/session":
            self._issue_session()
            return
        if path == "/api/districts":
            self._send(200, districts_json(), MIME[".json"])
            return
        if path == "/api/meta":
            self._send(200, meta_json(), MIME[".json"])
            return
        if path == "/api/health":
            self._json({"ok": True, "version": idgen.APP_VERSION,
                        "pkg_version": idgen.PKG_VERSION,
                        "photo": photosvc is not None,
                        "photo_source": _PIL_STATE.get("source"),
                        "net_update": datasync is not None})
            return
        if path == "/api/photo/status":
            # 证件照自检：字体与模板是否齐备（缺字体时上游会降级默认字体）
            if photosvc is None:
                self._json({"ok": False, "error": "证件照模块不可用：%s" % _PHOTO_ERR,
                            "pillow": _PIL_STATE}, 200)
                return
            try:
                st = photosvc.status()
                st["pillow_state"] = _PIL_STATE
                self._json({"ok": True, **st})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return
        if path == "/api/data/status":
            self._json({"ok": True, "data_status": idgen.data_status(),
                        "offline_note": idgen.OFFLINE_NOTE,
                        "net_update_enabled": idgen.NET_UPDATE_ENABLED,
                        "net_available": (datasync.net_available() if datasync else False)})
            return
        if path == "/api/update/status":
            if datasync is None:
                self._json({"ok": False, "error": "联网更新模块不可用：%s" % _DATA_ERR}, 200)
                return
            self._json({"ok": True, **datasync.status()})
            return
        if path == "/api/app/latest":
            if datasync is None:
                self._json({"ok": False, "error": "版本检查不可用：%s" % _DATA_ERR,
                            "page": idgen.RELEASE_PAGE}, 200)
                return
            try:
                self._json(datasync.check_release())
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return
        self._static(path)

    def _read_json(self):
        """读取 JSON 请求体；非法时返回 None"""
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return "toobig"
            raw = self.rfile.read(length) if length else b"{}"
            obj = json.loads(raw.decode("utf-8") or "{}")
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return None

    def do_POST(self):
        path = self._strip_prefix(self.path)

        if path == "/api/generate":
            self._api_generate()
            return
        if path == "/api/photo":
            self._api_photo()
            return
        if path == "/api/update":
            if not self._guard_write("update"):
                return
            if datasync is None:
                self._json({"ok": False, "error": "联网更新模块不可用：%s" % _DATA_ERR}, 200)
                return
            data = self._read_json()
            force = isinstance(data, dict) and bool(data.get("force"))
            started = datasync.start_async(force=force)
            self._json({"ok": True, "started": started,
                        "running": datasync.status()["running"],
                        "message": "已开始更新" if started else "已有更新任务在执行"})
            return
        if path == "/api/update/sync":
            if not self._guard_write("update-sync"):
                return
            if datasync is None:
                self._json({"ok": False, "error": "联网更新模块不可用：%s" % _DATA_ERR}, 200)
                return
            data = self._read_json()
            force = isinstance(data, dict) and bool(data.get("force"))
            done, failed, log = datasync.run_update(force=force)
            self._json({"ok": True, "done": done, "failed": failed, "log": log,
                        "data_status": idgen.data_status()})
            return
        if path == "/api/data/reset":
            if not self._guard_write("data-reset"):
                return
            if datasync is None:
                self._json({"ok": False, "error": "联网更新模块不可用：%s" % _DATA_ERR}, 200)
                return
            if datasync.status().get("running"):
                self._json({"ok": False,
                            "error": "正在联网更新，请更新完成后再恢复内置数据"}, 200)
                return
            removed = datasync.reset_data()
            self._json({"ok": True, "removed": removed,
                        "data_status": idgen.data_status()})
            return
        self._json({"ok": False, "error": "not found"}, 404)

    def _api_photo(self):
        if photosvc is None:
            self._json({"ok": False, "error": "证件照模块不可用：%s" % _PHOTO_ERR}, 200)
            return
        data = self._read_json()
        if data == "toobig":
            self._json({"ok": False, "error": "头像图片过大（上限 8MB）"}, 413)
            return
        if data is None:
            self._json({"ok": False, "error": "请求体不是合法 JSON"}, 400)
            return
        try:
            images, info = photosvc.render(data)
        except ValueError as e:
            self._json({"ok": False, "error": str(e)}, 400)
            return
        except Exception as e:
            self._json({"ok": False, "error": "证件照生成失败：%s" % e}, 500)
            return
        self._json({"ok": True, "images": images, "info": info})

    def _api_generate(self):
        data = self._read_json()
        if data == "toobig":
            self._json({"ok": False, "error": "请求体过大"}, 413)
            return
        if data is None:
            self._json({"ok": False, "error": "请求体不是合法 JSON"}, 400)
            return

        kind = str(data.get("type") or "").strip()
        count = data.get("count", 1)
        # org 的 format 参数：dash(带横线，默认) / plain(不带横线)
        org_format = str(data.get("format") or "dash")
        # 兼容早期只传 area(6 位) 的调用：拆成省/市/区三级代码
        area = str(data.get("area") or "").strip()
        prov = str(data.get("prov") or "").strip()
        city = str(data.get("city") or "").strip()
        dist = str(data.get("dist") or "").strip()
        if area and not (prov or city or dist):
            if len(area) == 6 and area.isdigit():
                dist = area
            elif len(area) == 4 and area.isdigit():
                city = area
            elif len(area) == 2 and area.isdigit():
                prov = area
        codes, err = idgen.generate(kind, count=count,
                                    prov=prov, city=city, dist=dist,
                                    birthday=str(data.get("birthday") or ""),
                                    sex=str(data.get("sex") or "随机"),
                                    org_format=org_format,
                                    bank=str(data.get("bank") or ""),
                                    card_type=str(data.get("card_type") or ""),
                                    phone_prov=str(data.get("phone_prov") or ""),
                                    phone_city=str(data.get("phone_city") or ""),
                                    isp=str(data.get("isp") or ""))
        if err:
            self._json({"ok": False, "error": err}, 400)
            return
        self._json({"ok": True, "codes": codes})


class ThreadedTCP(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_unix_server(path):
    """兼容 Python 3.8~3.13：Unix 域套接字服务端按需动态构造。"""
    base = getattr(socketserver, "UnixStreamServer", None)
    if base is None:
        raise RuntimeError("当前平台的 socketserver 不支持 Unix 域套接字")

    class _UnixServer(socketserver.ThreadingMixIn, base):
        daemon_threads = True

        def get_request(self):
            request, _ = self.socket.accept()
            return request, ("unix", 0)

    return _UnixServer(path, Handler)


def main():
    if SOCKET_PATH:
        try:
            if os.path.exists(SOCKET_PATH):
                os.remove(SOCKET_PATH)
        except OSError:
            pass
        srv = make_unix_server(SOCKET_PATH)
        try:
            os.chmod(SOCKET_PATH, 0o666)
        except OSError:
            pass
        sys.stdout.write("listening on unix socket %s\n" % SOCKET_PATH)
    else:
        srv = ThreadedTCP((HOST, PORT), Handler)
        if HOST not in ("127.0.0.1", "localhost", "::1"):
            sys.stdout.write("listening on %s:%d (tcp)，对局域网开放；"
                             "写接口已启用内网来源限制与会话鉴权\n" % (HOST, PORT))
        else:
            sys.stdout.write("listening on %s:%d (tcp)\n" % (HOST, PORT))
    sys.stdout.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if SOCKET_PATH and os.path.exists(SOCKET_PATH):
            try:
                os.remove(SOCKET_PATH)
            except OSError:
                pass


if __name__ == "__main__":
    main()
