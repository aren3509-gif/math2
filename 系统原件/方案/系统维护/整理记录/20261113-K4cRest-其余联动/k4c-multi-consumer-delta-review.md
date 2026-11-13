# K4c多元实际消费者增量核查

结论：未通过，发现两项S2旧段号动作遗漏。初审原报告保持不动，本记录不代表最终raw重绑。

- MULTI-DELTA-01 `系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json` `/tasks/40/minuteBreakdown/3/action`：仍要求独立完成现行核答第3段，但当前最高优先核答只有2段；实际S2执行代码将minuteBreakdown原样返回教师卡。 修法：原3个动作槽及各3分钟不变，改为明确的合法全域反例与选项排除、单选结论、折线一般证明及回核，不再引用不存在段号。

- MULTI-DELTA-02 `系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json` `/tasks/129/minuteBreakdown/1..3/action`：动作仍只引用旧核答第1—3段。现核答已重排为6段，前3只到正则条件与驻点，隐式二阶简化、Hessian判别与极值在第4—6段；动作表和完整任务输出分叉。 修法：保留现3个动作槽和分钟，将动作明确分为正则分支/隐导求全驻点并回原式、从一次关系再求二阶并列判别、极值及否定结论核全；不按新段数扩分钟。

- 实际读取S2任务20型minuteBreakdown和完整输出，发现两项旧段号遗漏；S2训练执行.py:1034实际直接返回minuteBreakdown，非纯文档问题。
- 递归采集非历史活跃JSON中本章361个requiredOutputs/section/ordinaryFailureReturn等对象；20种ordinaryFailureReturn去重内容与当前本题来源一致。
- 概念section去重为现行D15-concept-01、D15-concept-02及偏导与全微分标题，未发现改名后旧标题。相关公开支持仍有2018Q13第30天第7序真实完成后才可用的门槛，未见迟到前置回流。
- 本章实际对象中未发现preparedText字段；preparedSteps仍按已核现行路线。没有以不存在的字段声称已跑。
- 复验parts.requiredOutputs某些仍存完整原问句，但已结合T3运行逻辑检查：originalQuestionRequiredOutputs是追溯，局部actualRequiredOutputs/currentTask/localScopeExactQuote另约束，不能据追溯句直接判要求重求完整题。给定驻点复验的localRepairFirstAction明确不重求，未加新问题。
- T4 V01完整任务requiredOutputs及minuteBreakdown现行逐点判别内容合法，V03 S2乘数法和可行增量动作已更新，D12仅2016Q06合法选择题用测试点，没有回流到2019Q11/2022Q04/2022Q20P01。
- 集成树28个数学主源steps/firstAction/conditions/checks/typeFramework/why与初审投影完全一致，不重复审不变数学。
