# examples/minimal —— 合成自测示例（不是官方案例）

本目录是一段**合成文本**，仅用于 `scripts/run_example.py` 的端到端自测。它不是真实论文，
也不是官方案例或预制答案；正式案例由评测平台提供，本目录内容不得被当作正式案例结果提交。

## 文件

- `source.txt`：合成英文段落，含数字、单位、引用标记、公式、否定/限定词与重复术语。
- `case.json`：合成的 `case_id=example-minimal`，含一个示例 `output_contract` 字段。
- `glossary.json`：合成术语表（锁定 `binding affinity→结合亲和力` 等），作为参考口径。
- `translation.json`：合成参考译文，供自测对比，不冒充正式结果。

## 自测内容

`scripts/run_example.py` 会验证：

1. 完整流水线（prepare → segment → glossary → audit → build → validate）可运行；
2. 正确译文通过全部核验（`audit.issues == 0`、`status == success`）；
3. 篡改译文（删掉数字 `0.8`、把锁定术语 `结合亲和力` 换成 `绑定亲和力`）能被 `audit.py` 抓出。
