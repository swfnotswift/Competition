# Sales Forecasting Pipeline MCP Specification

## 1. 文件目的

本文档规定第一部分“预测 Pipeline 开发与发布”的 MCP 工具接口。

本赛题评测系统调用的不是单独的模型文件，而是完整的销售额预测 Pipeline。

预测 Pipeline MCP 必须能够接收原始 `unlabelled.csv`，并在内部自动完成数据读取、数据清理、特征工程、模型加载、预测推理、结果后处理和文件导出。

---

## 2. 核心原则

### 2.1 封装对象是 Pipeline

参赛者提交的 MCP 工具不应只封装模型预测函数。 MCP 工具必须囊括完整推理流程：

```text
input： unlabelled.csv
↓
字段校验
↓
数据清理
↓
缺失值处理
↓
特征工程
↓
模型加载
↓
预测推理
↓
后处理
↓
output： result.csv
```

### 2.2 评测系统只提供原始输入文件

评测系统只会向 MCP 工具提供原始 `unlabelled.csv` 文件路径或等价输入。

参赛者必须在 Pipeline MCP 内部自行完成全部必要处理。

---

## 3. MCP 工具名称

建议工具名称为：

```text
predict_sales_pipeline
```

若参赛者使用其他名称，需要在提交说明中明确标注对应的工具名称和调用方式。

---

## 4. 工具功能

`predict_sales_pipeline` 工具应完成以下功能：

1. 读取输入的 `unlabelled.csv`。
2. 校验必要字段是否存在。
3. 执行缺失值处理。
4. 执行特征工程。
5. 加载训练完成的模型文件。
6. 执行销售额预测。
7. 对预测结果进行必要后处理。
8. 生成标准格式的 `result.csv`。
9. 返回预测结果文件路径和执行状态。

---

## 5. HTTP/OpenAPI 标准输入格式

为了便于 Dify 通过 OpenAPI 工具调用，正式评测统一使用 HTTP JSON 输入。

推荐输入格式如下：

```json
{
  "input_csv_path": "path/to/unlabelled.csv",
  "output_dir": "path/to/output_dir",
  "train_csv_path": "path/to/train.csv"
}
```

字段说明：

| 字段              | 类型 | 必填 | 说明                      |
|-----------------|---|---|-------------------------|
| input_csv_path  | string | 是 | 待预测 unlabelled.csv 文件路径 |
| output_dir | string | 是 | result.csv 输出目录         |
| train_csv_path | string | 否 | 训练数据路径。正式评测可按需传入 |

兼容说明：早期文档中出现过 `input_path` 和 `output_dir_path`。参赛者工具可以兼容这些字段，但正式评测以 `input_csv_path` 和 `output_dir` 为准。

---

## 6. HTTP/OpenAPI 标准输出格式

推荐输出格式如下：

```json
{
  "status": "success",
  "result_csv_path": "output_dir/result.csv",
  "row_count": 41088,
  "message": ""
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| status | string | 是 | 执行状态，建议为 success 或 failed |
| result_csv_path | string | 是 | 预测结果文件路径 |
| row_count | integer | 是 | 输出结果行数 |
| message | string | 否 | 错误信息或补充说明 |

若执行失败，应返回：

```json
{
  "status": "failed",
  "result_csv_path": "",
  "row_count": 0,
  "message": "错误原因说明"
}
```

兼容说明：早期文档中出现过 `result_path`。参赛者工具可以额外返回该字段，但正式评测优先读取 `result_csv_path`。

---

## 7. result.csv 格式要求

Pipeline MCP 生成的 `result.csv` 必须包含以下两列：

```csv
Id,Sales
1,4202.0
2,4926.0
3,8074.0
```

格式要求：

1. 必须包含表头 `Id,Sales`。
2. `Id` 必须与输入 `unlabelled.csv` 中的 `Id` 一一对应。
3. 输出行数必须与输入样本数一致。
4. 不得改变输入样本顺序。
5. `Sales` 必须为数值。
6. `Sales` 必须为非负数。
7. 不得输出额外列。

---

## 8. Dify 接入要求

参赛者应在 OpenAPI 文件中暴露：

```text
POST /predict_sales_pipeline
operationId: predict_sales_pipeline
```

参考文件：

```text
dify_support/openapi_tools.yaml
dify_support/baseline_service.py
```

Dify 在 Docker Desktop 中运行、工具服务在宿主机运行时，OpenAPI server URL 推荐使用：

```text
http://host.docker.internal:8001
```
