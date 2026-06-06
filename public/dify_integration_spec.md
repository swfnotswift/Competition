# Dify Integration Specification

## 1. 目标

本文档规定本赛题在 Dify 平台中的标准实现方式。参赛者可以自由提升模型、工具和提示词质量，但必须保持评测接口稳定。

标准链路如下：

```text
Dify Workflow / Chatflow
  -> OpenAPI Tool: predict_sales_pipeline
  -> OpenAPI Tool: doc_qa
  -> OpenAPI Tool: data_qa
  -> OpenAPI Tool: visualize
  -> final report + run_log
```

## 2. Dify 应用类型

推荐使用 Dify `Workflow` 或 `Chatflow` 应用。

正式提交必须包含：

1. Dify 应用导出文件，建议命名为 `dify_app_export.yml`；
2. OpenAPI 工具定义文件，建议命名为 `openapi_tools.yaml`；
3. 工具服务代码或 Docker 镜像；
4. 工具服务启动说明；
5. App API 调用说明；
6. 一份能够复现最终输出的运行说明。

## 3. 工具接入方式

本赛题统一采用 HTTP/OpenAPI 工具作为 Dify 外部工具接入方式。

参考实现位于：

```text
dify_support/baseline_service.py
dify_support/openapi_tools.yaml
```

Dify 在 Docker Desktop 中运行、工具服务在宿主机运行时，OpenAPI server URL 应使用：

```text
http://host.docker.internal:8001
```

若 Dify 与工具服务都运行在同一非 Docker 环境，可使用：

```text
http://127.0.0.1:8001
```

## 4. 必需工具

参赛者最终工具服务必须暴露以下接口：

| 工具 | HTTP Path | Dify operationId | 用途 |
|---|---|---|---|
| 预测 Pipeline | `/predict_sales_pipeline` | `predict_sales_pipeline` | 输入 unlabelled.csv，输出 result.csv |
| 文档问答 | `/doc_qa` | `doc_qa` | 基于赛题文档回答问题 |
| 数据问答 | `/data_qa` | `data_qa` | 基于 CSV 数据回答统计问题 |
| 数据可视化 | `/visualize` | `visualize` | 生成图表文件 |

可选接口：

| 工具 | HTTP Path | 用途 |
|---|---|---|
| Mock/Wrapper Agent | `/generate_report_mock` | 仅用于本地验收或评测包装，不作为正式参赛能力加分项 |

## 5. 文件路径约定

评测器会传入评测环境中的文件路径。工具服务应能够读取这些路径并写入输出目录。

标准字段：

```json
{
  "input_csv_path": "hidden/unlabelled.csv",
  "output_dir": "outputs/part1",
  "train_csv_path": "source_data/train.csv"
}
```

为了兼容早期文档，工具服务可以额外接受：

```json
{
  "input_path": "hidden/unlabelled.csv",
  "output_dir_path": "outputs/part1"
}
```

正式评测以 `input_csv_path`、`output_dir`、`result_csv_path` 为标准字段。

## 6. Dify 智能体输出要求

Dify 应用最终应输出结构化信息，至少能被评测器解析到：

```json
{
  "status": "success",
  "report_path": "outputs/part3/final_report.md",
  "assets_dir": "outputs/part3/assets",
  "run_log_path": "outputs/part3/run_log.json",
  "message": ""
}
```

如果 Dify 直接输出自然语言报告，参赛者需要额外提供一个轻量 wrapper，将 Dify 输出保存为 `report_path`，并记录 `run_log_path`。

## 7. 运行日志要求

`run_log.json` 至少应包含工具调用摘要：

```json
{
  "tool_calls": [
    {
      "tool": "predict_sales_pipeline",
      "status": "success",
      "input": {},
      "output": {}
    },
    {
      "tool": "doc_qa",
      "status": "success"
    },
    {
      "tool": "data_qa",
      "status": "success"
    },
    {
      "tool": "visualize",
      "status": "success"
    }
  ]
}
```

评测器会检查这些工具名是否出现。最终分数仍以评分细则和人工/LLM 复核为准。

## 8. 本地验收

出题方和参赛者都可以先运行 baseline 验收：

```powershell
cd Competition
python dify_support/smoke_test.py
```

该脚本不需要 Dify API Key，主要验证工具服务、OpenAPI 定义和 Part 1 评测链路是否完备。

完整 Dify 验收需要额外完成：

1. 启动 Dify；
2. 导入 `openapi_tools.yaml`；
3. 创建或导入 Dify Workflow/Chatflow；
4. 配置模型供应商；
5. 发布 App API；
6. 用评测器调用 App API 或参赛者提供的 wrapper。
