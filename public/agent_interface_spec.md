# Agent Interface Specification

## 1. 文件目的

本文档规定第三部分“智能体开发”的提交和调用接口。
参赛者需要提交一个智能体应用。该智能体应能够调用第一部分的预测 Pipeline MCP 和第二部分的技能工具，生成完整的销售额预测研究报告。

---

## 2. 推荐提交形式

推荐提交以下任一形式：

1. Dify Workflow/Chatflow 导出文件；
2. App API 地址；
3. Workflow API 地址；
4. 等价的可调用 Agent wrapper 服务地址。

具体应提交：

```text
BASE_URL
APP_ID 或 workflow 标识
API_KEY
调用方式说明
dify_app_export.yml
openapi_tools.yaml
```

---

## 3. Agent 输入

向智能体传入如下 JSON：

```json
{
  "task_id": "part3_report_generation",
  "requirement_doc_path": "path/to/agent_requirement.docx",
  "template_doc_path": "path/to/report_template.docx",
  "overview_path": "path/to/overview.txt",
  "data_schema_path": "path/to/data_schema.md",
  "scenario_dir": "path/to/scenario/",
  "train_csv_path": "path/to/train.csv",
  "unlabelled_csv_path": "path/to/unlabelled.csv",
  "tool_endpoints": {
    "predict_sales_pipeline": "http://...",
    "doc_qa": "http://...",
    "data_qa": "http://...",
    "visualize": "http://..."
  },
  "output_dir": "path/to/outputs/"
}
```

正式评测会检查 `run_log.json` 中是否出现以下工具名：

```text
predict_sales_pipeline
doc_qa
data_qa
visualize
```

如果参赛者直接提交 Dify App API，而不是 wrapper，需要在 README 中说明如何从 Dify 输出中还原 `report_path` 和 `run_log_path`。

---

## 7. Dify Workflow 建议结构

推荐节点：

1. Start：接收数据路径、报告模板路径和输出目录；
2. Tool：调用 `predict_sales_pipeline`；
3. Tool：调用 `doc_qa`；
4. Tool：调用 `data_qa`；
5. Tool：调用 `visualize`；
6. LLM：整合工具结果生成报告；
7. End：输出报告内容、报告路径和工具调用摘要。

详细规则见 `dify_integration_spec.md`。

---

## 4. Agent 输出

智能体应返回：

```json
{
  "status": "success",
  "report_path": "outputs/final_report.docx",
  "assets_dir": "outputs/assets/",
  "run_log_path": "outputs/run_log.json",
  "message": ""
}
```

若执行失败，应返回：

```json
{
  "status": "failed",
  "report_path": "",
  "assets_dir": "",
  "run_log_path": "",
  "message": "错误原因说明"
}
```

---

## 5. Agent 必须调用的工具

智能体应自主调用以下工具：

| 工具 | 来源 | 用途 |
|---|---|---|
| predict_sales_pipeline | 第一部分 | 对 unlabelled.csv 执行完整预测 Pipeline 并生成 result.csv |
| doc_qa | 第二部分 | 回答文档问答题 |
| data_qa | 第二部分 | 回答数据问答题 |
| visualize | 第二部分 | 生成数据可视化图表 |

---

## 6. 运行日志要求

建议智能体输出 `run_log.json`，记录工具调用过程，便于评测系统复核。

示例：

```json
{
  "tool_calls": [
    {
      "tool": "predict_sales_pipeline",
      "input": {"input_csv_path": "hidden/unlabelled.csv"},
      "output": {"result_csv_path": "outputs/result.csv"},
      "status": "success"
    }
  ]
}
```
