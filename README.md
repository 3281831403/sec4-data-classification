同一列数据在两张表里被分成了不同等级，低等级那张表因此没走审批就导出了：分级必须按规则优先级从高到低匹配，冲突时取最高等级，规则必须可追踪到命中项，未命中必须有默认等级，分级结果必须稳定，批量分级各表独立。任何字段的分级不低于其命中规则中的最高等级，同一字段两次分级相同。

## 概述

本仓库实现一套按规则对表字段做数据分级的 Python 组件。字段名与规则中的模式进行匹配，匹配到的规则决定字段等级，没有匹配时需要回落到策略默认等级。

## 等级

等级从低到高依次为 PUBLIC、INTERNAL、CONFIDENTIAL、SECRET。默认等级为 INTERNAL。

## 规则

每条规则包含三个字段：

- pattern：用于匹配字段名的模式
- level：该规则给出的等级
- priority：优先级，数值越大优先级越高

规则集合可以附带策略，策略中的 default_level 指定未命中时使用的等级。

## 表结构

批量分级接收表描述列表。每张表包含 name 与 fields，还可以包含该表专用的 rules 与 policy。表与表之间互不影响。

## 使用

```python
from classify import classify, classify_batch

rules = [
    {"pattern": "email", "level": "CONFIDENTIAL", "priority": 5},
    {"pattern": "phone", "level": "SECRET", "priority": 9},
]

result = classify("contact_email", rules, {"default_level": "INTERNAL"})

tables = [
    {"name": "orders", "fields": ["email"], "rules": rules},
    {"name": "exports", "fields": ["phone"], "rules": rules},
]
batch = classify_batch(tables, rules)
```

## 测试

```bash
python -m pytest tests -q
```

## 字段表

| 字段 | 取值 |
| --- | --- |
| 所属领域 | 安全 |
| 子方向 | 漏洞检测与攻防 |
| 任务类型 | Bugfix |
| 语言/框架 | Python 3, pytest |
| 环境可复现等级 | 无外部依赖 |

