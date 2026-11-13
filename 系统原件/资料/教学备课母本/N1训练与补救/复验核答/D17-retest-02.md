# D17-retest-02 教师核答与反馈

教师专用。先读原答；以下来源仅在本次提交后使用。

## M2-2020-Q11-WHOLE

身份：完整原问复验；小问只覆盖本小问。

完整净题：[M2-2020-Q11.md](D:/ChatGPT/数二手册/带学系统/资料/课堂题面/按当课释放/M2-2020-Q11.md)；当前规范核答：[M2-2020-Q11.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2020-Q11.md)。

本问所求：对z=arctan[xy+sin(x+y)]，求(0,π)处的全微分dz。

判断时必须核：先求偏导再代点，核分母1+h²=1；结果保留dx、dy，两个系数为π−1和−1。；历史正文把z_x dx写进了下标z_{xdx}，属排版错误；原来源副本保留，当前有效教学必须用本补正。；只把另一变量固定为目标点坐标，再作一元求导，与先求后代两偏导互核；dx、dy仍为增量。；先代另一变量互核：$z(x,\pi)=\arctan(\pi x-\sin x)$在0的一元导数为$\pi-1$；$z(0,y)=\arctan(\sin y)$在π的一元导数为−1，与通式相同。

最早断点对应材料：[M2-2020-Q11.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2020-Q11.md)中的本原问“选择理由/第一笔及其目的/规范答卷或参考推导/检查”；先核下列实际动作，不重开全科诊断。

教师定位原句：先看所求是全微分，目标为两个偏导系数乘dx、dy；对括号内h分别固定另一个变量求偏导，再接arctan的外层导数。

具体条件：外层为arctan；求值点为(0,π)；输出应含dx、dy

若使用本题起笔、方法或中间量补救，记录该部分受助；撤掉新提示后再完成本原问全部输出。不能把当场订正当作异日保持。

## 失败、超时与暂停

漏答：保留正确部分，只把未交原问列为未完成。合法异解：按原条件、完整所求与每步合法性核，不按参考步骤逐字匹配。模糊手写：只核影响判断的那个符号，确认前不判数学错。

没有余下时间时在最后成立的一步暂停，保存原答、最近帮助、未交输出和下一动作；具体槽以逐日执行事件.json中本事件的N1FailureRouting及顶层N1ReviewAllocation 为准。本页不额外占用保持、休息或另一道原问的分钟。

当前预算路由：{"primary": [{"eventId": "D17-repair-01", "capacityMinutes": 15, "use": "同日所有失败共用一次；先处理阻断后继的最早原因，再回原问一段"}], "nextCandidateEventIds": ["D18-repair-01", "D19-repair-01"], "bindingRequired": ["原问或自编材料ID", "原答最早断点", "本次必要解释与重建范围", "估计分钟", "实际占用事件及被置换的原问/子范围"], "exhausted": "原槽不足先停止真正依赖任务；调用列明下一候选前核真实剩余及占用，未获容量保留未安排，不以写入候选算闭合。", "singleAllocationLedgerRequired": true, "sameDayWholeTaskReplacementCandidates": [{"eventId": "D17-question-11", "rangeIds": ["M2-2024-Q18-P02"], "releasedMinutes": 25, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 25, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 25, "returnScopeRangeIds": ["M2-2024-Q18-P02"], "dependentEventsMustRemainBlockedUntilReturn": []}, {"eventId": "D17-question-12", "rangeIds": ["M2-2025-Q12-WHOLE"], "releasedMinutes": 10, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 10, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 10, "returnScopeRangeIds": ["M2-2025-Q12-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}], "actualFitBeforeAllocation": "先依据真实最早断点估计必要讲解、同范围重建与反馈的分钟，只在实际剩余量足够时占用；一次占槽登记，容量数字不代表整题已能完成。"}
