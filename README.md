# 华文小助手 · ai-portfolio

汉语国际教育 ·《人工智能在学习环境中的应用与实践》个人作品集（16 周）。  
Capstone v2.0 主线是备课：输入课文名，生成备课草案。同一页还能查课文难度、走 MCP 词表、看图写话、练笔顺和成语接龙。

仓库：https://github.com/wangyijia2007/ai-portfolio  
提交目录：`f25210117_王一嘉_CapstoneV2.0/`

## 安装

在仓库根目录执行：

```powershell
python -m pip install -r requirements.txt
```

密钥只放根目录 `.env`，变量名是 `DEEPSEEK_API_KEY`。不要把 `.env` 提交上去。模板见 `.env.example`。  
本地引擎需要本机已启动 Ollama，并已有 `qwen2.5:0.5b` 和 `nomic-embed-text`。

## 启动

```powershell
cd week15_部署
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。

- 备课：课文保持「愚公移山」，选择本地优先或云端优先，按需要打开知识库和自动执行，再点「生成备课方案」。
- 课文难度：点「评估课文难度」，查看工具名、参数和返回结果。
- HSK 词表：点「通过 MCP 查询」。
- 看图写话：点「根据这张图出题」。图是自绘简笔画。
- 练习：笔顺页可看示范再写「山」；成语接龙可输入「山清水秀」。

端口被占用时改用 `streamlit run app.py --server.port 8502`。

## 已知限制

- 没配 `DEEPSEEK_API_KEY` 时，云端优先、看图写话会失败；本地 Ollama 没启动时，本地优先也会失败。
- 知识库检索依赖本机 Ollama 的 `nomic-embed-text`。没装这个模型时，打开 RAG 会失败。
- 笔顺数据从网上加载，断网时「山」字写不出来。
- 生成结果是备课草案或练习草案，评分和最终诊断要教师自己写。
- 2 分钟演示视频：[demo_video/华文小助手_演示.mp4](demo_video/华文小助手_演示.mp4)。视频是当前页面的真跑，依次看到备课单、课文难度轨迹、MCP 词表、看图写话和练习。

## 期末交付

| 交付物 | 位置 |
|--------|------|
| 源码入口 | `week15_部署/app.py` |
| 演示视频 | `demo_video/华文小助手_演示.mp4` |
| 项目报告 | `项目报告.md` |
| 路演材料 | `路演材料.md` |
| 开源贡献记录 | `开源贡献记录.md` |
| 更细的启动说明 | `capstone/README.md` |
| 命名目录 | `f25210117_王一嘉_CapstoneV2.0/` |

## 学期索引

| 周次 | 交付物 |
|------|--------|
| W1 | `hello.py`、`ai任务单.md` |
| W2 | `prompt-library/` |
| W3 | `week03_Python/vocab_tool.py` |
| W4 | `week04_API/week4_api_bot.py` |
| W5 | `week05_本地部署/ollama_notes.md` |
| W6–W7 | `week06_双引擎/llm.py`、`week07_RAG/rag_qa.py` |
| W8 | `week08_助手v1.0/assistant_v1.py` |
| W11 | `week11_智能体/planner_agent.py`、`注入实验记录.md` |
| W12 | `week12_低代码/` |
| W13 | `week13_小游戏/`、`week13_开源/` |
| W14 | `week14_多模态/`、`week14_开源/` |
| W15–W16 | `week15_部署/app.py`、`项目报告.md`、`路演材料.md`、`开源贡献记录.md` |

## 安全

密钥只写在本地 `.env`，绝不提交。
