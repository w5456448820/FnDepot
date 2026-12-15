# -*- coding: utf-8 -*-
"""
证件号生成器 · fnOS 版后端
仅使用 Python 标准库，无第三方依赖。
监听方式：优先 Unix socket（SOCKET_PATH，飞牛统一网关），否则 TCP（PORT）。
"""
import json
import os
import socket
import socketserver
import sys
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
MAX_BODY = 16 * 1024 * 1024          # 证件照上传头像上限（base64 后约 10MB）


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

    # ---------- 路由 ----------
    def do_GET(self):
        path = self._strip_prefix(self.path)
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
            if datasync is None:
                self._json({"ok": False, "error": "联网更新模块不可用：%s" % _DATA_ERR}, 200)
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
        srv = ThreadedTCP(("0.0.0.0", PORT), Handler)
        sys.stdout.write("listening on 0.0.0.0:%d\n" % PORT)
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
