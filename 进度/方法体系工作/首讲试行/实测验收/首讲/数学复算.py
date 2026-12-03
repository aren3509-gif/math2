"""复算十份自编材料。运行 python -B 数学复算.py，可加 --报告 路径。"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import sympy as sp

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from 报告输出 import safe_output, write_report

dest = None
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--报告", type=Path)
    dest = parser.parse_args().报告
    if dest:
        dest = safe_output(dest)
x, y, t, u, a, b, k, c = sp.symbols("x y t u a b k c", real=True)
checks = {}


def check(task, label, condition):
    if condition != True:
        raise AssertionError(f"{task}：{label}；实际断言值 {condition}")
    checks.setdefault(task, []).append(label)


def same(task, label, expression, expected):
    check(task, label, sp.simplify(expression - expected) == 0)


def implicit(form, at):
    fx, fy = sp.diff(form, x), sp.diff(form, y)
    first = -fx / fy
    second = -(sp.diff(fx, x) + 2 * sp.diff(fx, y) * first + sp.diff(fy, y) * first**2) / fy
    assert form.subs(at) == 0 and fy.subs(at) != 0
    return first.subs(at), second.subs(at)


# A01。分别由两个函数的实际条件构造集合。
D = sp.S.Reals
for label, numerator, pole, right in [("示范", x-1, 2, 1), ("撤助", x-1, 3, 1)]:
    domain = sp.solve_univariate_inequality(numerator/(x-pole) >= 0, x, relational=False)
    check("A01", label+"的端点", domain == sp.Union(sp.Interval(-sp.oo,right), sp.Interval.open(pole,sp.oo)))
same("A01", "原示范取值", sp.sqrt(1+sp.Rational(1,1-2)), 0)
inside = sp.solve_univariate_inequality(x+2 >= 0, x, relational=False)
forbidden = sp.solveset(sp.sqrt(x+2)-2, x, D)
check("A01", "P31定义域", inside-forbidden == sp.Union(sp.Interval.Ropen(-2,2),sp.Interval.open(2,sp.oo)))
same("A01", "P31代值", (sp.sqrt(x+2)/(sp.sqrt(x+2)-2)).subs(x,-1), -1)

for label, v, expected in [
    ("示范", (sp.sqrt(1+x)-1-x/2)/x**2, -sp.Rational(1,8)),
    ("撤助", (sp.sqrt(1+2*x)-1-x)/x**2, -sp.Rational(1,2)),
    ("P84", (1-sp.cos(2*x))/x**2, 2)]:
    for direction in ("+", "-"):
        same("A02", label+"从"+direction+"侧", sp.limit(v,x,0,dir=direction),expected)

for label, form, point, expectation in [
    ("示范",sp.log(y)+x*y-1,{x:1,y:1},(-sp.Rational(1,2),sp.Rational(5,8))),
    ("撤助",sp.log(y)+2*x*y,{x:0,y:1},(-2,12)),
    ("P16",sp.exp(y)+x*y-1-x,{x:0,y:0},(1,-3))]:
    first, second = implicit(form,point)
    same("A03",label+"一阶",first,expectation[0])
    same("A03",label+"二阶",second,expectation[1])

w = sp.sin(x)/(1+sp.cos(x)**2)
same("A04","示范反射",w.subs(x,sp.pi-x),w)
same("A04","示范换元", sp.pi/2 * sp.integrate(1/(1+u**2),(u,-1,1)),sp.pi**2/4)
same("A04","撤助复算",sp.integrate(x/(1+(x-1)**2),(x,0,2)),sp.pi/2)
v = x**3/(x**3+(1-x)**3)
same("A04","P62对称恒等式",v+v.subs(x,1-x),1)
same("A04","P62独立积分",sp.integrate(v,(x,0,1)),sp.Rational(1,2))
for label, orig, decomposition, primitive_derivative in [
    ("示范",(2*x**2+1)/(x*(x+1)**2),1/x+1/(x+1)-3/(x+1)**2,
     1/x+1/(x+1)+sp.diff(3/(x+1),x)),
    ("撤助",1/(x*(x+1)**2),1/x-1/(x+1)-1/(x+1)**2,
     1/x-1/(x+1)+sp.diff(1/(x+1),x)),
    ("P07",(3*x**2+1)/((x-1)*(x+1)**2),1/(x-1)+2/(x+1)-2/(x+1)**2,
     1/(x-1)+2/(x+1)+sp.diff(2/(x+1),x))]:
    same("A05",label+"通分",decomposition,orig)
    same("A05",label+"求导（在各无极点区间）",primitive_derivative,orig)
check("A05","P07极点",sp.solveset((x-1)*(x+1)**2,x,D)==sp.FiniteSet(-1,1))

A,B=sp.Matrix([[1,2],[3,4]]),sp.Matrix([[2,-1],[1,1]])
check("A06","原位置表",A.cofactor_matrix()==sp.Matrix([[4,-3],[-2,1]]))
check("A06","伴随及双侧",A.adjugate()==sp.Matrix([[4,-2],[-3,1]]) and A*A.adjugate()==A.adjugate()*A==-2*sp.eye(2))
check("A06","原题左乘",A.inv()*sp.Matrix([1,-1])==sp.Matrix([-3,2]) and A*sp.Matrix([-3,2])==sp.Matrix([1,-1]))
check("A06","撤助",A.inv()*sp.Matrix([2,4])==sp.Matrix([0,1]))
row=sp.Matrix([[5,2]])
check("A06","P93右乘回原式",row*B.inv()==sp.Matrix([[1,3]]) and (row*B.inv())*B==row)

for label,m,r,parameter,rhs,fixed,sol in [
    ("示范",sp.Matrix([[1,1,1],[1,2,3],[2,3,4+a]]),sp.Matrix([2,4,b]),a,b,6,sp.Matrix([t,2-2*t,t])),
    ("P42",sp.Matrix([[1,1,1],[2,3,1],[3,4,k+2]]),sp.Matrix([1,2,c]),k,c,3,sp.Matrix([1-2*t,t,t]))]:
    same("A07",label+"行列式",m.det(),parameter)
    check("A07",label+"唯一解符号回代",all(sp.simplify(v)==0 for v in m*sol.subs(t,(rhs-fixed)/parameter)-r))
    m0=m.subs(parameter,0)
    check("A07",label+"无穷多解",m0.rank()==2 and m0.row_join(r.subs(rhs,fixed)).rank()==2 and m0*sol==r.subs(rhs,fixed))
    check("A07",label+"无解例",m0.row_join(r.subs(rhs,fixed+1)).rank()==3)
    mat=m.row_join(r)
    if label=="示范":
        mat[2,:]=mat[2,:]-2*mat[0,:]-(mat[1,:]-mat[0,:])
    else:
        mat[2,:]=mat[2,:]-3*mat[0,:]-(mat[1,:]-2*mat[0,:])
    check("A07",label+"一般末行",mat[2,:]==sp.Matrix([[0,0,parameter,rhs-fixed]]))
check("A07","撤助代回",sp.Matrix([[1,1,1],[1,2,3],[2,3,6]])*sp.Matrix([1,0,1])==sp.Matrix([2,4,8]))

f=sp.Function("f")
coef=(f(b)-f(a))/(b**2-a**2)
h=f(x)-coef*x**2
same("A08","示范两端同值",h.subs(x,b)-h.subs(x,a),0)
same("A08","示范导数还原",sp.diff(h,x),sp.diff(f(x),x)-2*coef*x)
h2=f(x)-x*(1-x)
same("A08","撤助辅助函数",sp.diff(h2,x),sp.diff(f(x),x)-(1-2*x))
same("A08","P58商求导",sp.diff(f(x)/x,x),(x*sp.diff(f(x),x)-f(x))/x**2)
same("A08","P58端点斜率",(sp.Rational(4,2)-sp.Rational(1,1))/(2-1),1)

same("A09","示范切片",sp.integrate(sp.cos(y**2),(x,0,y)),y*sp.cos(y**2))
same("A09","示范积分",sp.integrate(y*sp.cos(y**2),(y,0,1)),sp.sin(1)/2)
same("A09","撤助三角形面积",sp.integrate(y,(y,0,2)),2)
same("A09","P75切片与积分",sp.integrate(sp.integrate(sp.exp(x**3),(y,0,x**2)),(x,0,1)),(sp.E-1)/3)
for label, lam, forcing, solution, span, maxim, top, area in [
    ("示范",1,2,(2*x+1)*sp.exp(-x),2,sp.Rational(1,2),2*sp.exp(-sp.Rational(1,2)),3-7*sp.exp(-2)),
    ("撤助",1,3,(3*x+1)*sp.exp(-x),2,sp.Rational(2,3),3*sp.exp(-sp.Rational(2,3)),None),
    ("P29",2,4,(4*x+1)*sp.exp(-2*x),1,sp.Rational(1,4),2*sp.exp(-sp.Rational(1,2)),sp.Rational(3,2)-sp.Rational(7,2)*sp.exp(-2))]:
    same("A10",label+"满足方程",sp.diff(solution,x)+lam*solution,forcing*sp.exp(-lam*x))
    same("A10",label+"初值",solution.subs(x,0),1)
    check("A10",label+"唯一驻点",sp.solveset(sp.diff(solution,x),x,sp.Interval(0,span))==sp.FiniteSet(maxim))
    same("A10",label+"最大值",solution.subs(x,maxim),top)
    check("A10",label+"两端比较",float(top)>max(float(solution.subs(x,0)),float(solution.subs(x,span))))
    if area is not None:
        same("A10",label+"面积",sp.integrate(solution,(x,0,span)),area)

if __name__ == "__main__":
    result={"工具":"SymPy "+sp.__version__,"题组":checks,"题组数":len(checks),
            "实际断言":sum(len(v) for v in checks.values()),
            "脚本SHA256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "边界":"A08验证所用辅助函数、导数和端点等式；中值定理前提、存在性及整套教学文字须由独立人另核。演练未生成学生记录。"}
    if dest:
        write_report(dest, result)
    print(f"{len(checks)}组，{result['实际断言']}项通过。")
