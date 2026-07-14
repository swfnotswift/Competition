# 评测系统

该目录不保存标签、正式题目或参赛答案，只实现评分逻辑。

## 正式入口

- `eval_service.py`：统一 HTTP 入口；
- `folder_evaluator.py`：固定答案文件夹 CLI，支持单份和批量；
- `folder_service.py`：固定答案文件夹 HTTP 包装。

## 保留的兼容模块

- `eval_part1_prediction.py`：Part 1 CLI 和核心指标；
- `eval_part1_service.py`：Part 1 HTTP；
- `eval_part2_http.py`：Part 2 HTTP 调用和核心评分；
- `eval_part2_service.py`：Part 2 HTTP；
- `eval_part3_agent_http.py`：旧智能体调用检查；
- `part3_report_evaluator/`：新版报告结构与 LLM 内容评分。

固定答案模式直接复用 Part 1、Part 2 和新版 Part 3 的核心函数，因此两种输入方式的评分算法一致。

