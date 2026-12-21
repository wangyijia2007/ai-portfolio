# W14 多模态接入：图像理解 + 语音转写 + 朗读
# 依赖：pip install openai python-dotenv requests（复用 W4）
# 看图、转写、朗读都用同一把 DEEPSEEK_API_KEY。讲义允许改变量名和接口地址。
import os
import sys
import base64
import tempfile
import subprocess

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import weekpath  # noqa: E402  数据路径 + 加载 .env

weekpath.load_env()

import openai  # noqa: E402
import requests  # noqa: E402

_vl = None
_asr_session = None


def _asr_client():
    global _asr_session
    if _asr_session is None:
        _asr_session = requests.Session()
        _asr_session.trust_env = False
    return _asr_session


def _deepseek_key():
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key or key.startswith("your_"):
        raise RuntimeError("未配置 DEEPSEEK_API_KEY，图像、转写和朗读都不可用")
    return key


def vl_client():
    """DeepSeek 视觉模型。"""
    global _vl
    if _vl is None:
        _vl = openai.OpenAI(base_url="https://api.deepseek.com", api_key=_deepseek_key())
    return _vl


def image_to_exercise(image_path):
    """看图生成'看图写话'练习题。"""
    with open(image_path, "rb") as f:
        img = base64.b64encode(f.read()).decode()
    r = vl_client().chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "user", "content": [
            {"type": "text", "text": "基于这张图出一道国际中文'看图写话'练习题，并附 3 条评分要点。"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,%s" % img}},
        ]}],
    )
    return r.choices[0].message.content


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def to_asr_wav(audio_path):
    """DeepSeek 转写只收 16 位 PCM WAV 或 Ogg Opus。mp3 先在本地转成 wav。"""
    fd, wav_path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    cmd = [
        _ffmpeg(), "-y", "-i", audio_path,
        "-ac", "1", "-ar", "16000", "-sample_fmt", "s16",
        wav_path,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return wav_path


def _asr_bytes(raw):
    r = _asr_client().post(
        "https://api.deepseek.com/v1/tools/asr",
        headers={"Authorization": "Bearer " + _deepseek_key()},
        files={"file": ("speech.wav", raw, "audio/wav")},
        timeout=60,
    )
    if r.status_code != 200:
        raise RuntimeError("转写失败，HTTP %s：%s" % (r.status_code, r.text[:300]))
    return r.json().get("text") or ""


def speech_to_text(audio_path):
    """DeepSeek 语音转写。返回文字，不在这里打分。"""
    wav_path = to_asr_wav(audio_path)
    try:
        with open(wav_path, "rb") as f:
            return _asr_bytes(f.read())
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


def speech_to_text_wav(raw):
    """已经是 WAV 时直接上传，不再先转一遍。"""
    return _asr_bytes(raw)


def speak(text, out_path, voice_id="stella"):
    """DeepSeek 朗读。把 wav 写到 out_path。"""
    r = requests.post(
        "https://api.deepseek.com/v1/tools/tts",
        headers={
            "Authorization": "Bearer " + _deepseek_key(),
            "Content-Type": "application/json",
        },
        json={"text": text, "voice_id": voice_id, "format": "wav"},
        timeout=60,
    )
    if r.status_code != 200:
        raise RuntimeError("朗读失败，HTTP %s：%s" % (r.status_code, r.text[:300]))
    with open(out_path, "wb") as f:
        f.write(r.content)
    return out_path


if __name__ == "__main__":
    pic = weekpath.data_path("pic1.jpg")
    audio = weekpath.data_path("student_speech.mp3")

    if os.path.exists(pic):
        print("【看图写话】\n", image_to_exercise(pic))
    else:
        print("跳过图像：未找到 data/pic1.jpg（自行放入一张教学图片即可）")

    if os.path.exists(audio):
        text = speech_to_text(audio)
        print("【转写文本】\n", text)
        sys.path.insert(0, weekpath.root_path("week06_双引擎"))
        from llm import LLM
        print("【口语点评】\n", LLM().ask(
            "请按口语流利度框架点评这段转写文本。只根据文字，不要编造没出现的发音问题：\n" + text,
            prefer="api",
        ))
    else:
        print("跳过语音：未找到 data/student_speech.mp3")

# 隐私纪律：放入真实学生作文/录音/照片前必须脱敏并取得授权；
# data/private/ 已在 .gitignore 中排除，绝不提交进公开仓库。
