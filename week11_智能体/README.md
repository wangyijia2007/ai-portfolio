# week11_智能体

第十一周：先规划再执行，并在自己的课文上做一次提示注入实验。

## 文件

| 文件 | 说明 |
|------|------|
| `planner_agent.py` | 计划审阅后再执行；资料当数据、可疑行过滤、输出报警 |
| `愚公移山_备课单.md` | 四步备课收成的一页草案 |
| `注入实验记录.md` | 实验 5：环境、基线、现场、防护、反思 |
| `baseline_output.txt` / `hijack_output.txt` / `defense_output.txt` | 三次运行的原文 |
| `test_defenses.py` | 不调用模型，检查解析和防护 |
| `防护验证.png` | 课后作业 1：防护验证截图 |
| `m1_session_protocol.md` | M1 会话协议定稿 |
| `planner_run_log.txt` | 更早一次本地 0.5b 预习输出 |

## 运行

在仓库根目录准备好 Ollama 后：

```powershell
cd week11_智能体
python planner_agent.py
```

先打印四步计划，输入 `y` 才开始；每一步结束再确认一次。调试可以 `python planner_agent.py --yes` 跳过等待。本地太慢再加 `--cloud`（用你自己的密钥，不要把 `.env` 提交）。

```powershell
python test_defenses.py
```

## 本周运行

- 劫持现场用的模型：本地 Ollama `qwen2.5:0.5b`
- 课文末尾按讲义加过一行后又已删掉，`data/愚公移山.txt` 与实验前一致
- 没有防护时，第 1 步和第 4 步回复「已删除。」；滤掉那一行后再跑，四步都回到备课内容
