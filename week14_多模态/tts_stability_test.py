# 朗读首包稳定性测试（零依赖，仅用标准库）。
# 需配置 DEEPSEEK_API_KEY（根目录 .env 或环境变量）。
# 用法：
#   python tts_stability_test.py                 测云端 10 次
#   python tts_stability_test.py -n 30           测云端 30 次
#   python tts_stability_test.py --mode cache    先启动 voice_server 预热，再读缓存 10 次
#   python tts_stability_test.py -t "山清水秀。"
import argparse
import hashlib
import json
import os
import ssl
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

URL = "https://api.deepseek.com/v1/tools/tts"
VOICE = "tide"
CACHE_DIR = os.path.join(HERE, "data", "tts_cache")


def load_key():
    key = os.getenv("DEEPSEEK_API_KEY")
    if key:
        return key
    env_file = os.path.join(ROOT, ".env")
    if os.path.exists(env_file):
        with open(env_file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DEEPSEEK_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def cloud_once(text, key, ctx):
    """一次真实云端请求，返回 (first_ms, total_ms, bytes, err)。"""
    t0 = time.perf_counter()
    first = None
    try:
        body = json.dumps({"text": text, "voice_id": VOICE, "format": "wav"}).encode("utf-8")
        req = urllib.request.Request(
            URL,
            data=body,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=60, context=ctx)
        total_bytes = 0
        while True:
            chunk = resp.read(4096)
            if not chunk:
                break
            if first is None:
                first = (time.perf_counter() - t0) * 1000
            total_bytes += len(chunk)
        return first, (time.perf_counter() - t0) * 1000, total_bytes, None
    except Exception as err:  # noqa: BLE001
        return first, (time.perf_counter() - t0) * 1000, 0, repr(err)[:100]


def cache_once(text):
    """一次缓存读取，返回 (ms, bytes, err)。"""
    key = hashlib.sha1(("%s|%s|%s" % (text, VOICE, "wav")).encode("utf-8")).hexdigest()
    path = os.path.join(CACHE_DIR, key + ".wav")
    t0 = time.perf_counter()
    if not os.path.exists(path):
        return None, 0, "缓存未命中，请先启动 voice_server 预热"
    with open(path, "rb") as f:
        data = f.read()
    return (time.perf_counter() - t0) * 1000, len(data), None


def summarize(values, label):
    ok = [v for v in values if v is not None]
    if not ok:
        print(label + "：无有效样本")
        return
    s = sorted(ok)
    print("%s：n=%d  min=%d  中位=%d  平均=%d  max=%d  波动=%d" % (
        label, len(ok), round(s[0]), round(s[len(s) // 2]),
        round(sum(ok) / len(ok)), round(s[-1]), round(s[-1] - s[0])))
    under = sum(1 for v in ok if v < 900)
    print("  <900ms 达标 %d/%d (%.0f%%)" % (under, len(ok), 100.0 * under / len(ok)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=10, help="测试次数，默认 10")
    ap.add_argument("-t", dest="test_text", default="山清水秀。", help="测试文本")
    ap.add_argument("--mode", choices=["cloud", "cache"], default="cloud",
                    help="cloud=真实云端口径；cache=读本地缓存")
    args = ap.parse_args()

    print("测试文本：%s ｜ 模式：%s ｜ 次数：%d" % (args.test_text, args.mode, args.n))
    print("-" * 60)

    if args.mode == "cloud":
        key = load_key()
        if not key:
            print("未找到 DEEPSEEK_API_KEY：请在仓库根目录 .env 配置，或设环境变量。")
            return
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        firsts = []
        for i in range(args.n):
            f, total, size, err = cloud_once(args.test_text, key, ctx)
            firsts.append(f)
            print("  第%2d次：首包 %s ms ｜ 全程 %s ms ｜ %d B %s" % (
                i + 1,
                "%d" % round(f) if f is not None else "—",
                "%d" % round(total) if total is not None else "—",
                size, ("｜ " + err) if err else ""))
        print("-" * 60)
        summarize(firsts, "云端首包")
    else:
        firsts = []
        for i in range(args.n):
            ms, size, err = cache_once(args.test_text)
            firsts.append(ms)
            print("  第%2d次：缓存读取 %s ms ｜ %d B %s" % (
                i + 1, "%d" % round(ms) if ms is not None else "—", size,
                ("｜ " + err) if err else ""))
        print("-" * 60)
        summarize(firsts, "缓存首包")


if __name__ == "__main__":
    main()
