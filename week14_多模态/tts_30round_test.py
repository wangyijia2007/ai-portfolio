# 连续 30 轮朗读首包测试（零依赖，仅用标准库）。
# 先启动 voice_server.py，再运行本脚本。每轮都走页面同一条 /api/tts 接口，
# 记录第一段音频到达的毫秒数、朗读来源（X-TTS-Source）和字节数。
# 用法：
#   python tts_30round_test.py             连续 30 轮（缓存口径）
#   python tts_30round_test.py --cloud     连续 30 轮强制走云端（cloud=1）
#   python tts_30round_test.py -n 10       自定义轮数
import argparse
import json
import sys
import time
import urllib.request

URL = "http://127.0.0.1:8790/api/tts"
TEXT = "山清水秀。"


def one_round(opener, text, cloud):
    t0 = time.perf_counter()
    body = json.dumps({"text": text, "cloud": cloud}).encode("utf-8")
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    resp = opener.open(req, timeout=90)
    first = None
    total = 0
    while True:
        chunk = resp.read(4096)
        if not chunk:
            break
        if first is None:
            first = (time.perf_counter() - t0) * 1000
        total += len(chunk)
    code = resp.getcode()
    source = resp.headers.get("X-TTS-Source", "-")
    server_ms = resp.headers.get("X-TTS-FirstMs", "-")
    return code, source, server_ms, first, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=30, help="轮数，默认 30")
    ap.add_argument("-t", dest="test_text", default=TEXT, help="朗读文本")
    ap.add_argument("--cloud", action="store_true", help="强制走云端（cloud=1）")
    args = ap.parse_args()

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    label = "强制云端" if args.cloud else "缓存口径"
    print("连续 %d 轮朗读首包测试 ｜ 文本：%s ｜ 口径：%s" % (args.n, args.test_text, label))
    print("接口：POST %s" % URL)
    print("-" * 66)

    firsts = []
    fails = 0
    sources = {}
    for i in range(1, args.n + 1):
        try:
            code, source, server_ms, first, total = one_round(opener, args.test_text, args.cloud)
            ok = code == 200 and total > 44
            if not ok:
                fails += 1
            sources[source] = sources.get(source, 0) + 1
            if ok and first is not None:
                firsts.append(first)
            print("  第%2d轮：首包 %s ms ｜ 服务端计时 %s ms ｜ 来源 %s ｜ %d B ｜ HTTP %s" % (
                i, "%d" % round(first) if first is not None else "—", server_ms, source, total, code))
        except Exception as err:  # noqa: BLE001
            fails += 1
            print("  第%2d轮：失败 %s" % (i, repr(err)[:90]))

    print("-" * 66)
    s = sorted(firsts)
    if s:
        print("成功 %d/%d ｜ 失败 %d ｜ 来源分布 %s" % (len(s), args.n, fails, sources))
        print("首包：min=%d  中位=%d  平均=%d  max=%d" % (
            round(s[0]), round(s[len(s) // 2]), round(sum(s) / len(s)), round(s[-1])))
        under = sum(1 for v in s if v < 900)
        print("<900 ms：%d/%d" % (under, len(s)))
    else:
        print("没有成功样本，失败 %d 次" % fails)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
