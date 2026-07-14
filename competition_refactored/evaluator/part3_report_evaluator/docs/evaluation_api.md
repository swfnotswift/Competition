# Part3 报告测评接口说明

本文档说明第三部分智能体报告测评接口的输入、输出和评分逻辑。

## 1. 接口目标

测评接口用于评判智能体最终生成的销售额预测研究报告。评分分为两部分：

| 评分部分 | 分值 | 说明 |
|---|---:|---|
| 结构分 | 20 | 判断报告是否包含必要章节，以及每个章节是否具备基本内容 |
| 内容分 | 20 | 使用 OpenAI-compatible 大模型逐章节判断内容是否满足要求 |

总分为 40 分。

## 2. 启动服务

```bash
python -m uvicorn evaluator.part3_report_evaluator.report_eval_service:app --host 127.0.0.1 --port 8013
```

健康检查：

```bash
curl http://127.0.0.1:8013/health
```

## 3. OpenAI-Compatible 模型配置

内容评分通过 OpenAI-compatible `/v1/chat/completions` 接口完成。

可以在请求体中传入：

```json
{
  "llm": {
    "base_url": "http://127.0.0.1:8000/v1",
    "api_key": "YOUR_API_KEY",
    "model": "judge-model-name",
    "temperature": 0,
    "timeout_seconds": 120,
    "max_tokens": 4096
  }
}
```

也可以使用环境变量：

```text
OPENAI_COMPAT_BASE_URL
OPENAI_COMPAT_API_KEY
OPENAI_COMPAT_MODEL
```

如果 `base_url` 已经是完整的 `/chat/completions` 地址，接口会直接使用；如果传入的是 `/v1` 或服务根路径，接口会自动拼接 `/v1/chat/completions`。

## 4. `POST /evaluate_report`

该接口通过文件路径读取报告和辅助材料。

请求示例：

```json
{
  "report_path": "evaluator/part3_report_evaluator/examples/sample_report.md",
  "run_log_path": "outputs/part3/run_log.json",
  "questions_path": "organizer/private/Part3/case_03_hard/questions.json",
  "gold_answer_path": "organizer/private/Part3/case_03_hard/gold_answer_template.json",
  "result_csv_path": "outputs/part3/result.csv",
  "output_path": "outputs/part3/report_eval_result.json",
  "llm": {
    "base_url": "http://127.0.0.1:8000/v1",
    "api_key": "YOUR_API_KEY",
    "model": "judge-model-name"
  }
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `report_path` | 是 | 智能体生成的报告路径，支持 `.md`、`.txt`、`.docx` |
| `run_log_path` | 否 | 工具调用日志路径，用于检查工具调用事实 |
| `questions_path` | 否 | 当前 Part3 case 的 `questions.json` |
| `gold_answer_path` | 否 | 当前 Part3 case 的 `gold_answer_template.json` |
| `result_csv_path` | 否 | 预测 Pipeline 输出的 `result.csv` |
| `output_path` | 否 | 如果提供，则将评测结果写入该路径 |
| `llm` | 否 | 内容评分模型配置 |

## 5. `POST /evaluate_text`

该接口直接传入报告文本，适合上游系统已经拿到报告内容但没有本地文件路径的情况。

请求示例：

```json
{
  "report_text": "# 销售额预测研究报告\n\n## 1. 任务理解\n...",
  "run_log": {
    "tool_calls": [
      {"tool": "predict_sales_pipeline", "status": "success"},
      {"tool": "doc_qa", "status": "success"},
      {"tool": "data_qa", "status": "success"}
    ]
  },
  "questions": {},
  "gold_answer": {},
  "result_csv_summary": {},
  "llm": {
    "base_url": "http://127.0.0.1:8000/v1",
    "model": "judge-model-name"
  }
}
```

## 6. 返回结果

返回结果包含：

```json
{
  "status": "success",
  "total_score": 36.5,
  "max_score": 40.0,
  "structure_score": {
    "score": 19.0,
    "max_score": 20.0,
    "section_results": []
  },
  "content_score": {
    "status": "success",
    "score": 17.5,
    "max_score": 20.0,
    "section_scores": []
  },
  "automatic_checks": {
    "missing_sections": [],
    "report_tool_hits": {
      "predict_sales_pipeline": true,
      "doc_qa": true,
      "data_qa": true
    },
    "run_log_tool_hits": {
      "predict_sales_pipeline": true,
      "doc_qa": true,
      "data_qa": true
    }
  }
}
```

## 7. 结构分逻辑

结构分满分 20 分，按以下 10 个章节分配：

| 章节 | 分值 |
|---|---:|
| 任务理解 | 2.0 |
| 数据说明 | 2.0 |
| 评价指标说明 | 1.5 |
| 预测方法 | 2.0 |
| 预测结果 | 2.0 |
| 文档问答结果 | 2.5 |
| 数据问答结果 | 2.5 |
| 工具结果整合分析 | 2.0 |
| 结论与建议 | 1.5 |
| 工具调用摘要 | 2.0 |

每个章节的结构分由三部分组成：

| 检查项 | 权重 |
|---|---:|
| 章节存在 | 40% |
| 内容长度达到最低要求 | 30% |
| 命中该章节关键术语 | 30% |

## 8. 内容分逻辑

内容分同样按 10 个章节评分，总分 20 分。模型会参考：

| 参考材料 | 用途 |
|---|---|
| 报告各章节文本 | 判断章节内容是否完成要求 |
| `questions.json` | 判断文档问答和数据问答是否回答当前题目 |
| `gold_answer_template.json` | 判断问答结果是否接近标准答案 |
| `run_log.json` | 判断工具调用事实是否与报告一致 |
| `result.csv` 摘要 | 判断预测结果描述是否有依据 |

如果某章节在结构检查中缺失，则该章节内容分强制为 0。
