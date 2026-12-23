# 迟到的成功回报 | 编排调度器缺陷修复

一个离线构建调度器在收到迟到回报后，可能把新执行器的作业关掉，或者在恢复后重复推送下游。保留现有接口，修复执行代次、时间边界及持久化语义。提供可复现实验和回归测试，说明缺陷根因和你的修复为什么在重开后仍成立。不得引入第三方依赖或读取外部状态。

## 开工与提交

在 starter/ 下运行 python3 -B -m unittest discover -v 和 python3 -B drive.py < example.json。仅允许改 engine.py，可新增一个 test_regression.py（unittest）。可以另在 starter/ 同级的 response.md 写简短修复说明。解释器 Python 3.12。保留 LeaseBook(parents)、step(row) 和 dump()、LeaseBook.load(blob)。drive.py 不可改。构造后不改调用者输入，多个实例不得共享状态。输出必须为普通 JSON 数据，不能共享将被后续修改的内部对象。

## 确定性契约

输入含 parents（字符串任务名到直接父任务名数组，顺序任意的无环图）、events（按非降序整数拍 t 列出的数组）。仅考有效格式，任务均存在，父边无重复，正整数租期，执行号为正整数，执行者与产物名为非空区分大小写字符串。最大 32 个节点，300 条事件，时间可跳至 10^12。同刻严格按输入顺序。step 每次先令所有处于 running 且 until <= t 的任务转回 ready，保留历史最大尝试号，清空持有人、到期值。租期半开，恰在到期点的续期或完成已晚。无逐拍补发。初始根 ready，其余 blocked，尝试号从 0 开始。

| 事件 | 转移与回执 |
| --- | --- |
| [t,"take",job,worker,ttl] | 只允许 ready，尝试号加 1，进入 running，until=t+ttl，回执 taken，否则按下述优先级拒绝。不同任务的编号相互独立。 |
| [t,"renew",job,worker,n,ttl] | 只允许当前有效的持有人与代次。until=max(until,t+ttl)，回执 renewed。 |
| [t,"finish",job,worker,n,artifact] | 同上。转 done，清空 worker/until，保留 n，向 commits 追加 [job,n,artifact]。直接子任务若仍 blocked 且全部父任务 done，则按任务名升序转 ready 并向 released 依次追加子任务名。根初始就绪、超时重派均不记 released。回执 committed。 |
| [t,"cancel",job] | 任一非终态转 cancelled，清空 worker/until，保留代次。无级联，依赖被取消任务的子任务不得自动就绪。回执 cancelled。 |
| [t,"tick"] | 仅推进，回执 tick。 |
| [t,"reopen"] | 先推进，回执 reopened。驱动随后将 dump 的 JSON 往返载入全新实例，输出和未来行为必须连续。 |

拒绝规则按优先级，除先行过期结算外不得产生副作用。done 或 cancelled 拒绝所有任务操作并返回 terminal（含完全相同的重复成功）。take 在其他非 ready 任务返回 busy。对于 renew 或 finish，依次检查 n 是否不等于当前历史最大号（stale），不是 running（inactive），worker 不相同（wrong_worker）。同一 worker 再领也必须区分代次。

每步返回 {"at": t, "code": 回执, "jobs": {名: [状态,尝试号,worker或null,until或null]}, "commits": 累积提交数组, "released": 累积唤醒数组}。dump() 返回可 JSON 编码的完整状态，load 是类方法，恢复可多次克隆，不能靠进程全局缓存。drive.py 标准输出是一条 JSON 数组，退出 0。事件之间可任意快照、重开，不考写入一半的崩溃或网络事务。

## 必须解决的反例

A 的首次租期在第 5 拍终止，同名 worker 在第 6 拍再领，7 拍报告旧代次应为 stale，B 仍 blocked，第 8 拍第二次尝试有效提交后 B 才就绪。重复完成或重开均不能再次唤醒。构造还包含汇聚、同刻到期、取消、持有者不符的测试。请以可读的局部改动修复，禁止修改验收器或特判样例。
