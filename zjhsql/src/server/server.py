# -*- coding: utf-8 -*-
"""
证件号生成器 · fnOS 版后端
仅使用 Python 标准库，无第三方依赖。
监听方式：Unix socket（SOCKET_PATH，飞牛统一网关）与 TCP（PORT，BIND_HOST 可显式
覆盖）可同时开启；TCP 默认绑定 0.0.0.0 供局域网直连，端口不对公网放行。

数据更新 / 数据恢复属于写操作，会改写 $TRIM_PKGVAR/data 下的持久字典，访问鉴权三层：
  1) 真实用户身份绑定：唯一可信身份来源是飞牛统一网关注入的登录态
     （X-Trim-Userid / X-Trim-Username / X-Trim-Isadmin）。身份头只在连接来自
     Unix 域套接字（即网关）时被信任，TCP 直连客户端伪造的同名头一律无效。
     会话（zjs_sid Cookie 与写令牌）只发给已通过飞牛登录态校验的请求；未登录
     访问者调用 GET /api/session 拿不到会话与令牌，进不了写接口的鉴权链路。
  2) 权限检查：写操作要求飞牛管理员身份（X-Trim-Isadmin=true）；普通飞牛用户
     与未登录访问者只允许只读的号码生成与证件照功能。
     直连端口（不经网关）默认完全禁止写操作；仅在显式设置环境变量
     ZJH_ALLOW_LOCAL_ADMIN=1 时，才允许用本机管理员口令（安装时随机生成，
     保存在 $TRIM_PKGVAR/admin.token，同时写入应用日志）登录换取管理员会话，
     供无网关环境调试与应急使用。
  3) 另叠加「同源校验（CSRF）+ 会话 Cookie 与令牌双提交 + 写频率限制 + 审计日志」。
  4) 只读生成接口（POST /api/generate、POST /api/photo）是纯 CPU 计算，另叠加按
     调用方的令牌桶限流，避免被脚本连续请求占满算力；该限流与写操作的
     WRITE_MIN_INTERVAL 最小间隔策略相互独立，互不影响。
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

def _inject_base(body):
    """给 HTML 注入 window.ZJS_BASE：页面挂在网关前缀下时，前端据此拼出 API 地址"""
    try:
        txt = body.decode("utf-8")
        tag = "<script>window.ZJS_BASE=%s;</script>" % json.dumps((PREFIX or "") + "/")
        if "<head>" in txt:
            txt = txt.replace("<head>", "<head>" + tag, 1)
        elif "<HEAD>" in txt:
            txt = txt.replace("<HEAD>", "<HEAD>" + tag, 1)
        else:
            txt = tag + txt
        return txt.encode("utf-8")
    except Exception:                              # noqa: BLE001
        return body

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


# ---------- 只读生成接口的令牌桶限流 ----------
# POST /api/generate 与 POST /api/photo 只读、不需要登录，但是纯 CPU 计算；
# 端口 23180 在局域网内可直连，被脚本连续请求时会占满 NAS 算力。这里按调用方
# （网关转发时用飞牛用户 id，直连时用来源 IP）做令牌桶限流：
#   · 默认每分钟 READ_RATE_PER_MIN 次、突发上限 READ_BURST 次；
#   · 可用 ZJH_READ_RATE_PER_MIN / ZJH_READ_BURST 覆盖，便于压测与特殊部署；
#   · 与写接口的最小间隔（WRITE_MIN_INTERVAL）完全解耦，不影响数据更新频率。
def _env_positive_int(name, default):
    try:
        value = int(os.environ.get(name) or default)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


READ_RATE_PER_MIN = _env_positive_int("ZJH_READ_RATE_PER_MIN", 60)
READ_BURST = _env_positive_int("ZJH_READ_BURST", READ_RATE_PER_MIN)
READ_BUCKET_MAX_KEYS = 2048      # 桶表上限，超过后清理长期空闲的来源，避免内存增长
_READ_BUCKETS = {}               # key -> [剩余令牌, 最近一次补充时间]
_READ_BUCKETS_LOCK = threading.Lock()


def take_read_token(key):
    """按调用方取一个只读接口令牌，返回 (是否放行, 建议重试秒数)。"""
    rate = READ_RATE_PER_MIN / 60.0
    key = (key or "").strip() or "-"
    now = time.time()
    with _READ_BUCKETS_LOCK:
        bucket = _READ_BUCKETS.get(key)
        if bucket is None:
            if len(_READ_BUCKETS) >= READ_BUCKET_MAX_KEYS:
                for old, val in list(_READ_BUCKETS.items()):
                    if now - val[1] >= 600:
                        _READ_BUCKETS.pop(old, None)
            bucket = [float(READ_BURST), now]
            _READ_BUCKETS[key] = bucket
        else:
            bucket[0] = min(float(READ_BURST), bucket[0] + (now - bucket[1]) * rate)
            bucket[1] = now
        if bucket[0] >= 1.0:
            bucket[0] -= 1.0
            return True, 0
        wait = (1.0 - bucket[0]) / rate
        return False, max(1, int(wait) + (0 if wait == int(wait) else 1))

# ---------- 数据管理接口的身份验证与权限检查 ----------
# 数据更新 / 数据恢复属于写操作，会覆盖或删除 $TRIM_PKGVAR/data 下的持久数据，
# 因此必须校验调用方身份与权限：
#   1) 真实身份来源：只采信飞牛统一网关注入的登录态身份头；会话与写令牌只下发给
#      已通过飞牛登录态校验的请求，未登录访问者无法获得会话（不满足审核要求的
#      “会话不得由未登录访问者获取”）；
#   2) 权限：写操作要求飞牛管理员身份；普通用户与未登录访问者只能只读使用；
#   3) 来源同源校验：Origin/Referer 的主机必须与本次请求的 Host 一致，
#      阻止跨站伪造请求（CSRF）直接触发写操作；
#   4) 会话令牌：会话 Cookie（HttpOnly）+ 与会话绑定的令牌双提交，写操作必须
#      在请求头 X-ZJS-Token 中回传该令牌；
#   5) 频率限制：同一会话两次写操作之间至少间隔 WRITE_MIN_INTERVAL 秒，
#      写操作全部写审计日志（sys.stdout / fnOS 应用日志）。
COOKIE_NAME = "zjs_sid"
SESSION_TTL = 1800               # 会话与令牌有效期（秒），写操作会滑动续期
WRITE_MIN_INTERVAL = 2.0         # 同一会话两次写操作的最小间隔（秒）
MAX_BODY = 16 * 1024 * 1024      # 证件照上传头像上限（base64 后约 10MB）
LOGIN_MAX_FAIL = 5               # 管理员口令连续失败次数上限
LOGIN_LOCK_SECONDS = 60          # 达到失败上限后的冷却时间（秒）

# 飞牛统一网关注入的可信身份头：仅在 Unix 域套接字连接上采信
TRIM_UID_HEADER = "X-Trim-Userid"
TRIM_USER_HEADER = "X-Trim-Username"
TRIM_ADMIN_HEADER = "X-Trim-Isadmin"
ADMIN_TOKEN_FILENAME = "admin.token"
# 本机管理员口令登录：默认关闭。直连端口（不经飞牛网关）默认禁止一切写操作，
# 仅当部署方显式设置 ZJH_ALLOW_LOCAL_ADMIN=1 时才启用口令登录，用于无网关环境
# 调试与应急；正式环境的写权限始终由飞牛账号身份驱动。
LOCAL_ADMIN_ENABLED = (os.environ.get("ZJH_ALLOW_LOCAL_ADMIN") or "").strip().lower() \
    in ("1", "true", "yes", "on")
# 部分平台 / Python 构建没有 AF_UNIX，取不到时统一网关身份一律不采信
AF_UNIX = getattr(socket, "AF_UNIX", None)

SESSIONS = {}                    # sid -> {"token","exp","last","uid","username","is_admin","mode"}
SESSIONS_LOCK = threading.Lock()

# 管理员口令（直连端口使用）：环境变量优先，其次 $TRIM_PKGVAR/admin.token
_ADMIN_TOKEN = {"value": "", "path": "", "loaded": False}
_LOGIN_FAILS = {"count": 0, "until": 0.0}
_LOGIN_LOCK = threading.Lock()


def _admin_token_path():
    """管理员口令文件路径：优先 fnOS 数据目录，其次数据副本目录，最后脚本目录"""
    var = (os.environ.get("TRIM_PKGVAR") or "").strip()
    if var:
        return os.path.join(var, ADMIN_TOKEN_FILENAME)
    data_dir = (os.environ.get("ZJH_DATA_DIR") or "").strip()
    if data_dir:
        return os.path.join(os.path.dirname(data_dir), ADMIN_TOKEN_FILENAME)
    return os.path.join(BASE, ADMIN_TOKEN_FILENAME)


def admin_token():
    """读取（首次使用时生成）管理员口令。"""
    env = (os.environ.get("ZJH_ADMIN_TOKEN") or "").strip()
    if env:
        return env
    if _ADMIN_TOKEN["loaded"]:
        return _ADMIN_TOKEN["value"]
    path = _admin_token_path()
    value = ""
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = f.read().strip()
    except OSError:
        value = ""
    if not value:
        value = secrets.token_urlsafe(18)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(value)
                f.write("\n")
        except OSError as e:
            sys.stdout.write("warn: 无法写入管理员口令文件 %s (%s)\n" % (path, e))
            sys.stdout.flush()
        sys.stdout.write("auth: 已生成管理员口令（保存于 %s）：%s\n"
                         "auth: 直连端口模式下，更新 / 恢复数据需在页面输入该口令\n"
                         % (path, value))
        sys.stdout.flush()
    _ADMIN_TOKEN["value"] = value
    _ADMIN_TOKEN["path"] = path
    _ADMIN_TOKEN["loaded"] = True
    return value



def _sweep_sessions(now=None):
    """清理过期会话；持锁调用"""
    now = time.time() if now is None else now
    for sid in [k for k, v in SESSIONS.items() if v["exp"] < now]:
        SESSIONS.pop(sid, None)


def new_session(uid="", username="", is_admin=False, mode="local"):
    """建立会话，返回 (sid, token)。会话内记录已认证身份与角色。"""
    sid = secrets.token_urlsafe(24)
    token = secrets.token_urlsafe(32)
    with SESSIONS_LOCK:
        now = time.time()
        _sweep_sessions(now)
        SESSIONS[sid] = {"token": token, "exp": now + SESSION_TTL, "last": 0.0,
                         "uid": uid, "username": username,
                         "is_admin": bool(is_admin), "mode": mode}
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
        if PREFIX and (path == PREFIX or path.startswith(PREFIX + "/")):
            path = path[len(PREFIX):] or "/"
        if not path.startswith("/"):
            path = "/" + path
        return path

    def _raw_path(self):
        """未剥前缀、未解码的原始请求路径（重定向时保留完整前缀）"""
        raw = (self.path or "/").split("?", 1)[0]
        return raw or "/"

    def _raw_query(self):
        parts = (self.path or "").split("?", 1)
        return ("?" + parts[1]) if len(parts) > 1 and parts[1] else ""

    def _ensure_trailing_slash(self, path):
        """页面入口缺结尾斜杠时 301 补上，保证页面内相对路径与 API 前缀正确。

        例如网关地址 /app/zjhsql 转发到本服务时浏览器地址栏仍是 /app/zjhsql，
        页面内相对请求会落到 /app/api/... 而 404；补斜杠后与 /app/zjhsql/ 一致。
        """
        if path != "/" or not PREFIX:
            return False
        raw = self._raw_path()
        if raw.endswith("/"):
            return False
        self._send(301, "<html><body>Moved</body></html>".encode("utf-8"),
                   "text/html; charset=utf-8",
                   {"Location": raw + "/" + self._raw_query()})
        return True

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

    def _json(self, obj, code=200, extra=None):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   MIME[".json"], extra)

    def _static(self, path):
        if path in ("/", ""):
            path = "/index.html"
        rel = path.lstrip("/")
        target = os.path.normpath(os.path.join(WWW, rel))
        # 下划线 / 点号开头的资源视为调试与隐藏文件，一律不对外提供（_probe.html 等）
        if os.path.basename(target).startswith(("_", ".")):
            self._send(404, "Not Found".encode("utf-8"), "text/plain; charset=utf-8")
            return
        if not target.startswith(os.path.normpath(WWW)) or not os.path.isfile(target):
            self._send(404, "Not Found".encode("utf-8"), "text/plain; charset=utf-8")
            return
        ext = os.path.splitext(target)[1].lower()
        with open(target, "rb") as f:
            body = f.read()
        if ext in (".html", ".htm"):
            body = _inject_base(body)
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

    def _from_gateway(self):
        """请求是否经飞牛统一网关转发（来自 Unix 域套接字连接）。

        TCP 直连的请求即使带 X-Trim-* 头也不予采信，避免客户端伪造身份。
        """
        if AF_UNIX is None:
            return False
        return getattr(self.connection, "family", None) == AF_UNIX

    def _trim_identity(self):
        """解析网关注入的当前登录用户；非网关来源返回 None。"""
        if not self._from_gateway():
            return None
        uid = (self.headers.get(TRIM_UID_HEADER) or "").strip()
        if not uid:
            return None
        return {"uid": uid,
                "username": (self.headers.get(TRIM_USER_HEADER) or "").strip(),
                "is_admin": (self.headers.get(TRIM_ADMIN_HEADER) or "").strip().lower() == "true",
                "mode": "gateway"}

    def _session(self):
        """取当前 Cookie 对应的有效会话；无效返回 None。"""
        sid = self._cookies().get(COOKIE_NAME, "")
        if not sid:
            return None
        now = time.time()
        with SESSIONS_LOCK:
            sess = SESSIONS.get(sid)
            if not sess or sess["exp"] < now:
                return None
            return dict(sess)

    def _auth_state(self):
        """当前请求的鉴权状态：身份来源、真实用户、是否管理员、能否执行写操作。

        未登录访问者（无网关身份头、也无本地管理员会话）一律返回 signed_in=False、
        write_allowed=False；直连端口默认没有身份，因此默认没有任何写权限。
        """
        ident = self._trim_identity()
        sess = self._session()
        if ident:
            is_admin = bool(ident["is_admin"])
            return {"gateway": True, "mode": "gateway",
                    "user": ident["username"] or ident["uid"], "uid": ident["uid"],
                    "is_admin": is_admin, "write_allowed": is_admin,
                    "admin_login_required": not is_admin, "signed_in": True,
                    "local_admin_enabled": False}
        local_admin = bool(LOCAL_ADMIN_ENABLED and sess and sess.get("is_admin")
                           and sess.get("mode") == "local")
        return {"gateway": False, "mode": "local" if local_admin else "anonymous",
                "user": (sess.get("username") or "") if local_admin else "",
                "uid": (sess.get("uid") or "") if local_admin else "",
                "is_admin": local_admin, "write_allowed": local_admin,
                "admin_login_required": not local_admin, "signed_in": local_admin,
                "local_admin_enabled": LOCAL_ADMIN_ENABLED}

    def _deny_write(self, action, reason, code):
        ident = self._trim_identity()
        who = ((ident["username"] or ident["uid"]) if ident else "anonymous")
        sys.stdout.write("audit: deny write %s by %s from %s (%s)\n"
                         % (action, who, self.address_string(), reason))
        sys.stdout.flush()
        self._json({"ok": False, "error": reason}, code)

    def _read_rate_key(self):
        """只读生成接口的限流键：网关转发时按飞牛用户 id，直连时按来源 IP。"""
        ident = self._trim_identity()
        if ident and ident.get("uid"):
            return "uid:" + str(ident["uid"])
        client_ip = self.client_address[0] if self.client_address else ""
        return "ip:" + (client_ip or "-")

    def _guard_read_rate(self, action):
        """只读生成接口的频率限制：超出额度回 429 + Retry-After，并写审计日志。"""
        key = self._read_rate_key()
        allowed, retry = take_read_token(key)
        if allowed:
            return True
        sys.stdout.write("audit: throttle %s by %s from %s (retry %ss)\n"
                         % (action, key, self.address_string(), retry))
        sys.stdout.flush()
        self._json({"ok": False,
                    "error": "请求过于频繁：生成接口每分钟最多 %d 次，请在 %d 秒后重试"
                             % (READ_RATE_PER_MIN, retry)},
                   429, {"Retry-After": str(retry)})
        return False

    def _guard_write(self, action):
        """数据管理类（更新 / 恢复）接口的身份验证与权限检查。

        判定顺序：真实身份（飞牛网关注入的登录态，或显式启用的本机管理员会话）
        → 来源（网关连接或内网直连）→ 同源（CSRF）→ 会话与令牌双提交
        → 管理员权限 → 写频率限制。未通过即回错误响应，未登录访问者一律拒绝。
        """
        client_ip = self.client_address[0] if self.client_address else ""
        ident = self._trim_identity()
        sid = self._cookies().get(COOKIE_NAME, "")
        token = (self.headers.get("X-ZJS-Token") or "").strip()
        with SESSIONS_LOCK:
            sess = dict(SESSIONS.get(sid)) if sid and sid in SESSIONS else None
        if sess and sess["exp"] < time.time():
            sess = None
        local_admin = bool(LOCAL_ADMIN_ENABLED and sess and sess.get("is_admin")
                           and sess.get("mode") == "local")
        if not ident and not local_admin:
            if LOCAL_ADMIN_ENABLED:
                reason = ("鉴权失败：未获得真实登录身份。数据更新与恢复仅限管理员账号，"
                          "请以飞牛管理员账号登录后从桌面打开本应用")
            else:
                reason = ("鉴权失败：未获得真实登录身份。数据更新与恢复仅限飞牛管理员账号，"
                          "请以飞牛管理员账号登录后从桌面打开本应用")
            self._deny_write(action, reason, 401)
            return False
        is_gateway = self._from_gateway()
        if not is_gateway and not _is_internal_ip(client_ip):
            self._deny_write(action,
                             "来源校验失败：仅允许内网地址发起写操作", 403)
            return False
        if not ident and not self._same_origin():
            self._deny_write(action,
                             "来源校验失败：仅允许从应用页面内部发起的写操作", 403)
            return False
        if ident and not self._same_origin():
            # 网关会把外部域名改写为内部 Host，Origin 主机名常与 Host 对不上；
            # 此时身份已由网关注入且不可伪造，跨站伪造由自定义令牌头兜底：
            # 跨站请求携带 X-ZJS-Token 会触发 CORS 预检，本服务不返回允许头即被浏览器拦下。
            sys.stdout.write("audit: gateway origin %s 与 Host 不一致，改用令牌校验\n"
                             % (self.headers.get("Origin") or self.headers.get("Referer") or "-"))
            sys.stdout.flush()
        now = time.time()
        deny = None
        who = "anonymous"
        with SESSIONS_LOCK:
            sess = SESSIONS.get(sid) if sid else None
            if not sess or sess["exp"] < now:
                deny = ("鉴权失败：会话无效或已过期，请刷新应用页面后重试", 401)
            elif not token or not hmac.compare_digest(sess["token"], token):
                deny = ("身份校验失败：请求令牌无效", 401)
            elif (ident and sess.get("mode") == "gateway" and sess.get("uid")
                  and sess["uid"] != ident["uid"]):
                deny = ("身份校验失败：会话与当前登录用户不一致，请刷新页面后重试", 401)
            elif not (ident["is_admin"] if ident
                      else (LOCAL_ADMIN_ENABLED and sess.get("is_admin")
                            and sess.get("mode") == "local")):
                deny = ("权限校验失败：数据更新与数据恢复仅限飞牛管理员账号", 403)
            elif now - sess["last"] < WRITE_MIN_INTERVAL:
                deny = ("操作过于频繁，请稍后重试", 429)
            else:
                sess["last"] = now
                sess["exp"] = now + SESSION_TTL
                if ident:
                    sess["uid"] = ident["uid"]
                    sess["username"] = ident["username"]
                    sess["is_admin"] = bool(ident["is_admin"])
                    sess["mode"] = "gateway"
                who = "%s(uid=%s, admin=%s, mode=%s)" % (
                    sess.get("username") or "-", sess.get("uid") or "-",
                    bool(sess.get("is_admin")), sess.get("mode") or "-")
        if deny:
            self._deny_write(action, deny[0], deny[1])
            return False
        sys.stdout.write("audit: allow write %s by %s from %s\n"
                         % (action, who, self.address_string()))
        sys.stdout.flush()
        return True

    def _issue_session(self):
        """建立（或续期）会话：HttpOnly Cookie 存放会话号，
        响应体返回与该会话绑定的写操作令牌、以及当前身份与写权限。

        会话与真实身份绑定：只有已通过飞牛登录态校验（网关注入身份头）的请求，
        或在显式启用 ZJH_ALLOW_LOCAL_ADMIN 时已完成管理员口令登录的请求，才会
        获得会话与令牌；未登录访问者只拿到 token 为空串、signed_in=False 的只读状态。
        """
        sid = self._cookies().get(COOKIE_NAME, "")
        token = ""
        now = time.time()
        ident = self._trim_identity()
        with SESSIONS_LOCK:
            sess = SESSIONS.get(sid) if sid else None
            if sess and sess["exp"] < now:
                SESSIONS.pop(sid, None)
                sess = None
            if sess and ident and sess.get("mode") == "gateway" and sess.get("uid") \
                    and sess["uid"] != ident["uid"]:
                sess = None            # 换了登录用户：重新建会话
            if sess and not ident and sess.get("mode") == "gateway":
                sess = None            # 网关登录态已消失（退出登录）：会话作废
            if sess and not ident and not (LOCAL_ADMIN_ENABLED
                                           and sess.get("mode") == "local"
                                           and sess.get("is_admin")):
                sess = None            # 无任何可信身份：不沿用会话
            if sess:
                sess["exp"] = now + SESSION_TTL
                if ident:
                    sess["uid"] = ident["uid"]
                    sess["username"] = ident["username"]
                    sess["is_admin"] = bool(ident["is_admin"])
                    sess["mode"] = "gateway"
                token = sess["token"]
        if token:
            auth = self._auth_state()
            cookie = ("%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d"
                      % (COOKIE_NAME, sid, SESSION_TTL))
            body = json.dumps({"ok": True, "token": token, "ttl": SESSION_TTL,
                               "auth": auth},
                              ensure_ascii=False).encode("utf-8")
            self._send(200, body, MIME[".json"], {"Set-Cookie": cookie})
            return
        if ident:
            sid, token = new_session(uid=ident["uid"],
                                     username=ident["username"],
                                     is_admin=ident["is_admin"],
                                     mode="gateway")
            auth = self._auth_state()
            cookie = ("%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d"
                      % (COOKIE_NAME, sid, SESSION_TTL))
            body = json.dumps({"ok": True, "token": token, "ttl": SESSION_TTL,
                               "auth": auth},
                              ensure_ascii=False).encode("utf-8")
            self._send(200, body, MIME[".json"], {"Set-Cookie": cookie})
            return
        # 未登录：不建会话、不下发 Cookie，只返回只读身份状态
        self._json({"ok": True, "token": "", "ttl": 0, "auth": self._auth_state()})

    def _api_auth_status(self):
        """只读：返回当前身份、是否管理员、是否允许写操作，不新建会话。"""
        self._json({"ok": True, "auth": self._auth_state()})

    def _api_auth_login(self):
        """直连端口模式：用管理员口令换取本机管理员会话。

        仅在显式设置 ZJH_ALLOW_LOCAL_ADMIN=1 时启用（默认关闭）：正式环境的数据
        更新与恢复必须由飞牛账号身份驱动。网关模式（已带可信身份头）直接返回 400，
        提示权限由飞牛账号角色决定。
        """
        client_ip = self.client_address[0] if self.client_address else ""
        if self._from_gateway():
            self._json({"ok": False,
                        "error": "当前已通过飞牛统一网关登录，权限由飞牛账号角色决定"}, 400)
            return
        if not LOCAL_ADMIN_ENABLED:
            self._json({"ok": False,
                        "error": "本机管理员口令登录未启用：数据更新与恢复仅限飞牛管理员账号，"
                                 "请登录飞牛后从飞牛桌面打开本应用"}, 403)
            return
        if not _is_internal_ip(client_ip) or not self._same_origin():
            self._json({"ok": False, "error": "来源校验失败：请在应用页面内操作"}, 403)
            return
        data = self._read_json()
        if not isinstance(data, dict):
            self._json({"ok": False, "error": "请求体不是合法 JSON"}, 400)
            return
        given = str(data.get("token") or "").strip()
        now = time.time()
        with _LOGIN_LOCK:
            if _LOGIN_FAILS["until"] > now:
                self._json({"ok": False,
                            "error": "口令错误次数过多，请 %d 秒后重试"
                                     % int(_LOGIN_FAILS["until"] - now)}, 429)
                return
            if given and hmac.compare_digest(given, admin_token()):
                _LOGIN_FAILS["count"] = 0
                ok = True
            else:
                _LOGIN_FAILS["count"] += 1
                if _LOGIN_FAILS["count"] >= LOGIN_MAX_FAIL:
                    _LOGIN_FAILS["count"] = 0
                    _LOGIN_FAILS["until"] = now + LOGIN_LOCK_SECONDS
                ok = False
        if not ok:
            sys.stdout.write("audit: admin login failed from %s\n"
                             % self.address_string())
            sys.stdout.flush()
            self._json({"ok": False, "error": "管理员口令不正确"}, 403)
            return
        sid, token = new_session(uid="local-admin", username="本机管理员",
                                 is_admin=True, mode="local")
        sys.stdout.write("audit: admin login ok from %s\n" % self.address_string())
        sys.stdout.flush()
        body = json.dumps({"ok": True, "token": token, "ttl": SESSION_TTL,
                           "auth": {"gateway": False, "mode": "local",
                                    "user": "本机管理员", "uid": "local-admin",
                                    "is_admin": True, "write_allowed": True,
                                    "admin_login_required": False,
                                    "signed_in": True,
                                    "local_admin_enabled": True}},
                          ensure_ascii=False).encode("utf-8")
        cookie = ("%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d"
                  % (COOKIE_NAME, sid, SESSION_TTL))
        self._send(200, body, MIME[".json"], {"Set-Cookie": cookie})

    def _api_auth_logout(self):
        """退出管理员会话：删除会话并清除 Cookie。"""
        sid = self._cookies().get(COOKIE_NAME, "")
        if sid:
            with SESSIONS_LOCK:
                SESSIONS.pop(sid, None)
        body = json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8")
        cookie = ("%s=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" % COOKIE_NAME)
        self._send(200, body, MIME[".json"], {"Set-Cookie": cookie})

    # ---------- 路由 ----------
    def do_GET(self):
        path = self._strip_prefix(self.path)
        if self._ensure_trailing_slash(path):
            return
        if path == "/api/session":
            self._issue_session()
            return
        if path == "/api/auth/status":
            self._api_auth_status()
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
                        "net_update": datasync is not None,
                        "local_admin_enabled": LOCAL_ADMIN_ENABLED})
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
        if path == "/api/auth/login":
            self._api_auth_login()
            return
        if path == "/api/auth/logout":
            self._api_auth_logout()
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
        if not self._guard_read_rate("photo"):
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
        if not self._guard_read_rate("generate"):
            return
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
    if base is None or AF_UNIX is None:
        raise RuntimeError("当前平台的 socketserver 不支持 Unix 域套接字")

    class _UnixServer(socketserver.ThreadingMixIn, base):
        daemon_threads = True

        def get_request(self):
            request, _ = self.socket.accept()
            return request, ("unix", 0)

    return _UnixServer(path, Handler)


def main():
    """同时开启两种入口：Unix socket（飞牛统一网关，带真实登录态）
    与 TCP 端口（局域网直连，写操作需管理员口令）。"""
    servers = []
    if SOCKET_PATH:
        try:
            if os.path.exists(SOCKET_PATH):
                os.remove(SOCKET_PATH)
        except OSError:
            pass
        try:
            usrv = make_unix_server(SOCKET_PATH)
            try:
                os.chmod(SOCKET_PATH, 0o666)
            except OSError:
                pass
            servers.append(usrv)
            sys.stdout.write("listening on unix socket %s（统一网关前缀 %s，"
                             "身份取自 X-Trim-* 头）\n"
                             % (SOCKET_PATH, PREFIX or "-"))
        except Exception as e:                      # noqa: BLE001
            sys.stdout.write("warn: unix socket 启动失败（%s），仅使用 TCP 端口\n" % e)
    try:
        tcp = ThreadedTCP((HOST, PORT), Handler)
    except OSError as e:
        sys.stdout.write("error: TCP %s:%d 监听失败：%s\n" % (HOST, PORT, e))
        sys.stdout.flush()
        if not servers:
            raise
        tcp = None
    if tcp is not None:
        servers.append(tcp)
        if HOST not in ("127.0.0.1", "localhost", "::1"):
            sys.stdout.write("listening on %s:%d (tcp)，对局域网开放；"
                             "直连端口默认只读，写接口仅认飞牛网关身份，"
                             "显式启用 ZJH_ALLOW_LOCAL_ADMIN=1 时方可使用本机管理员口令\n"
                             % (HOST, PORT))
        else:
            sys.stdout.write("listening on %s:%d (tcp)\n" % (HOST, PORT))
    admin_token()      # 确保口令已生成并写入日志（直连模式使用）
    sys.stdout.flush()

    threads = []
    for srv in servers:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        threads.append(t)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        for srv in servers:
            try:
                srv.server_close()
            except Exception:                       # noqa: BLE001
                pass
        if SOCKET_PATH and os.path.exists(SOCKET_PATH):
            try:
                os.remove(SOCKET_PATH)
            except OSError:
                pass


if __name__ == "__main__":
    main()
