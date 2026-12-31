# W15 Streamlit 部署入口（Capstone v2.0）
# 运行：在本目录执行 streamlit run app.py  -> http://localhost:8501
# 端口占用：streamlit run app.py --server.port 8502
import asyncio
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import weekpath  # noqa: E402

weekpath.load_env()

import streamlit as st  # noqa: E402
import streamlit.components.v1 as components  # noqa: E402

st.set_page_config(page_title="华文小助手", page_icon="\U0001F4DA", layout="wide")
st.title("华文小助手 · 国际中文备课 Agent")
st.caption("主线是备课。同一页还能查课文难度、走 MCP 词表、看图写话、练笔顺、玩成语接龙。生成结果都是草案，评分留给教师。")


def fail(err):
    st.error("运行失败：%s" % err)
    st.info(
        "常见原因：本地 Ollama 未启动 / 未 ollama pull nomic-embed-text / "
        "API 密钥未设置 / 依赖未安装。"
    )


def lesson_tab():
    st.subheader("备课")
    st.write("输入课文名，选择引擎，决定是否打开知识库和自动执行，再生成备课方案。")
    lesson = st.text_input("输入课文名称", "愚公移山", key="lesson_name")
    use_rag = st.checkbox("启用知识库（RAG）", value=True)
    engine = st.radio("引擎", ["本地优先", "云端优先"], index=0, horizontal=True)
    auto_confirm = st.checkbox("自动执行（关闭则每步打印待人工确认）", value=True)

    if st.button("生成备课方案"):
        prefer = "local" if engine == "本地优先" else "api"
        try:
            from planner_agent import planner_agent
            from llm import LLM

            if not use_rag:
                with st.spinner("请求模型中..."):
                    out = LLM().ask("请为《%s》写一份备课方案。" % lesson, prefer=prefer)
            else:
                with st.spinner("检索知识库并规划中..."):
                    out = planner_agent(lesson, auto_confirm=auto_confirm, prefer=prefer)
            st.session_state["lesson_out"] = out
        except Exception as e:
            fail(e)
    if st.session_state.get("lesson_out"):
        st.markdown(st.session_state["lesson_out"])


def tool_tab():
    st.subheader("课文难度 · 工具调用")
    st.write("这里直接调用第 9 周的工具，不让模型自己编数字。页面会留下工具名、参数和返回结果。")
    lesson = st.text_input("课文", "愚公移山", key="tool_lesson")
    level = st.selectbox("目标等级", ["3", "4", "5"], index=1)
    word = st.text_input("再查一个词的 HSK 等级", "愚公")

    if st.button("评估课文难度"):
        try:
            from tool_agent import hsk_level, text_difficulty

            diff = text_difficulty(lesson, level)
            word_out = hsk_level(word)
            st.session_state["tool_trace"] = {
                "text_difficulty": {"args": [lesson, level], "result": diff},
                "hsk_level": {"args": [word], "result": word_out},
            }
        except Exception as e:
            fail(e)

    trace = st.session_state.get("tool_trace")
    if trace:
        st.markdown("**调用轨迹**")
        st.code(
            "tool=text_difficulty args=%s\n%s\n\ntool=hsk_level args=%s\n%s"
            % (
                trace["text_difficulty"]["args"],
                trace["text_difficulty"]["result"],
                trace["hsk_level"]["args"],
                trace["hsk_level"]["result"],
            ),
            language="json",
        )
        try:
            data = json.loads(trace["text_difficulty"]["result"])
            st.write(
                "覆盖率 %s，达标词 %d 个，超纲词 %d 个。"
                % (
                    data.get("coverage"),
                    len(data.get("in_level") or []),
                    len(data.get("over_level") or []),
                )
            )
        except Exception:
            pass


async def _mcp_calls(calls):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = weekpath.root_path("week10_MCP", "hsk_mcp_server.py")
    params = StdioServerParameters(
        command=sys.executable,
        args=[server],
        cwd=os.path.dirname(server),
    )
    out = {}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for tool, arguments in calls:
                result = await session.call_tool(tool, arguments)
                out[tool] = result.content[0].text if result.content else str(result)
    return out


def mcp_calls(calls):
    try:
        return asyncio.run(_mcp_calls(calls))
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(_mcp_calls(calls))
        finally:
            loop.close()


def mcp_tab():
    st.subheader("HSK 词表 · MCP")
    st.write("页面会启动第 10 周的 MCP 服务，先发现工具，再按你填的词和等级去调用。")
    word = st.text_input("要查的词", "把", key="mcp_word")
    level = st.selectbox("要统计的等级", ["1", "2", "3", "4"], index=2, key="mcp_level")
    if st.button("通过 MCP 查询"):
        try:
            with st.spinner("正在连接 MCP 服务..."):
                st.session_state["mcp_out"] = mcp_calls([
                    ("hsk_level", {"word": word}),
                    ("count_by_level", {"level": level}),
                    ("list_by_level", {"level": level}),
                ])
        except Exception as e:
            fail(e)
    out = st.session_state.get("mcp_out")
    if out:
        st.markdown("**MCP 返回**")
        st.write("hsk_level：%s" % out["hsk_level"])
        st.write("count_by_level：%s" % out["count_by_level"])
        st.write("list_by_level：%s" % out["list_by_level"])


def image_tab():
    st.subheader("看图写话 · 多模态")
    st.write("默认用自绘简笔画 `data/pic1.jpg`。图里没有真人。生成的是练习草案，分数留给教师。")
    pic = weekpath.data_path("pic1.jpg")
    if os.path.exists(pic):
        st.image(pic, caption="看图写话用图 · 自绘简笔画", width=420)
    else:
        st.warning("没有找到 data/pic1.jpg")
        return
    if st.button("根据这张图出题"):
        try:
            from multimodal import image_to_exercise

            with st.spinner("正在看图出题..."):
                st.session_state["image_out"] = image_to_exercise(pic)
        except Exception as e:
            fail(e)
    if st.session_state.get("image_out"):
        st.markdown(st.session_state["image_out"])
        st.info("教师必须亲自落笔：评分 ______　最终诊断 ______")


def _svg_data_uri(path):
    raw = open(path, "rb").read()
    return "data:image/svg+xml;base64," + base64.b64encode(raw).decode("ascii")


def hanzi_html():
    js = open(weekpath.root_path("week14_开源", "hanzi-writer.js"), encoding="utf-8").read()
    return """
<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<style>
  body{font-family:"Microsoft YaHei",sans-serif;background:#f4efe6;color:#1b333c;margin:0;padding:1em;text-align:center}
  #target{margin:14px auto;width:280px;height:280px;background:#fff;border:1px solid #d9cbb8}
  button{font-size:1em;margin:.3em;padding:.45em 1em;border:0;border-radius:8px;background:#1f4e6e;color:#fff;cursor:pointer}
</style></head>
<body>
<h2>写「山」</h2>
<p>先看一遍笔顺，再自己写。写错一笔，就会提示这一笔。</p>
<div id="target"></div>
<p id="status">正在加载笔顺…</p>
<p><button id="demo" type="button">再看一遍</button>
<button id="quiz" type="button">开始写</button></p>
<script>
%s
</script>
<script>
const status = document.getElementById("status");
const writer = HanziWriter.create("target", "山", {width:280,height:280,padding:12,showOutline:true});
function say(text){ status.innerText = text; }
function playDemo(){
  say("正在示范「山」的笔顺。");
  writer.animateCharacter({onComplete:function(){ say("示范结束。可以点「开始写」。"); }});
}
document.getElementById("demo").onclick = playDemo;
document.getElementById("quiz").onclick = function(){
  say("请按笔顺写「山」。从第一笔开始。");
  writer.quiz({
    onMistake:function(info){ say("这一笔不对。现在是第 "+(info.strokeNum+1)+" 笔，已经错了 "+info.mistakesOnStroke+" 次。"); },
    onCorrectStroke:function(info){ say("第 "+(info.strokeNum+1)+" 笔对了。还剩 "+info.strokesRemaining+" 笔。"); },
    onComplete:function(info){ say("「"+info.character+"」写完了，一共 "+info.strokeCount+" 笔，错了 "+info.totalMistakes+" 次。"); }
  });
};
writer.getCharacterData().then(function(data){
  say("「山」有 "+data.strokes.length+" 笔。先看示范。");
  playDemo();
}).catch(function(){ say("笔顺数据没有加载。请检查网络。"); });
</script>
</body></html>
""" % js


def game_html():
    html = open(weekpath.root_path("week13_小游戏", "subject_game.html"), encoding="utf-8").read()
    face_dir = weekpath.root_path("week13_小游戏", "faces")
    mapping = {
        "faces/face_explain.svg": _svg_data_uri(os.path.join(face_dir, "face_explain.svg")),
        "faces/face_correct.svg": _svg_data_uri(os.path.join(face_dir, "face_correct.svg")),
        "faces/face_encourage.svg": _svg_data_uri(os.path.join(face_dir, "face_encourage.svg")),
    }
    for old, new in mapping.items():
        html = html.replace(old, new)
    return html


def practice_tab():
    st.subheader("笔顺练习 · 开源改造")
    st.write("这里用的是本仓库改过的 Hanzi Writer。笔顺数据仍从网上加载，需要能访问外网。")
    components.html(hanzi_html(), height=520, scrolling=True)

    st.subheader("成语接龙 · 形象反馈")
    st.write("接对、接错、提示会换成不同表情。形象是自绘的，没有用真人照片。")
    components.html(game_html(), height=620, scrolling=True)


tab_lesson, tab_tool, tab_mcp, tab_image, tab_practice = st.tabs(
    ["备课", "课文难度", "HSK 词表", "看图写话", "练习"]
)
with tab_lesson:
    lesson_tab()
with tab_tool:
    tool_tab()
with tab_mcp:
    mcp_tab()
with tab_image:
    image_tab()
with tab_practice:
    practice_tab()
