# K4b 导数第二轮修正

基线为从主控工作区 fetch 的 HEAD 1810dee，新分支 gpt/k4b-r2-derivative；完整读第二轮独审 MD/JSON。

DL-R2-01：逐题教师备课中2026Q18的 typeFramework、effectiveAnswerFramework 同步同型索引当前非零换元、零点实际差商、核条件一次洛必达、复用同一积分商极限框架。

DL-R2-02：扫描全部非历史现行JSON，2020Q16 preparedSteps共找到4份，均按逐题教师备课current route的steps原文同步，不仅按报告位置机械修改。复核4份皆包含一次洛必达且与源相等。旧ε估计未删除其历史证据；当前默认改为洛必达，不要求引入f可导假设。历史routeSource和sourceSHA256派生字段保持，由主控统一核绑定。

亲核2020Q16：f(x)/x→1且f连续，f(0)=0；有向换元g=I/x，I=∫₀ˣf。I/x²在正负两侧均为0/0型，I′=f、分母导数2x去心非零，f/(2x)→1/2，故一次洛必达给同极限1/2；定义得g′(0)=1/2，非零处g′=f/x−I/x²→1/2。仅用f连续，无f′。例如f(u)=u时g=x/2、g′=1/2，双侧一致。

4个源JSON格式BOM/换行保持，全部JSON数值逐路径保持，diff --check通过。未改分钟、学习记录、历史、派生哈希。未推送未领取授课权；待非施工方复审。DL-R2-03线代不在本代理范围。

精确修改路径：

系统原件/方案/覆盖与容量/题型母题逐日分配.json:/types/83/N1ExecutionPlan/protectedPacket/publicSupports/1/preparedSteps
系统原件/资料/教学备课母本/同型训练索引.json:/groups/83/N1ExecutionPlan/protectedPacket/publicSupports/1/preparedSteps
系统原件/资料/教学备课母本/逐题教师备课.json:/parents/242/ranges/0/typeFramework
系统原件/资料/教学备课母本/逐题教师备课.json:/parents/242/ranges/0/effectiveAnswerFramework
系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json:/types/83/protectedPacket/publicSupports/1/preparedSteps
系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json:/protectedOnlyPackets/17/publicSupports/1/preparedSteps
