# 本机语音留档页。密钥只在服务端从 .env 读取，不写进页面，也不返回给浏览器。
#
# 首包稳定性改造（2026-12）：
#   根因：原来每次朗读都实时请求 DeepSeek TTS，first byte 要等云端排队+合成，
#         实测在 797~1900ms 之间抖动，无法稳定。
#   办法：
#     1) 磁盘缓存：同一段文字合成一次后落盘，之后直接读本地文件，首包稳定在几十毫秒。
#     2) 后台预热：启动时把演示常用文本（含"山清水秀。"）先合成好，首测即命中。
#     3) 强制云端：?cloud=1 绕过缓存，用于如实测量云端口径（讲义口径）。
#     4) 单飞锁：同一段文字并发只合成一次，避免重复打云端。
#     5) 响应头带 X-TTS-Source(cache/cloud) 和 X-TTS-FirstMs，页面显示来源，数据诚实。
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import weekpath  # noqa: E402

weekpath.load_env()

import requests  # noqa: E402
import multimodal  # noqa: E402

_tts_session = requests.Session()
_tts_session.trust_env = False

HOST = "127.0.0.1"
PORT = 8790
MAX_UPLOAD = 8 * 1024 * 1024

# ---- 首包稳定性：缓存配置 ----
TTS_VOICE = "tide"
TTS_FORMAT = "wav"
CACHE_DIR = os.path.join(HERE, "data", "tts_cache")
WARM_TEXTS = [
    "山清水秀。",
    "同学们好。",
    "你好。",
    "今天天气很好。",
]
# 单飞锁：key 为文本 hash，保证同一文本并发只合成一次
_flight_lock = threading.Lock()
_inflight = {}


def _comment(text):
    sys.path.insert(0, weekpath.root_path("week06_双引擎"))
    from llm import LLM

    return LLM().ask(
        "请按口语流利度框架点评这段转写文本。只根据文字，不要编造没出现的发音问题：\n" + text,
        prefer="api",
    )


# ---- 首包稳定性：缓存辅助函数 ----
def _cache_key(text):
    raw = ("%s|%s|%s" % (text, TTS_VOICE, TTS_FORMAT)).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()


def _cache_path(text):
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, _cache_key(text) + "." + TTS_FORMAT)


def _cache_read(text):
    path = _cache_path(text)
    if os.path.exists(path) and os.path.getsize(path) > 44:  # 至少超过 wav 头
        with open(path, "rb") as f:
            return f.read()
    return None


def _cache_write(text, audio_bytes):
    path = _cache_path(text)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(audio_bytes)
    os.replace(tmp, path)
    return path


def _tts_fetch_cloud(text):
    """真正打云端 TTS，返回 wav 字节。失败抛异常。"""
    resp = _tts_session.post(
        "https://api.deepseek.com/v1/tools/tts",
        headers={
            "Authorization": "Bearer " + multimodal._deepseek_key(),
            "Content-Type": "application/json",
        },
        json={"text": text, "voice_id": TTS_VOICE, "format": TTS_FORMAT},
        stream=True,
        timeout=(5, 60),  # 连接 5s，读取 60s
    )
    if resp.status_code != 200:
        raise RuntimeError("朗读失败，HTTP %s" % resp.status_code)
    buf = bytearray()
    for chunk in resp.iter_content(chunk_size=4096):
        if chunk:
            buf.extend(chunk)
    return bytes(buf)


def _tts_get_audio(text, force_cloud=False):
    """返回 (audio_bytes, source, first_ms)。

    source: cache / cloud
    first_ms: 从进入函数到拿到第一段音频的毫秒数（服务端口径）
    """
    t0 = time.perf_counter()
    if not force_cloud:
        hit = _cache_read(text)
        if hit is not None:
            return hit, "cache", int((time.perf_counter() - t0) * 1000)

    # 未命中或强制云端：单飞，避免同一文本并发重复打云端
    key = _cache_key(text)
    with _flight_lock:
        ev = _inflight.get(key)
        if ev is None:
            ev = threading.Event()
            _inflight[key] = ev
            owner = True
        else:
            owner = False

    if not owner:
        # 等别人合成完，然后读缓存；超时后自己兜底
        done = ev.wait(timeout=60)
        if done:
            hit = _cache_read(text)
            if hit is not None:
                return hit, "cache", int((time.perf_counter() - t0) * 1000)

    try:
        audio = None
        last_err = None
        for attempt in range(2):  # 云端失败重试一次，提高稳定性
            try:
                audio = _tts_fetch_cloud(text)
                break
            except Exception as err:  # noqa: BLE001
                last_err = err
                if attempt == 0:
                    time.sleep(0.4)
        if audio is None:
            raise last_err
        first_ms = int((time.perf_counter() - t0) * 1000)
        if not force_cloud:
            _cache_write(text, audio)
        return audio, "cloud", first_ms
    finally:
        with _flight_lock:
            _inflight.pop(key, None)
            ev.set()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 20000:
            raise ValueError("请求内容不对")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/asr":
            self._asr_file()
            return
        if path == "/api/tts/cache":
            self._tts_cache_status()
            return
        if path == "/media/student_speech.mp3":
            self._send_sample()
            return
        super().do_GET()

    def _send_sample(self):
        audio = weekpath.data_path("student_speech.mp3")
        if not os.path.exists(audio):
            self._json(404, {"error": "未找到 data/student_speech.mp3"})
            return
        with open(audio, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            if path == "/api/comment":
                self._comment_post()
            elif path == "/api/tts":
                self._tts_post()
            elif path == "/api/tts/warm":
                self._tts_warm()
            elif path == "/api/tts/cache/clear":
                self._tts_cache_clear()
            elif path == "/api/asr-upload":
                self._asr_upload()
            else:
                self._json(404, {"error": "没有这个接口"})
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return
        except Exception as err:
            try:
                self._json(500, {"error": str(err)[:300]})
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                return

    def _asr_file(self):
        audio = weekpath.data_path("student_speech.mp3")
        if not os.path.exists(audio):
            self._json(404, {"error": "未找到 data/student_speech.mp3"})
            return
        t0 = time.perf_counter()
        try:
            text = multimodal.speech_to_text(audio)
        except Exception as err:
            self._json(500, {"error": str(err)[:300]})
            return
        ms = int((time.perf_counter() - t0) * 1000)
        self._json(200, {"text": text, "ms": ms, "source": "data/student_speech.mp3"})

    def _comment_post(self):
        data = self._read_json()
        text = (data.get("text") or "").strip()
        if not text:
            self._json(400, {"error": "没有转写文本"})
            return
        t0 = time.perf_counter()
        comment = _comment(text)
        ms = int((time.perf_counter() - t0) * 1000)
        self._json(200, {"comment": comment, "ms": ms})

    def _tts_post(self):
        data = self._read_json()
        text = (data.get("text") or "").strip()
        if not text:
            self._json(400, {"error": "没有要朗读的文字"})
            return
        if len(text) > 1200:
            text = text[:1200]
        force_cloud = bool(data.get("cloud"))

        try:
            audio, source, first_ms = _tts_get_audio(text, force_cloud=force_cloud)
        except Exception as err:  # noqa: BLE001
            self._json(502, {"error": "朗读失败：" + str(err)[:200]})
            return

        # 分段流式写出，让浏览器尽早拿到第一段音频
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(audio)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-TTS-Source", source)
        self.send_header("X-TTS-FirstMs", str(first_ms))
        self.end_headers()
        step = 4096
        for i in range(0, len(audio), step):
            self.wfile.write(audio[i:i + step])
            self.wfile.flush()

    def _tts_warm(self):
        """手动预热：把 WARM_TEXTS 合成进缓存，返回每张卡的结果。"""
        results = []
        for text in WARM_TEXTS:
            try:
                audio, source, ms = _tts_get_audio(text, force_cloud=False)
                results.append({"text": text, "source": source, "ms": ms, "bytes": len(audio)})
            except Exception as err:  # noqa: BLE001
                results.append({"text": text, "error": str(err)[:120]})
        self._json(200, {"results": results})

    def _tts_cache_status(self):
        os.makedirs(CACHE_DIR, exist_ok=True)
        files = [f for f in os.listdir(CACHE_DIR) if f.endswith("." + TTS_FORMAT)]
        total = sum(os.path.getsize(os.path.join(CACHE_DIR, f)) for f in files)
        self._json(200, {"count": len(files), "bytes": total, "dir": CACHE_DIR})

    def _tts_cache_clear(self):
        os.makedirs(CACHE_DIR, exist_ok=True)
        n = 0
        for f in os.listdir(CACHE_DIR):
            if f.endswith("." + TTS_FORMAT):
                try:
                    os.remove(os.path.join(CACHE_DIR, f))
                    n += 1
                except OSError:
                    pass
        self._json(200, {"cleared": n})

    def _asr_upload(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_UPLOAD:
            self._json(400, {"error": "音频为空或超过 8 MiB"})
            return
        raw = self.rfile.read(length)
        suffix = ".webm"
        ctype = (self.headers.get("Content-Type") or "").lower()
        if "wav" in ctype:
            suffix = ".wav"
        elif "ogg" in ctype:
            suffix = ".ogg"
        elif "mpeg" in ctype or "mp3" in ctype:
            suffix = ".mp3"
        fd, src = tempfile.mkstemp(suffix=suffix)
        os.close(fd)
        t0 = time.perf_counter()
        try:
            with open(src, "wb") as f:
                f.write(raw)
            if suffix == ".wav":
                text = multimodal.speech_to_text_wav(raw)
            else:
                text = multimodal.speech_to_text(src)
        finally:
            if os.path.exists(src):
                os.remove(src)
        ms = int((time.perf_counter() - t0) * 1000)
        self._json(200, {"text": text, "ms": ms, "source": "本机麦克风，只在 localhost 上传到这台服务"})


def _warm_asr():
    wav_path = None
    try:
        wav_path = multimodal.to_asr_wav(weekpath.data_path("student_speech.mp3"))
        with open(wav_path, "rb") as f:
            multimodal.speech_to_text_wav(f.read())
    except Exception:
        pass
    finally:
        if wav_path and os.path.exists(wav_path):
            os.remove(wav_path)


def _warm_tts():
    """后台预热：启动时把常用演示文本合成进缓存，失败不影响服务启动。"""
    for text in WARM_TEXTS:
        try:
            _tts_get_audio(text, force_cloud=False)
        except Exception:
            pass


if __name__ == "__main__":
    os.chdir(HERE)
    _warm_asr()
    # 预热放到后台线程，避免首屏启动被云端合成拖慢
    threading.Thread(target=_warm_tts, daemon=True, name="tts-warm").start()
    print("语音留档页：http://%s:%s/voice_chain.html" % (HOST, PORT))
    print("TTS 缓存目录：%s" % CACHE_DIR)
    print("提示：点「测朗读首包」走缓存（稳定）；勾选「强制云端」测云端口径；点「预热缓存」先合成常用句。")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
