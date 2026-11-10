import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"]="Microsoft YaHei"
plt.rcParams["axes.unicode_minus"]=False
fig,ax=plt.subplots(figsize=(8.3,4.1),dpi=160)
x=np.linspace(-5,5,1001)
ax.axhspan(0,1,color="#eaf4fc")
ax.plot(x,1/(1+x*x),color="#1769aa",lw=2.5)
ax.axhline(1,color="#b05b18",ls="--",lw=1.5)
ax.axhline(0,color="#00897b",ls="--",lw=1.5)
ax.axvline(0,color="#a5adb5",lw=1)
ax.scatter([0],[1],color="#1769aa",s=35,zorder=5)
ax.annotate("(0, 1)",(0,1),xytext=(-55,-22),textcoords="offset points",fontsize=11)
ax.text(2,1.055,"上界 1：所有输出都不超过它",color="#995019",fontsize=11)
ax.text(1.6,.13,"下界 0：所有输出都在它上方",color="#00796b",fontsize=11)
ax.set_xlim(-5,5);ax.set_ylim(-.12,1.2)
ax.set_xticks([-4,-2,0,2,4]);ax.set_yticks([0,.5,1])
ax.set_xlabel("输入 x",fontsize=12);ax.set_ylabel("输出 y",fontsize=12)
ax.set_title(r"$g(x)=\frac{1}{1+x^2}$：所有输出被固定范围限制住",fontsize=15,pad=14)
ax.spines[["top","right"]].set_visible(False)
fig.text(.5,.015,"图只画出部分输入；对所有实数成立的范围，要由不等式说明。",ha="center",fontsize=10,color="#617080")
fig.tight_layout(rect=[0,.055,1,1])
b=pathlib.Path(__file__).with_suffix("");fig.savefig(str(b)+".png",bbox_inches="tight");fig.savefig(str(b)+".svg",bbox_inches="tight")
