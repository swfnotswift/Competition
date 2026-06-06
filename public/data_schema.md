# Data Schema

## 1. 背景说明

本赛题使用 Rossmann 门店历史销售数据，任务目标是根据门店、日期、促销、节假日、竞争门店、门店属性等信息，预测指定门店在未来日期的销售额。

---

## 2. 文件说明

### 2.1 train.csv

`train.csv` 是带标签的训练数据文件，包含历史门店销售记录和真实销售额。

字段包括：

```text
Id
Store
DayOfWeek
Date
Open
Promo
StateHoliday
SchoolHoliday
StoreType
Assortment
CompetitionDistance
CompetitionOpenSinceMonth
CompetitionOpenSinceYear
Promo2
Promo2SinceWeek
Promo2SinceYear
PromoInterval
Sales
```

其中：

```text
Sales
```

是预测目标字段。

### 2.2 unlabelled.csv

`unlabelled.csv` 是待预测数据文件，不包含真实销售额标签。

字段包括：

```text
Id
Store
DayOfWeek
Date
Open
Promo
StateHoliday
SchoolHoliday
StoreType
Assortment
CompetitionDistance
CompetitionOpenSinceMonth
CompetitionOpenSinceYear
Promo2
Promo2SinceWeek
Promo2SinceYear
PromoInterval
```

参赛者需要对 `unlabelled.csv` 中每一条样本预测 `Sales`。

### 2.3 result.csv

`result.csv` 是参赛者最终需要生成的预测结果文件。

字段包括：

```text
Id
Sales
```

示例：

```csv
Id,Sales
1,4202.0
2,4926.0
3,8074.0
```

要求：

1. `Id` 必须与 `unlabelled.csv` 中的 `Id` 一一对应。
2. `Sales` 为预测销售额。
3. `Sales` 必须为非负数。
4. 不得添加其他额外字段。
5. 不得改变样本顺序。

---

## 3. 字段总览

| 字段名 | 出现文件 | 类型建议 | 是否为目标字段 | 说明 |
|---|---|---|---|---|
| Id | train.csv, unlabelled.csv, result.csv | integer | 否 | 样本唯一编号 |
| Store | train.csv, unlabelled.csv | integer/category | 否 | 门店编号 |
| DayOfWeek | train.csv, unlabelled.csv | integer/category | 否 | 星期字段 |
| Date | train.csv, unlabelled.csv | date/string | 否 | 日期字段 |
| Open | train.csv, unlabelled.csv | integer/category | 否 | 门店是否营业 |
| Promo | train.csv, unlabelled.csv | integer/category | 否 | 是否普通促销 |
| StateHoliday | train.csv, unlabelled.csv | category/string | 否 | 州假日类型 |
| SchoolHoliday | train.csv, unlabelled.csv | integer/category | 否 | 是否学校假期 |
| StoreType | train.csv, unlabelled.csv | category/string | 否 | 门店类型 |
| Assortment | train.csv, unlabelled.csv | category/string | 否 | 商品组合类型 |
| CompetitionDistance | train.csv, unlabelled.csv | float | 否 | 最近竞争门店距离 |
| CompetitionOpenSinceMonth | train.csv, unlabelled.csv | float/integer | 否 | 最近竞争门店开业月份 |
| CompetitionOpenSinceYear | train.csv, unlabelled.csv | float/integer | 否 | 最近竞争门店开业年份 |
| Promo2 | train.csv, unlabelled.csv | integer/category | 否 | 是否参与连续促销 |
| Promo2SinceWeek | train.csv, unlabelled.csv | float/integer | 否 | 连续促销开始周 |
| Promo2SinceYear | train.csv, unlabelled.csv | float/integer | 否 | 连续促销开始年份 |
| PromoInterval | train.csv, unlabelled.csv | category/string | 否 | 连续促销月份区间 |
| Sales | train.csv, result.csv | float | 是 | 销售额 |

---

## 4. 字段详细说明

### 4.1 Id

`Id` 表示每一条样本的唯一编号。

在 `result.csv` 中，参赛者需要保留该字段，并为每个 `Id` 输出对应的预测销售额。

### 4.2 Store

`Store` 表示门店编号。

### 4.3 DayOfWeek

`DayOfWeek` 表示当前日期是一周中的第几天。


### 4.4 Date

`Date` 表示当前样本对应的日期。

### 4.5 Open

`Open` 表示门店当天是否营业。

取值含义：

```text
0 = 门店关闭
1 = 门店营业
```

通常情况下，门店关闭时销售额应为 0。

### 4.6 Promo

`Promo` 表示门店当天是否进行普通促销活动。

取值含义：

```text
0 = 没有促销
1 = 有促销
```

### 4.7 StateHoliday

`StateHoliday` 表示当前日期是否为州假日。

取值含义：

```text
0 = 不是州假日
a = 公共假日
b = 复活节假期
c = 圣诞节
```

### 4.8 SchoolHoliday

`SchoolHoliday` 表示当前日期是否受到学校假期影响。

取值含义：

```text
0 = 非学校假期
1 = 学校假期
```

### 4.9 StoreType

`StoreType` 表示门店类型。

可能取值包括：

```text
a
b
c
d
```

不同类型门店可能具有不同的经营模式和销售规律。

### 4.10 Assortment

`Assortment` 表示门店商品组合类型。

取值含义：

```text
a = basic，基础商品组合
b = extra，额外商品组合
c = extended，扩展商品组合
```

### 4.11 CompetitionDistance

`CompetitionDistance` 表示当前门店到最近竞争门店的距离，单位为米。

### 4.12 CompetitionOpenSinceMonth

`CompetitionOpenSinceMonth` 表示最近竞争门店大约开业的月份。


### 4.13 CompetitionOpenSinceYear

`CompetitionOpenSinceYear` 表示最近竞争门店大约开业的年份。


### 4.14 Promo2

`Promo2` 表示门店是否参与连续促销活动。

取值含义：

```text
0 = 未参与连续促销
1 = 参与连续促销
```

### 4.15 Promo2SinceWeek

`Promo2SinceWeek` 表示门店开始参与连续促销活动的日历周。


### 4.16 Promo2SinceYear

`Promo2SinceYear` 表示门店开始参与连续促销活动的年份。


### 4.17 PromoInterval

`PromoInterval` 表示连续促销活动重新开始的月份区间。

示例：

```text
Jan,Apr,Jul,Oct
```

表示该门店的连续促销活动会在每年的 1 月、4 月、7 月和 10 月重新开始。


### 4.18 Sales

`Sales` 表示某一门店在某一天的销售额，是本赛题的预测目标字段。

在 `train.csv` 中，`Sales` 字段已给出，可用于模型训练。

在 `unlabelled.csv` 中，`Sales` 字段不可见，参赛者需要预测该字段。
