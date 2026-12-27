# 核验规则（check rules）

`audit.py` 对每段译文做以下确定性检查。任何一项失败，该段进入 `audit.issues`，只重译失败段。

| 检查项 | 规则 | 失败标记 |
|-|-|-|
| 段覆盖 | 译文 `seg_id` 集合必须与源段完全一致（不多不少） | `missing_translation` / `extra_segment_id` |
| 数字 | 源段与译文的数字多重集一致（忽略千分位与全角） | `number_mismatch:missing_numbers=…;extra_numbers=…` |
| 引用 | 源段每个引用标记逐字出现在译文中（全角括号先归一） | `missing_citation:<标记>` |
| 公式 | 源段每个 `$...$` 等公式逐字出现在译文中 | `missing_formula:<公式>` |
| 单位 | 源段每个「数字+单位」的单位符号出现在译文中 | `missing_unit:<符号>` |
| 锁定术语 | 源段出现锁定术语 `source` 时，译文必须出现其 `target` | `missing_locked_term:<source>-><target>` |
| 否定/限定 | 源段每个否定/限定 cue 在译文中对应出现一个中文标记 | `missing_negation:<cue>` |

## 状态判定

- `success`：`audit.issues` 为空且译文文件存在。
- `partial`：存在任何失败段、缺译文或译文文件缺失。
- `refused`：源文件缺失或无可读文字层。

## 已知边界（诚实声明，见 USAGE.md / result.json limits）

- 数字多重集检查会连带检查引用年份、图编号等数字；这是有意为之，防止篡改。
- 否定/限定检查是关键词级提示，不能证明语义等价；需要人工复核 cue 清单。
- 段落边界按抽取文本的空行切分；双栏顺序与扫描件需人工修正。
- 术语一致性只检查「锁定术语在出现段中是否出现目标词」，不自动检测「同一源术语被译成两个不同目标词」；后者靠模型遵守 one source -> one target 规则与人工复核。
