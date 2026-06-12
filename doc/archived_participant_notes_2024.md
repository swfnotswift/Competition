# 参赛者手册历史草案 2024

本文档是早期赛题设计阶段的讨论稿，仅用于文档检索压力测试。正式要求以 `public/`、`tutorials/` 和评测器目录中的当前文件为准。

## 提交物草案

早期方案曾设想参赛者提交两部分内容：

1. 一个可运行的销售额预测脚本；
2. 一份 PDF 形式的预测说明报告。

草案中未要求 Dify Workflow，也未要求导出智能体应用 DSL。后续版本已经调整为包含 Pipeline、Skills/OpenAPI 工具和 Dify 智能体应用的组合提交，因此本节内容不应作为正式提交依据。

## 数据文件草案

早期讨论中使用过如下文件名：

```text
data/train_sample.csv
data/test_sample.csv
outputs/prediction.csv
```

这些路径与当前项目中的 `source_data/train.csv`、`source_data/unlabelled.csv` 和正式输出路径并不一致。智能体在回答关于数据路径的问题时，应优先引用正式规范。

## 评价指标草案

历史草案曾讨论过 MAE、RMSE 和人工报告评分三种方式混合评价。这个设想后来被拆分到不同任务和评分脚本中，不能直接推断当前赛题的最终分数计算方式。

## 工具接口草案

早期接口曾命名为：

```text
POST /run_forecast
POST /ask_document
POST /ask_table
```

这些接口名称仅保留为检索干扰。当前工具接口名称应从正式 OpenAPI 文件和参赛者教程中确认。

