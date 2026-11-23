---
类型：讲解
天：3
事件：D03-question-04
段：1
段名：按题设顺序乘回对角阵
原题：M2-2024-Q08-WHOLE
自编：是
主法：线甲-2速
接手对应：①第2步
下一段：2018年第8题
核算：S = [[1,0],[1,1]]
核算：S*S == [[1,0],[2,1]]
核算：转置(S)*[[1,0],[0,0]]*S*S == [[1,0],[0,0]]
核算：转置(S)*[[0,0],[0,1]]*S*S == [[2,1],[2,1]]
核算：S = [[1,0],[1,1]]
核算：转置(S)*[[5,0],[0,3]]*S*S == [[11,3],[6,3]]
核算：11-2*3 == 5
---
### 按题设顺序乘回对角阵

这一段用于2024年数学二第8题。

接着用前面矩阵乘法的行列配对。

【题目与条件】

2024年数学二第8题：

设 $A$ 为三阶矩阵，$P=\begin{pmatrix}1&0&0\\0&1&0\\1&0&1\end{pmatrix}$，若 $P^{\mathrm T}AP^2=\begin{pmatrix}a+2c&0&c\\0&b&0\\2c&0&c\end{pmatrix}$，则 $A=$（ ）。

A. $\begin{pmatrix}c&0&0\\0&a&0\\0&0&b\end{pmatrix}$

B. $\begin{pmatrix}b&0&0\\0&c&0\\0&0&a\end{pmatrix}$

C. $\begin{pmatrix}a&0&0\\0&b&0\\0&0&c\end{pmatrix}$

D. $\begin{pmatrix}c&0&0\\0&b&0\\0&0&a\end{pmatrix}$

【思路】

选项都是对角阵。保留三个未知对角元。照题设的位置乘回，再从对应的格子读出它们。

下面把运算拆开示范；考场上相连的等号可以写成一条连等式。

【步骤】

### 第1步　先乘右边

举个自编例子，$S=\begin{pmatrix}1&0\\1&1\end{pmatrix}$，$D=\begin{pmatrix}u&0\\0&v\end{pmatrix}$。

先算 $S^2=\begin{pmatrix}1&0\\2&1\end{pmatrix}$，再算 $DS^2=\begin{pmatrix}u&0\\2v&v\end{pmatrix}$。

### 第2步　再乘左边并核位置

左边乘 $S^{\mathrm T}$ 得 $\begin{pmatrix}u+2v&v\\2v&v\end{pmatrix}$。

例如，若乘回的结果为 $\begin{pmatrix}11&3\\6&3\end{pmatrix}$，右下格给 $v=3$。左上格给 $u+2\times 3=11$，于是 $u=5$。

【接手】

① 在原题中按给定顺序把待定对角阵乘回，再根据对应的格子选择选项。

请把作答发给我。
