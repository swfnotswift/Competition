# Part3 Report Evaluator

该目录用于集中存放第三部分智能体报告自动测评相关文件。

当前规划：

- `examples/`: 样板报告、样例运行日志和样例评测输入。
- `docs/`: 面向参赛者和出题方的报告结构说明。
- `schemas/`: 后续可存放报告结构、评分结果、run log 等 JSON schema。
- `prompts/`: 后续可存放 LLM 内容评分提示词。
- `rubrics/`: 后续可存放结构评分、内容评分和一致性检查规则。

自动测评建议按两步推进：

1. 结构比对：检查报告文件、固定章节、工具调用日志和关键输出文件。
2. 内容比对：检查报告内容是否与标准答案、数据问答结果、预测结果和工具调用记录一致。

## Report Evaluation Service

测评接口实现文件：

```text
evaluator/part3_report_evaluator/report_eval_service.py
```

启动方式：

```bash
python -m uvicorn evaluator.part3_report_evaluator.report_eval_service:app --host 127.0.0.1 --port 8013
```

接口：

```text
GET  /health
POST /evaluate_report           # Part3 报告评测（按文件路径）
POST /evaluate_text             # Part3 报告评测（直接传文本）
POST /evaluate_part1            # Part1 预测评测（提交 result.csv 路径）
POST /evaluate_part2            # Part2 问答评测（直接提交答案）
POST /predict_sales_pipeline    # 基线工具：Part1 预测（复用 dify_support/baseline_service.py）
POST /doc_qa                    # 基线工具：文档问答
POST /data_qa                   # 基线工具：数据问答
```

### POST /evaluate_part1

复用 `evaluator/eval_part1_prediction.py` 的打分逻辑，提交 result.csv 路径即可：

```json
{
  "result_csv_path": "outputs/part1_smoke/result.csv",
  "input_csv_path": "organizer/private/hidden/unlabelled.csv",
  "label_csv_path": "organizer/private/hidden/label.csv",
  "output_path": "outputs/part1/metrics.json"
}
```

`input_csv_path`、`label_csv_path` 可省略（默认 hidden 目录）。返回 RMSPE/RMSE/MAE 和格式校验错误列表。

### POST /evaluate_part2

复用 `evaluator/eval_part2_http.py` 的打分逻辑，直接提交各题答案（不再由评测器调用选手服务）：

```json
{
  "answers": [
    {"task_id": "test_01_easy_doc_qa", "result": {"answer": "...", "status": "success"}},
    {"task_id": "test_01_easy_data_qa", "result": {"answer": "...", "result": {"dataset_summary": {"row_count": 970379, "store_count": 1115}}, "status": "success"}}
  ],
  "cases_dir": "organizer/public/test/test",
  "gold_answers_path": "organizer/private/gold_answers.json",
  "output_path": "outputs/part2/part2_results.json"
}
```

`result` 字段为选手工具的原始 JSON 响应；data_qa 的 `result.result` 里必须包含与题目 `answer_key` 同名且与标准答案精确一致的对象才能得分。未提交答案的题按 0 分（tool_call_failed）处理。

评分拆分：

| 部分 | 分值 | 方式 |
|---|---:|---|
| 结构分 | 20 | 程序检查固定章节、基础长度、关键词和工具名 |
| 内容分 | 20 | OpenAI-compatible 模型按章节语义评分 |
| 总分 | 40 | 结构分 + 内容分 |

内容评分模型可通过请求体传入，也可通过环境变量传入：

```text
OPENAI_COMPAT_BASE_URL
OPENAI_COMPAT_API_KEY
OPENAI_COMPAT_MODEL
```

如果未配置模型，接口仍会返回结构分，但内容分状态为 `skipped` 且得分为 0。

命令行调试：

```bash
python evaluator/part3_report_evaluator/report_eval_service.py \
  --report-path evaluator/part3_report_evaluator/examples/sample_report.md \
  --questions-path organizer/private/Part3/case_03_hard/questions.json \
  --gold-answer-path organizer/private/Part3/case_03_hard/gold_answer_template.json
```
