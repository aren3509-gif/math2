---
类型：核答
天：3
事件：D04-concept-02
段：4
段名：用两个分量同时列式
下一段：用秩判断整组与子组
预写：是
主法：线乙-5
核算：3*矩阵([[1],[0]])-矩阵([[1],[1]]) == [[2],[-1]]
核算：行列式([[1,1],[0,1]]) == 1
---
【规范答卷】

设 \(\delta=s\alpha+t\gamma\)。比较两个分量得 \(s+t=2\)，\(t=-1\)，因此 \(s=3\)。

\[
3\alpha-\gamma
=\begin{pmatrix}3\\0\end{pmatrix}
-\begin{pmatrix}1\\1\end{pmatrix}
=\begin{pmatrix}2\\-1\end{pmatrix}=\delta.
\]

再令 \(u\alpha+v\gamma=\begin{pmatrix}0\\0\end{pmatrix}\)。比较分量得 \(u+v=0\)，\(v=0\)，因此 \(u=0\)。只有两系数都为零才满足，所以 \(\alpha,\gamma\) 线性无关。

【小总结】

第一问题的右端是 \(\delta\)，第二问的右端是零列。两问都要用同一对系数满足每个位置，但要各列各的方程。

【段尾】

下一段：用秩判断整组与子组
请回“继续”。
