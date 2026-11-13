# 线代甲K4b二轮独审修正

基线1810dee，分支gpt/k4b-r2-linear。对应二轮DL-R2-03（任务简称DL2-COPY）。施工完成，尚待非作者复核；未推送、未领授课权。

## 改动

只修改 `系统原件/方案/覆盖与容量/题型母题逐日分配.json` 的三处preparedSteps：

- /types/146/N1ExecutionPlan/protectedPacket/publicSupports/1/preparedSteps：2018Q23P02。
- /types/160/N1ExecutionPlan/protectedPacket/publicSupports/0/preparedSteps：2018Q23P02。
- /types/162/N1ExecutionPlan/protectedPacket/publicSupports/1/preparedSteps：2023Q08。

以上精确复制当前逐题教师备课规范源中相同rangeId的steps，不从整题替代分问。P02将“以后补讲再引用”的旧备选改为第3天已教、第4天正式引用，保留同秩并非可达充分条件的边界；Q08同步现行分块行列式依据。未改范围、identity、completeTask、预算、日次、首教、来源、历史、学习记录或任何哈希。

## 自检

以本章规划清单出现的rangeId为目标，逐项扫描母题逐日分配、同型训练索引、N1训练执行索引全部preparedSteps；共发现且修正上述三处。读回后本章这些字段与相同范围canonical完全一致。将三字段回填旧值后，三个JSON与基线对象完全相等，证明无scope、分钟或其他旁改；修改文件BOM与换行保持。git diff --check按原CRLF配置通过。

本轮为规范源到消费者同步，不另改数学解法；P02当前规范步骤的首教时序及分块乘法依据已逐项重读。派生绑定与全量回归交由主控统一处理，未声称全系统审查通过。
