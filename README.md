# 接力时钟 · 过期回报与快照一致性

一题，编排调度器，专家级 Bug Fixing。面向离线软件评测。为了让被试独立作答，先单独复制 task.md 和 starter/。其他文件仅供验收方使用。

## 直接运行

在解压根目录执行以下命令。Linux x86-64、CPython 3.12 标准库，无需安装、网络、密钥或外部服务。建议先核清单，运行时需要临时目录和 runs/ 写权限。

```sh
sha256sum -c SHA256SUMS
python3 verify.py --all
cmp report.json runs/report.json
cmp leases.csv runs/leases.csv
python3 verify.py --all --case L01
```

全量入口逐个版本在新目录运行同一份 drive.py。第二次局部复跑会替换 runs/ 的最新结果，重新执行 --all 可恢复全量报告。根目录 report.json 和 leases.csv 保存发包前的一次完整实测。案例编号见 tests/cases.py。比对第一处差异时，路径按数组从 0 编号。状态机拒绝旧回报属于一次成功执行，不能把进程返回 0 当作业务正确。

## 复验与评分

- task.md 定义协议。starter/ 内含引擎、驱动、输入、固定种子、旧测。进入该目录执行 python3 -B drive.py < example.json 可观察缺陷。
- solution/ 收录完整修复文件和测试、说明、统一差异补丁。trial/ 保留单独上下文的原始作答与同一评分流程。将 starter/ 复制到新的目录，覆盖相应版本的 engine.py 和 test_regression.py 即可。也可用本次实测的 GNU patch 2.8 在新副本根目录执行 patch -p1 < 补丁路径。附带补丁不要求 Git。
- 另评一个受信任的完整作答副本，执行 python3 verify.py --candidate /path/to/copy。仅能改题面允许的文件。临时目录作隔离复验，**不提供操作系统安全沙箱**，请不要直接运行不可信程序。
- tests/journal.py 按领取历史、失效区间和终态事实投影，重开是恒等操作，不调用引擎。tests/cases.py 含 10 个核心案例、3 个端点案例、24 个组合和 14 条确定性长轨迹。tests/probe.py 独立测试克隆和返回值。tests/faults.py 定义单因子反例。FROZEN 校验题面、基础工程、测例、判定器和评分规则。
- RUBRIC.md 规定分值与阻断。report.json 保存每次运行的输入、命令、期望、实际、首个分歧、退出状态和测试交叉矩阵。leases.csv 按版本、案例、零基步号和任务索引，展示事件完成后的有效租约、代次、拒绝原因；到期前的租约见前一步。trial/score.md 给出可复核分数。
- evidence/commands.json 逐条对应原始输出、工作目录及返回码。combined 是标准输出与标准错误合流的原样文件，若两者均为空，记作 null 并保留空流摘要。SOURCES.md 列明来源和使用范围。SHA256SUMS 覆盖除自身外的交付文件。

## 原始快照的独立性

先保存未经过 JSON 转换的 dump，再继续执行完成事件。旧快照必须保持不变。反向检查会清空调用方拿到的容器，再查询引擎，验证调用方不能改变运行状态。两个探针都以公开接口操作，不规定快照内部键名。JSON 往返会切断别名，单独比较驱动轨迹无法检出这类浅复制错误。

可在根目录用以下命令构造浅复制对照。目录名须尚未使用。最后一条命令用来重现拒绝，退出 1。完整运行的 report.json 另有 results.shallow_dump，51 条驱动轨迹均正确，snapshot.failures 显示 test_json_clone 和 test_immutable_reply_and_independent_graph 两项断言失败，behavior_ok 为 false。七个对照中只有这一项专门检验驱动外的快照隔离。

~~~sh
cp -R starter sample-alias
python3 -B -c 'from pathlib import Path; from tests.faults import faulty; Path("sample-alias/engine.py").write_text(faulty(Path("solution/engine.py").read_text(), "shallow_dump"))'
python3 verify.py --candidate sample-alias
~~~

在 report.json 的 replay 中按编号查单例命令。每个版本的 cases 下保留输入、驱动命令和退出码。snapshot 对应临时工作副本中的 probe.py，内容与 tests/probe.py 相同。可在一份新的 starter 副本中覆盖相应引擎，复制 tests/probe.py 至该副本根目录，再运行 python3 -B -m unittest -v probe。evidence/commands.json 列出的 work-trial 和 work-reference 都从独立 starter 副本应用对应补丁生成。cmp 用于可选的字节复核。

## 使用限制

实验按题面有效输入与单写者完整快照执行。未连接真实集群、队列或数据库。这里的至多一次提交是模拟器的状态不变式，不能用来声称分布式外部副作用也已验证。
