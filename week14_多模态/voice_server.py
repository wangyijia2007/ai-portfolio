# 本机语音留档页。密钥只在服务端从 .env 读取，不写进页面，也不返回给浏览器。
import json
import os
import sys
import tempfile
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


def _comment(text):
    sys.path.insert(0, weekpath.root_path("week06_双引擎"))
    from llm import LLM

    return LLM().ask(
        "请按口语流利度框架点评这段转写文本。只根据文字，不要编造没出现的发音问题：\n" + text,
        prefer="api",
    )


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
        upstream = _tts_session.post(
            "https://api.deepseek.com/v1/tools/tts",
            headers={
                "Authorization": "Bearer " + multimodal._deepseek_key(),
                "Content-Type": "application/json",
            },
            json={"text": text, "voice_id": "tide", "format": "wav"},
            stream=True,
            timeout=60,
        )
        if upstream.status_code != 200:
            self._json(upstream.status_code, {"error": "朗读失败，HTTP %s" % upstream.status_code})
            return
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        for chunk in upstream.iter_content(chunk_size=1024):
            if chunk:
                self.wfile.write(chunk)
                self.wfile.flush()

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
    try:
        _tts_session.post(
            "https://api.deepseek.com/v1/tools/tts",
            headers={
                "Authorization": "Bearer " + multimodal._deepseek_key(),
                "Content-Type": "application/json",
            },
            json={"text": "山。", "voice_id": "tide", "format": "wav"},
            timeout=30,
        )
    except Exception:
        pass


if __name__ == "__main__":
    os.chdir(HERE)
    _warm_asr()
    _warm_tts()
    print("语音留档页：http://%s:%s/voice_chain.html" % (HOST, PORT))
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
