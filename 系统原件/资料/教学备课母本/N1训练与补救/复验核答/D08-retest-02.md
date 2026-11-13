# D08-retest-02 教师核答与反馈

教师专用。先读原答；以下来源仅在本次提交后使用。

## M2-2020-Q10-WHOLE

身份：完整原问复验；小问只覆盖本小问。

完整净题：[M2-2020-Q10.md](D:/ChatGPT/数二手册/带学系统/资料/课堂题面/按当课释放/M2-2020-Q10.md)；当前规范核答：[M2-2020-Q10.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2020-Q10.md)。

本问所求：计算累次积分∫0到1 dy∫√y到1 √(x³+1) dx。

判断时必须核：内点(1/2,1/8)和外点(1/2,1/2)在新旧两种域描述中判断一致；结果在[1/3,√2/3]且为正；估值通过不等于已证明结果；填空快版只在被积函数不含内层变量时直接乘切片长度

最早断点对应材料：[M2-2020-Q10.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2020-Q10.md)中的本原问“为什么先这样做/第一动作/有效步骤”；先核下列实际动作，不重开全科诊断。

教师定位原句：先写旧域0≤y≤1、√y≤x≤1，列边界y=0、x=1、y=x²，求交点(0,0)、(1,0)、(1,1)。

具体条件：区域为0≤y≤x²、0≤x≤1；根式内为x³+1

若使用本题起笔、方法或中间量补救，记录该部分受助；撤掉新提示后再完成本原问全部输出。不能把当场订正当作异日保持。

## 失败、超时与暂停

漏答：保留正确部分，只把未交原问列为未完成。合法异解：按原条件、完整所求与每步合法性核，不按参考步骤逐字匹配。模糊手写：只核影响判断的那个符号，确认前不判数学错。

没有余下时间时在最后成立的一步暂停，保存原答、最近帮助、未交输出和下一动作；具体槽以逐日执行事件.json中本事件的N1FailureRouting及顶层N1ReviewAllocation 为准。本页不额外占用保持、休息或另一道原问的分钟。

当前预算路由：{"primary": [{"eventId": "D08-repair-01", "capacityMinutes": 15, "use": "同日所有失败共用一次；先处理阻断后继的最早原因，再回原问一段"}], "nextCandidateEventIds": ["D09-repair-01", "D10-repair-01"], "bindingRequired": ["原问或自编材料ID", "原答最早断点", "本次必要解释与重建范围", "估计分钟", "实际占用事件及被置换的原问/子范围"], "exhausted": "原槽不足先停止真正依赖任务；调用列明下一候选前核真实剩余及占用，未获容量保留未安排，不以写入候选算闭合。", "singleAllocationLedgerRequired": true, "sameDayWholeTaskReplacementCandidates": [{"eventId": "D08-question-06", "rangeIds": ["M2-2025-Q20-WHOLE"], "releasedMinutes": 25, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 25, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 25, "returnScopeRangeIds": ["M2-2025-Q20-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}, {"eventId": "D11-question-05", "rangeIds": ["M2-2023-Q10-WHOLE"], "releasedMinutes": 8, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 8, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 8, "returnScopeRangeIds": ["M2-2023-Q10-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}], "actualFitBeforeAllocation": "先依据真实最早断点估计必要讲解、同范围重建与反馈的分钟，只在实际剩余量足够时占用；一次占槽登记，容量数字不代表整题已能完成。"}

K4b核答补充：先让学生完整提交，再按五步卡核双向域等价、切片长度、内外点与估值；配套解法图及快版只在提交后发。不把代点相同或估值通过当作充分证明。
