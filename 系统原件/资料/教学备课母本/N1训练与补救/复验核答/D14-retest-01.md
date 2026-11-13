# D14-retest-01 教师核答与反馈

教师专用。先读原答；以下来源仅在本次提交后使用。

## M2-2017-Q01-WHOLE

身份：局部定向短检；即使该段正确，也不授完整原问保持。

完整净题：[M2-2017-Q01.md](D:/ChatGPT/数二手册/带学系统/资料/课堂题面/按当课释放/M2-2017-Q01.md)；当前规范核答：[M2-2017-Q01.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2017-Q01.md)。

本问所求：确定使f在0连续的a、b关系。

判断时必须核：本题只有交接位置0，已在求极限前定位。不能把首次判断a条件拖至最后；也不把解后核对省成无解释的“回查”。；不能把 \(1-\cos\sqrt x\) 误写成 \(\frac{x^2}{2}\)。

最早断点对应材料：[M2-2017-Q01.md](D:/ChatGPT/数二手册/带学系统/资料/教学备课母本/逐题备课/M2-2017-Q01.md)中的本原问“为什么先这样做/第一动作/有效步骤”；先核下列实际动作，不重开全科诊断。

教师定位原句：先由右段$x>0$及$ax\ne0$得$a\ne0$，列$f(0)$与左、右极限；右侧对应$u=\sqrt{x}\to0^+$的整体$1-\cos u$。

具体条件：a≠0在首次使用右段分式前推出；约分时引用此前条件及当前x>0。

若使用本题起笔、方法或中间量补救，记录该部分受助；撤掉新提示后再完成本次指定片段。不能把当场订正当作异日保持。

本范围核答后复习：JL-6＋JL-1（第1天整块等价）。JL-6（本题工具按实际前置）：先找出分段交接位置及各段公式的必要条件→在每个交接位置求点值和两侧极限→列三者相等并解参数→把结果与最初列出的条件对照；验算：本题只有交接位置0，已在求极限前定位。不能把首次判断a条件拖至最后；也不把解后核对省成无解释的“回查”。；不能把 \(1-\cos\sqrt x\) 误写成 \(\frac{x^2}{2}\)。；按原趋向核合法性，交回本问所求；每条极限等号保留lim。只在实际已教范围内唤回，不把局部检验记作完整保持。

本问规范核答：

1. 右段须$a\ne0$；点值$f(0)=b$，$\lim_{x\to0^-}f(x)=b$。

2. 由第1天已教的整体等价$1-\cos u\sim\frac{u^2}{2}$，取$u=\sqrt{x}\to0^+$，得$1-\cos\sqrt{x}\sim\frac{x}{2}$。

3. 在$a\ne0$、$x>0$下，$\lim_{x\to0^+}\frac{1-\cos\sqrt{x}}{ax}=\lim_{x\to0^+}\frac{x/2}{ax}=\frac{1}{2a}$。

4. 连续要求$b=\frac{1}{2a}=f(0)$，故$ab=\frac12$，选A。

5. 代回$ab=\frac12$核$a\ne0$，点值、左极限、右极限三者一致；不使用尚未首教的展开或洛必达。

本问只复验第1天已教的整块等价与连续对照；不要求一般展开或洛必达。

## 失败、超时与暂停

漏答：保留正确部分，只把未交原问列为未完成。合法异解：按原条件、完整所求与每步合法性核，不按参考步骤逐字匹配。模糊手写：只核影响判断的那个符号，确认前不判数学错。

没有余下时间时在最后成立的一步暂停，保存原答、最近帮助、未交输出和下一动作；具体槽以逐日执行事件.json中本事件的N1FailureRouting及顶层N1ReviewAllocation 为准。本页不额外占用保持、休息或另一道原问的分钟。

当前预算路由：{"primary": [{"eventId": "D14-repair-01", "capacityMinutes": 15, "use": "同日所有失败共用一次；先处理阻断后继的最早原因，再回原问一段"}], "nextCandidateEventIds": ["D15-repair-01", "D16-repair-01"], "bindingRequired": ["原问或自编材料ID", "原答最早断点", "本次必要解释与重建范围", "估计分钟", "实际占用事件及被置换的原问/子范围"], "exhausted": "原槽不足先停止真正依赖任务；调用列明下一候选前核真实剩余及占用，未获容量保留未安排，不以写入候选算闭合。", "singleAllocationLedgerRequired": true, "sameDayWholeTaskReplacementCandidates": [{"eventId": "D14-question-11", "rangeIds": ["M2-2025-Q07-WHOLE"], "releasedMinutes": 18, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 18, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 18, "returnScopeRangeIds": ["M2-2025-Q07-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}, {"eventId": "D15-question-04", "rangeIds": ["M2-2019-Q11-WHOLE"], "releasedMinutes": 10, "returnCandidates": [{"eventId": "D30-review_spare-01", "availableBeforeOtherAllocationMinutes": 1, "requiredWindowMinutes": 300, "requiredTaskMinutes": 10, "condition": "仅本日完整5小时分支实际可用、真实前置完成且共享资源尚未占用时，为此完整原问/子问一次登记所需分钟；实际估时增加须重新核余量。", "defaultCapacityAvailable": false, "capacityStatus": "未获足额容量；只有额外真实释放并在唯一账锁足完整返回后才可启用，候选不是已安排"}], "condition": "仅未开始、保护不提前、没有依赖后继继续假装完成时整问置换；先登记被阻断后继与一次占槽，候选未确认不算已排。 返回只清本条原问/子问，列明依赖后继仍须另行安排并保留欠账；候选竞争同一资源，不逐条重复授予余量。", "fullReturnRequiredMinutes": 10, "returnScopeRangeIds": ["M2-2019-Q11-WHOLE"], "dependentEventsMustRemainBlockedUntilReturn": []}], "actualFitBeforeAllocation": "先依据真实最早断点估计必要讲解、同范围重建与反馈的分钟，只在实际剩余量足够时占用；一次占槽登记，容量数字不代表整题已能完成。"}
