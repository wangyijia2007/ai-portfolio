# 助手 v2.0

把这一学期已经能跑的部分装进一个演示壳。启动后可以备课，也可以在同一页查课文难度、走 MCP 词表、看图写话、练笔顺和成语接龙。根目录 `README.md` 与本节一致。

## 安装

在仓库根目录执行 `python -m pip install -r requirements.txt`。密钥只放根目录 `.env`，变量名是 `DEEPSEEK_API_KEY`。不要把 `.env` 提交上去。本地引擎需要本机已启动 Ollama，并已有 `qwen2.5:0.5b` 和 `nomic-embed-text`。

## 启动

```powershell
cd week15_部署
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。先用「备课」页：输入课文名，例如「愚公移山」，选择本地优先或云端优先，按需要打开知识库和自动执行，再点「生成备课方案」。其他页分别点「评估课文难度」「通过 MCP 查询」「根据这张图出题」，练习页可以写「山」或接成语。端口被占用时改用 `streamlit run app.py --server.port 8502`。

## 已知限制

- 没配 `DEEPSEEK_API_KEY` 时，云端优先和看图写话会失败；本地 Ollama 没启动时，本地优先也会失败。
- 知识库检索依赖本机 Ollama 的 `nomic-embed-text`。没装这个模型时，打开 RAG 会失败。
- 笔顺数据从网上加载，断网时写不出「山」。
- 生成结果是草案，评分和最终诊断要教师自己写。
- 2 分钟演示视频在 `demo_video/华文小助手_演示.mp4`，链接也写在根目录 `README.md`。视频录的是当前五页真跑。

## 其他交付

- 项目报告：`项目报告.md`
- 路演材料：`路演材料.md`
- 开源贡献记录：`开源贡献记录.md`
