# 术语与单位约定（term & unit conventions）

本文件是译文核验时的参考口径，不是预制答案。翻译时按以下规则处理，脚本只做确定性检查，语义由模型负责并写入每段的 `rationale`。

## 术语锁定

- 术语表条目 `source` 必须是从源文本实际抽取出的词或短语（glossary.py 只列候选，模型确认后才 `locked: true`）。
- 一个 `source` 只对应一个 `target`，且该 `target` 在标题、摘要、正文、图注、结论中保持一致。
- 锁定后，audit.py 会检查：源段出现该 `source` 时，译文必须出现对应 `target`。
- 缩写首次出现处写全称 + 缩写，如 "surface-enhanced Raman spectroscopy (SERS)"；译文可保留缩写。
- 不写材料里没有的术语；领域标签不能作为补造术语的依据。

## 数字与单位

- 数字、单位符号原样保留；不得在翻译中增删、改写数值。
- 单位符号（如 kJ/mol、K、mmol/L、s、%、℃）默认不翻译，保持 SI/原符号。
- 仅当 task.md 明确要求翻译单位名称时，才在 `unit_maps` 中给出 "source_unit -> target_unit"，并保持数值不变。
- 数量级前缀（k、m、μ、n 等）保留。

## 引用与公式

- `[n]`、`[n,m]`、`(Author, 2020)`、`\cite{...}` 等引用标记逐字保留，不译、不改编号。
- `$...$`、`\(...\)`、`$$...$$`、`\[...\]` 公式逐字保留，不重排、不省略。

## 否定、限定与逻辑关系

- not/no/never/only/unless/although/however/rather than/without 等必须保留，不得反转或漏掉。
- 因果（because/therefore/thus）、让步（although/despite/whereas）、比较（than/versus）、条件（if/only if/unless）关系要与原文一致。
- 指代对象（it/this/these/such）需消解时，在 `rationale` 写明指代的是哪个对象，避免译文歧义。
- audit.py 的否定检查是关键词级提示，不能替代语义核对；可疑处写进 `uncertainty`。

## 未译与不确定标注

- 无法确定译法的短语：在 `uncertainty` 写明「暂译 X，可能为 Y」；不要含混略过。
- 拿不准的段落整体：`translation` 仍给出暂译，`uncertainty` 说明风险，`status` 允许 `partial`。
- 材料未说明、未报告的内容：写「材料未说明」，不写成事实。
