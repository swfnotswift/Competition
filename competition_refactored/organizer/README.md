# 出题方材料

本目录只描述和保存赛题材料，不包含评测程序。

## public

可用于生成参赛者材料包：

- `public/`：接口规范和评分规则；
- `source_data/`：公开训练数据和调试输入；
- `report_requirements/`：报告要求与模板；
- `test/`：公开调试题；
- `supplementary_materials/`：输入示例；
- `dify_support/`：基线选手服务和 OpenAPI 示例。

## private

仅供出题方评测环境使用：

- `hidden/label.csv`：Part 1 真实标签；
- `scenario/`：Part 2 正式 case；
- `gold_answers.json`：数据问答标准答案；
- `Part3/`：报告评测使用的问答上下文和标准答案。

不要直接发布整个 `organizer/`。发布时只选择 `organizer/public/` 中明确需要的内容。

## config

`folder_evaluation.json` 是固定答案文件夹评分的权威路径与评分参数配置。路径均相对于 `competition_refactored/` 根目录。

