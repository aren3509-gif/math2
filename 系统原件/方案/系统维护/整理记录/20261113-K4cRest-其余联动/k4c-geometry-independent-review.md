# K4c几何积分与物理应用首轮独审

**结论：未通过（2项必改）。** 未发现新的数学结论错误；主干表公式边界与三类深层失败返回仍须修复。

- 审查根：`/workspace/math2-k4c-geometry`；作者冻结提交：`bfba22b0afbbc061c2cb9b407df89b8ebeceb1d1`；基线：`1f94fb5a5b3922c9bdaecc086a35ede1a71d6b22`。作者工作区全程干净，51文件原始字节逐项SHA256核对一致。
- 审查方未参与几何施工。只读作者检出，未领权、未push、未改源码；输出仅在/tmp。
- 范围：完整51文件、16型、20范围（公开14、保护6）。根相对raw SHA256完整列在同名JSON的scope.rootRelativeRawSHA256。

## 必改1：物理卡公式定界符

位置：`系统原件/资料/教学备课母本/主干方法/几何积分与物理应用.md:108`；raw SHA256：`7f0ef50b18c65ed6d62709bdc821cf4545268b6d8b3a061e0b1579da17f3842f`。

`……$F=\rho g\bar h A$验算；$$斜长不能当竖直深度。` 多出的`$$`没有结束，破坏后续数学呈现。删除这一处多余定界符，保留实际文字。主控已报告在集成检出改好，但本首轮只记录原SHA上的真实缺陷；最终冻结树增量核后才能关闭。

## 必改2：9处类型级失败起笔仍旧

三类母例的当前正文与逐成员sequence已改，ordinaryFailureReturn.firstAction仍旧。训练执行索引、同型索引group的N1ExecutionPlan、题型母题逐日分配type的N1ExecutionPlan各留一份，共9处：

- G05／2023Q19第Ⅱ问：仍直接写无穷区间体积积分，未接“先取R>1写有限圆盘，再取极限”。
- G11／2019Q19：仍写`Σ(-1)^k∫……`，未接首段分部后平移缩放的当前主线。
- P02／2020Q12：仍直接报“高a、宽2(a-h)”，未接由真实三角形推竖直高及条宽。

按各类型motherRangeId对应的当前book.firstAction同步这9处即可；组级通用框架、分钟、合法异解和历史均保持。9条准确JSON路径、旧/新值及各文件raw SHA列在同名JSON。主控已报告集成检出修复，最终冻结树还需读回后关闭。

## 已独立核验

- 2025Q06：由两点位置求方向向量、平方反比乘方向余弦、外力方向到功积分；三组连续正差函数在整个0<x<1上严格比较，不凭x=0单点否定定积分。四个积分值也独算为πG/4、G(1−1/√2)、G/√2、G，进一步核没有值相等遗漏。最高优先有效修订steps/checks已含完整论证。
- 全20范围逐式核读；另编/tmp/geometry_independent_math.py，47组精确符号断言通过。覆盖体积双切法、弧长/侧面积、全局最值、反常截断、半波平移等比和、压力、抽水、引力、质心；2017Q06按实际原图核首次追及25。
- 五步四卡核实际轴距、参数单调及一次覆盖、极坐标多径段/内外平方差、跨轴并集、开方符号、曲面边界去重、力方向与物理积分条件。
- 独立作896个活跃字段比较，除上述9处外未发现失配。另人工检查16类S2的minuteBreakdown.action、原问requiredOutputs/completeRequiredOutputs、复验parts.requiredOutputs、section、支持preparedSteps/actualFirstAction；三条旧起笔的全非历史JSON扫描仅命中9处ordinaryFailureReturn，无相同旧动作从minuteBreakdown或requiredOutputs回流。历史solutionEvidence保留不要求改。
- 保护G03中2016Q20现第30天、晚于第25天独立窗，已如实注明；此前参数弧长/侧面积由D21自编课接通。未把晚到公开题当已教前置，未向学生页新增保护题方法。
- 新增PNG已实看，SVG经Inkscape独立渲染实看，与PNG的H、h、dh、池口、层重方向一致；原追及题图也实际查看。
- 原有数值/布尔叶变化0；原题、来源、保护、历史逐对象变化0；BOM与原换行类型变化0；非本章现行路由变化0。

## 接续边界

主控后续需在最终冻结合并树增量核上述2项实际修复及G04混合题的8处手工合并，保持GJ-1主挂、ODE积分因子/常数完整性、弧长开方与下界。之后把所有51文件及共享字段绑定到最终raw SHA，并完成统一哈希/全入口/维护验收。作者提交通过与最终集成通过是两个不同结论，本首轮不代替后者。

核算与检查证据：`/tmp/k4c-geometry-independent-math.json`、`/tmp/k4c-geometry-independent-consumer-checks.json`、`/tmp/k4c-geometry-independent-invariants.json`。
