# D24-retest-01 教师核答与反馈

教师专用。先读原答；以下来源仅在本次提交后使用。

## 本槽先判唯一分支

D22薄片本例未教完，或D23薄片有帮助/关键过程未恢复时，不发送下面默认驻点净题，整槽替换为 SELF-D22-LAMINA-01。
该分支只发送 [独立净题](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/N1训练与补救/复验净题/SELF-D22-LAMINA-01.md)；教师核答为 [SELF-D22-LAMINA-01.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/N1训练与补救/复验核答/SELF-D22-LAMINA-01.md)；具体最早断点返回动作：[20261107-M1-D22质心复验定向置换.md](D:/ChatGPT/数二手册/带学系统/方案/系统维护/整理记录/20261107-M1-D22质心复验定向置换.md) 中“触发、时间与失败返回”。
本槽分配：4分钟补最早断点、6分钟重建、2分钟反馈，未实测；需要更多解释时不虚称独立完成；代价：本日2020Q17检查取消；原D18和D30复验保留。两个任务不得同计。

## M2-2020-Q17-WHOLE

身份：局部定向短检；即使该段正确，也不授完整原问保持。

完整净题：[M2-2020-Q17.md](D:/ChatGPT/数二手册/带学系统/资料/课堂题面/按当课释放/M2-2020-Q17.md)；当前规范核答：[M2-2020-Q17.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2020-Q17.md)。

本问所求：求二元函数f(x,y)=x³+8y³−xy的极值。

判断时必须核：本次驻点已给，只对给定点逐点列二阶A、B、C和判别式，原式核极小值−1/216；不把给定驻点当自主求得，不授整题保持。

最早断点对应材料：[M2-2020-Q17.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2020-Q17.md)中的本原问“为什么先这样做/第一动作/有效步骤”；先核下列实际动作，不重开全科诊断。

教师定位原句：本次驻点已给，不重求驻点。先对原函数求二阶偏导并分别代入两个给定点，核判别式与局部类型，再代回原函数求极小值。

具体条件：定义域未另限制；驻点不自动是极值点

若使用本题起笔、方法或中间量补救，记录该部分受助；撤掉新提示后再完成本次指定片段。不能把当场订正当作异日保持。

## 失败、超时与暂停

漏答：保留正确部分，只把未交原问列为未完成。合法异解：按原条件、完整所求与每步合法性核，不按参考步骤逐字匹配。模糊手写：只核影响判断的那个符号，确认前不判数学错。

没有余下时间时在最后成立的一步暂停，保存原答、最近帮助、未交输出和下一动作；具体槽以逐日执行事件.json中本事件的N1FailureRouting及顶层N1ReviewAllocation 为准。本页不额外占用保持、休息或另一道原问的分钟。

当前预算路由：{"primary": [{"eventId": "D24-repair-01", "capacityMinutes": 60, "use": "同日所有失败共用一次；先处理阻断后继的最早原因，再回原问一段"}], "nextCandidateEventIds": ["D26-paper_teach-01"], "bindingRequired": ["原问或自编材料ID", "原答最早断点", "本次必要解释与重建范围", "估计分钟", "实际占用事件及被置换的原问/子范围"], "exhausted": "原槽不足先停止真正依赖任务；调用列明下一候选前核真实剩余及占用，未获容量保留未安排，不以写入候选算闭合。", "singleAllocationLedgerRequired": true, "sameDayWholeTaskReplacementCandidates": [{"eventId": "D24-question-05", "rangeIds": ["M2-2016-Q20-WHOLE"], "releasedMinutes": 25, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 25, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 25, "returnScopeRangeIds": ["M2-2016-Q20-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}, {"eventId": "D24-question-06", "rangeIds": ["M2-2023-Q12-WHOLE"], "releasedMinutes": 10, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 10, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 10, "returnScopeRangeIds": ["M2-2023-Q12-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}], "actualFitBeforeAllocation": "先依据真实最早断点估计必要讲解、同范围重建与反馈的分钟，只在实际剩余量足够时占用；一次占槽登记，容量数字不代表整题已能完成。", "nextCandidatePairedAllocation": {"triggerEventId": "D26-paper_teach-01", "requiredCompanionEventId": "D26-paper_rebuild-01", "allocationPath": "N1ReviewAllocation", "condition": "不是借用空闲66分钟；按当天实际3/4/5小时分支与已占用量，为同一具体范围成对分配必要讲解和重建反馈，列明被挤前卷原问/子范围及未获容量。"}, "taskSpecificConditionalReturn": {"materialId": "SELF-D22-LAMINA-01", "eventId": "D24-retest-01", "minutes": 12, "condition": "D22薄片本例未教完，或D23薄片受助/关键过程未恢复时启用；否则保持原驻点复验。", "allocation": "必要补讲4、同题重建6、反馈2分钟为未实测估计；补讲增加时不能虚记重建完成。", "exclusiveCost": "整槽替换本日驻点检查，两项不能同时记完成；D18/D30原驻点复验保持。", "extraSharedRepairBoundary": "D23的8分钟与D24的12分钟专用方案共20分钟；若另调用D23/D24共享补救，须额外登记实际占槽和被挤任务，不属于该20分钟，也不是已预占的新槽。", "source": "方案/系统维护/整理记录/20261107-M1-D22质心复验定向置换.md"}}
