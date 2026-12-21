# ai-portfolio

汉语国际教育 ·《人工智能在学习环境中的应用与实践》个人作品集（16 周）。

仓库：https://github.com/wangyijia2007/ai-portfolio

## 交付索引

| 周次 | 交付物 |
|------|--------|
| W1 | `hello.py`、`ai任务单.md`、`README.md` |
| W2 | `prompt-library/`（6 个模板 + `prompt_iteration_log.md`） |
| W3 | `week03_Python/vocab_tool.py`、`练习.txt`、`week03_Python/AI辅助编程实录.md` |
| W4 | `week04_API/week4_api_bot.py`、`chat_log.txt`、`week04_API/密钥安全自查表.md` |
| W5 | `week05_本地部署/ollama_notes.md`（安装步骤、选型理由、本地 vs 云端 ≥5 题对比） |
| W11 | `week11_智能体/planner_agent.py`、`注入实验记录.md`、`愚公移山_备课单.md`、`m1_session_protocol.md` |
| W12 预习 | `week12_低代码/system_prompt.md`、`预习说明.md`、`作文反馈试跑.png` |
| W12 离场 | `week12_低代码/离场验收.md`、`demo_output.md`、`选型反思草稿.md`、`主演示.png`、`情绪_纠错.png`、`情绪_鼓励.png`、`情绪_讲解.png` |
| W12 课后 | `week12_低代码/选型反思.md`（定稿）、`情绪映射.md` |
| W13 预习 | `week13_小游戏/subject_game.html`、`试玩记录.md`、`试玩_接对.png` |
| W13 离场 | `week13_小游戏/离场验收.md`、`手工修改说明.md`、`迭代记录.md`、`M2_服务边界.md`、`faces/`、判定与降级截图 |
| W13 开源（本周） | `week13_开源/选定说明.md`、`许可证核查表.md`、`跑通记录.md`、`hanzi_demo.html`、`跑通_山.png` |
| W14 预习 | `week14_多模态/multimodal.py`、`预习说明.md`、`data/pic1.jpg`、`data/student_speech.mp3` |
| W14 离场与课后 | `week14_多模态/离场验收.md`、`multimodal_feature.md`、`语音链路.md`、`M3_服务边界.md`、`转写_上屏.png`、看图/转写/点评记录、`voice_chain.html`、`voice_server.py`、`朗读.wav`、`朗读首包_797.png`、`麦克风_上屏.png` |
| W14 开源收口 | `week14_开源/hanzi_quiz.html`、`hanzi-writer.js`、`改造说明.md`、`许可证核查表.md`、`改动对照.md`、`AI使用披露.md` |
| 最后一课启动 | `capstone/启动盘点.md`、`capstone/README.md`、`week15_收官/预习说明.md` |

## 快速运行

```bash
python hello.py
python week03_Python/vocab_tool.py
# 配置 .env 中的 DEEPSEEK_API_KEY 后：
python week04_API/week4_api_bot.py "把字句的教学难点有哪些"
```

## 安全

密钥只写在本地 `.env`，绝不提交。模板见 `.env.example`。
