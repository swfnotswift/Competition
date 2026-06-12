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
POST /evaluate_report
POST /evaluate_text
GET  /health
```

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
  --questions-path Part3/case_03_hard/questions.json \
  --gold-answer-path Part3/case_03_hard/gold_answer_template.json
```
