# K4b积分两章第二轮独审

结论：未通过。首轮7项原位置已修，但共享训练源出现母例具体条件误套，影响8范围及6个嵌套序列。另2026Q18当前主线框架未统一。

复核者：GPT / Codex，/root/review_properties。树：/workspace/math2-k4b-release；只读，未改源码。

## 必改

### R2-INT-01

母例的具体区域、首笔与核对错误复制给不同原题；并非同义异文。J01成员误用2020Q10抛物线，J03成员误用2017Q20单位圆盘。

修法：以每个范围当前有效修订优先的逐题教师备课原条件、firstAction、checks为依据，逐范围回填；补救specificStart同步，核全部活跃嵌套消费者，不再整类赋母例字段。

- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/140`（M2-2017-Q13-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/142`（M2-2024-Q06-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/143`（M2-2025-Q05-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/144`（M2-2022-Q02-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/149`（M2-2023-Q20-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/150`（M2-2021-Q21-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/151`（M2-2022-Q19-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/ranges/152`（M2-2026-Q17-WHOLE）：firstAction、conditions
- `系统原件/资料/教学备课母本/同型训练索引.json` `/groups/91/N1ExecutionPlan/sequence/1`（M2-2017-Q13-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json` `/types/91/sequence/1`（M2-2017-Q13-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/同型训练索引.json` `/groups/91/N1ExecutionPlan/sequence/4`（M2-2022-Q02-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json` `/types/91/sequence/4`（M2-2022-Q02-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/同型训练索引.json` `/groups/93/N1ExecutionPlan/sequence/1`（M2-2023-Q20-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json` `/types/93/sequence/1`（M2-2023-Q20-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/同型训练索引.json` `/groups/93/N1ExecutionPlan/sequence/2`（M2-2021-Q21-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json` `/types/93/sequence/2`（M2-2021-Q21-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/同型训练索引.json` `/groups/93/N1ExecutionPlan/sequence/3`（M2-2022-Q19-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json` `/types/93/sequence/3`（M2-2022-Q19-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/同型训练索引.json` `/groups/93/N1ExecutionPlan/sequence/4`（M2-2026-Q17-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart
- `系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json` `/types/93/sequence/4`（M2-2026-Q17-WHOLE）：firstAction、conditions、checks、failureReturn/specificStart

### R2-INT-02

当前步骤与教师MD已以一次洛必达主线处理零点积分商，但primary类型框架仍写统一估计；同型训练索引ranges却已写洛必达。同法异解均正确，但当前主线与优先源不统一。

修法：统一当前首教主线框架；局部有界估计明确保留异解或核查，不让消费端自行猜路线。

- `系统原件/资料/教学备课母本/逐题教师备课.json` `parents[parentId=M2-2026-Q18].ranges[id=M2-2026-Q18-WHOLE].typeFramework/effectiveAnswerFramework`

## 实际核查与边界

- 2020Q03原函数(arcsin√x)²，两个独立有限端值给π²/4，内点分段理由成立。
- 2017Q15以非负权直接夹逼得2/3，数学主线正确，残留接手未同步。
- 2025Q17系数1/5,−1/5,3/5，积分(3ln2+π)/10；2019Q16重因子系数及求导回核正确。
- 2017Q17常数可选分部得1/4，明确已教条件及未教兜底；2025Q13连续补零黎曼和得−1/4。
- 2018Q04、2017Q02凸性结论及反例合法；2019Q03按用户题面C分母1+x²，各项比较与截断值一致。
- 2020Q10换序双向等价且积分2/9(2√2−1)；2025Q05横切两段与反例排除均正确；2024Q06单调反解域正确。
- 2024Q17非零内径平方差给8/3 ln3；2023Q20 q=1−sinθcosθ>0，结果πln2/(8√3)。
- 2025Q20两圆交集取较小径上界、π/4分块、对称乘2条件均成立，结果12π−112/3。
- 2016Q18原点有界赋值、反射消项和比例换元得1−π/2；2017Q20平移圆盘得5π/4。
- 2018Q17摆线对称及参数微分给3π²+5π；2019Q18非圆径界r≤sin²θ给43√2/120；2020Q19内层比例换元给3/4(√2+ln(1+√2))。
- S30-03已核考纲JSON/说明由第5天移第13天D09-question-04核答后；S21-06一元中值仍第5天。新二重MVT正文含连续、闭有界连通常规区域和正面积充分条件，平均高度及中值点非唯一解释正确；三函数不能共用点。
- 九图拼页全部区域、切线/射线、两段与径下界视觉数学一致，四张单图中文及关键边界清楚。新图索引不向保护/撤提示作答窗口提前释放。
- 完整补读2016Q21两问：平均值1/(3π)，截断与端点局部有限界合法；第二问正积分给存在、后段严格增给唯一。
- 完整补读2016Q10：黎曼和∫0¹t sin t dt=sin1−cos1；不是把sin(k/n)逐项等价替换。
- 15保护范围均补读当前教师稿：2021Q07权重、Q11两端分收敛、Q14换序再求导、Q21零径分支及角域；2022Q02内层y必须积分、Q05两端取交集、Q07点态界、Q13配方、Q19分块极坐标；2023Q02全域原函数；2026Q07网格格面积与对应交换对称、Q11两端幂阶、Q15平均值归一化、Q17扇区与面积元、Q18负参数有向积分与零点差商。题目数学结果未见新错误。
- 2022Q05参数(−1,1)、2026Q11参数(0,2)临界端均发散；2022Q13值8π/(3√3)，2021Q21值1/48，2022Q19值2π−2，2026Q17值4sin√2−2√2，2026Q15值3ln2−1，逐式复算一致。
- 2016Q12从连续积分右边逐阶取得可导性，高阶点值10·2^(n−2)起点正确；2016Q16绝对值按x<1/x≥1分支，最小值1/4；2018Q16先移参再求导，f=2a(1−e^(−x))、a=e/2；2018Q15换元后选V=(u²+1)²/2可回验。
- 2017Q11截断分部得1，2018Q11同R合并对数得(ln2)/2，2019Q13延拓与分部得(cos1−1)/4，2023Q15区间平移差得1/2，2025Q11合法a>−2后得a=2，2023Q06α>0及对数导数变号给α0=−1/lnln2。
- 当前有效修订与逐题教师备课58范围逐字段比较；同型训练索引/训练执行/S2记录再与实际范围源比较，确定上述误套不是抽象通法差异。方法与组合总表当前登记与S1用户题面两条现行数学路线核读；历史candidate原文不提升为当前主法。
- 相关日稿已核本章事件、K4b补充和来源链接：五问/代根/黎曼条件分支、端点独立极限、凸性结论首教后使用、比较判敛、图按提交后及真实讲练释放。S30-03第13日核答后，S21-06第5日，未相互混淆。
- 独立解析基线与当前逐日事件底账：454事件相同，逐事件minutes无变动。省时、额外讲解均写预计，不预填实际节余。

## 字节及复用证据

JSON内 reviewedFiles 绑定 102 个实际审读文件的raw SHA256；共享源按本章相关记录审读。39个首轮已审文件字节匹配可复用，其中九图拼页与四张关键图的实际查看证据如JSON说明。

未逐页重新认证全部原卷PDF；未独立渲染每张SVG；不以来源hash、自动通过或模型名称代替数学验收。整改后须新冻结复验。
