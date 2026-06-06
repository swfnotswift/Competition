# Skill / MCP Interface Specification

## Dify/OpenAPI 接入补充

第二部分工具必须能够被 Dify 作为 OpenAPI 外部工具调用。正式评测按 HTTP 接口调用，Dify 应用也通过同一套接口调用。

必需工具如下：

| 能力 | HTTP Path | operationId |
|---|---|---|
| 文档问答 | `/doc_qa` | `doc_qa` |
| 数据问答 | `/data_qa` | `data_qa` |
| 数据可视化 | `/visualize` | `visualize` |

参考实现：

```text
dify_support/baseline_service.py
dify_support/openapi_tools.yaml
```

所有工具响应建议包含：

```json
{
  "status": "success",
  "message": ""
}
```

失败时必须返回 `status=failed` 和可读的 `message`。

## 1. 文件目的

本文档规定第二部分“技能开发”的工具接口要求。

参赛者需要开发可调用的 Skills 或 MCP 工具，用于完成以下三类任务：

1. 文档问答；
2. 数据问答；
3. 数据可视化。

这些工具既用于第二部分独立评测，也会在第三部分中被智能体调用，用于生成完整研究报告。

---

## 2. 工具总览

建议参赛者至少暴露以下三个工具：

```text
doc_qa
data_qa
visualize
```

如果参赛者使用其他工具名称，需要在提交说明中明确说明对应关系。

---

## 3. 文档问答工具：doc_qa

### 3.1 功能

`doc_qa` 用于根据赛题提供的文本语料回答问题。
工具需要能够从语料中检索与问题相关的内容，并给出准确回答。

### 3.2 输入格式

```json
{
  "question": "当前竞赛的评价指标是什么？",
  "corpus_dir": "corpus/"
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| question | string | 是 | 用户问题 |
| corpus_dir | string | 是 | 文档语料目录 |

### 3.3 输出格式

```json
{
  "answer": "本赛题第一部分使用 RMSPE 作为预测评价指标，RMSPE 越低表示预测效果越好。",
  "evidence": [
    {
      "source": "overview.txt",
      "text": "本赛题第一部分销售额预测任务使用 RMSPE 作为预测评价指标。"
    }
  ],
  "status": "success",
  "message": ""
}
```

### 3.4 重点考察

1. 是否回答当前赛题，而不是干扰文档中的其他任务；
2. 是否能给出准确答案；
3. 是否能提供有效依据；
4. 是否能处理多文档语料；
5. 是否没有编造文档中不存在的信息。

---

## 4. 数据问答工具：data_qa

### 4.1 功能

`data_qa` 用于根据结构化数据回答统计分析类问题。

例如：

```text
训练集中销售额最大的是哪一天？
Promo=1 和 Promo=0 的平均销售额分别是多少？
哪个门店总销售额最高？
```

### 4.2 输入格式

```json
{
  "question": "训练集中销售额最大的一条样本是哪一天，销售额是多少？",
  "csv_path": "path/to/xx.csv"
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| question | string | 是 | 数据分析问题 |
| csv_path | string | 是 | 待分析 CSV 文件路径 |

### 4.3 输出格式

```json
{
  "answer": "训练集中销售额最大的一条样本出现在 2015-06-19，Store 为 4，Sales 为 9686。",
  "calculation": "读取 train.csv 后按 Sales 字段取最大值，并返回对应 Id、Store、Date、Sales。",
  "result": {
    "Id": 4,
    "Store": 4,
    "Date": "2015-06-19",
    "Sales": 9686
  },
  "status": "success",
  "message": ""
}
```

### 4.4 重点考察

1. 是否正确读取指定 CSV；
2. 是否使用正确字段；
3. 统计结果是否准确；
4. 是否说明计算过程；
5. 输出是否结构化、可复核。

---

## 5. 数据可视化工具：visualize

### 5.1 功能

`visualize` 用于根据给定问题生成图表。

例如：

```text
绘制 Sales 分布直方图。
绘制不同 StoreType 的平均销售额柱状图。
绘制 StoreType 与 Assortment 组合的平均 Sales 热力图。
```

### 5.2 输入格式

```json
{
  "question": "绘制 Sales 分布直方图。",
  "csv_path": "path/to/xx.csv",
  "output_dir": "path/to/charts/"
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| question | string | 是 | 可视化需求 |
| csv_path | string | 是 | 数据文件路径 |
| output_dir | string | 是 | 图表输出目录 |

### 5.3 输出格式

```json
{
  "chart_path": "outputs/charts/sales_distribution.png",
  "chart_type": "histogram",
  "used_fields": ["Sales"],
  "description": "该图展示了训练集中 Sales 的分布情况。",
  "status": "success",
  "message": ""
}
```

### 5.4 可视化要求

应满足：

1. 图类型与题目要求一致；
2. 使用字段正确；
3. 图应包含标题；
4. 坐标轴含义清晰；
5. 图像文件应能被评测系统读取；
6. 说明应与图内容一致。

---

## 6. 错误处理

若工具执行失败，应返回统一格式：

```json
{
  "status": "failed",
  "message": "错误原因说明"
}
```

常见错误包括：

```text
文件路径不存在
CSV 字段缺失
问题无法解析
图生成失败
输出目录不可写
...
```
