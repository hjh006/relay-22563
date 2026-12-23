# 来源、依赖与使用范围

本包是以 AI 辅助新写的离线编程评测题，未从生产仓库、真实调度记录、客户数据集或未获准授权的第三方工程取材。未声明人工独立创作或独占原创性。以下路径按 SHA256SUMS 逐文件落地。

| 范围 | 来源及处理 |
| --- | --- |
| README.md、task.md、RUBRIC.md、SOURCES.md | 为此题撰写的说明、接口和分档规则。 |
| starter/、solution/、verify.py、tests/ | 本题编写的执行器、参考修改、判定器、控制与生成器。数字种子为可公开的合成用例复现常量。 |
| trial/ | 独立 AI 试做的源文件与答复、对应差异和按此包复核的逐项评分。没有真实人员信息或模型私有会话。 |
| report.json、leases.csv、evidence/、FROZEN、SHA256SUMS | 在合成输入上运行或计算所得的记录与完整性索引。 |
| 运行环境 | Python 3.12 标准库，解释器及工具不随包分发。Python 许可见 https://docs.python.org/3.12/license.html 。可选的 patch、cp、cmp、sha256sum 仅用于复验，不含其源码或二进制。 |

在交付方实际拥有且可授予的权利范围内，允许接收方复制、运行、改写加工并用于合规的 AI 模型训练与评测。使用受适用法律、生成服务条款和各独立依赖许可约束。不得将受限生成输出用于开发与 OpenAI 竞争的模型，见 https://openai.com/policies/terms-of-use/ 。不授予模型本身、第三方软件或不具备的权利，不作无限制下游使用承诺。
