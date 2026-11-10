import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"]="Microsoft YaHei"
plt.rcParams["axes.unicode_minus"]=False
fig,ax=plt.subplots(figsize=(9,5.2),dpi=170)
x=np.linspace(1,10.5,500)
ax.plot(x,np.sqrt(x-1),color="#1769aa",lw=2.5)
ax.axhline(0,color="#758290",lw=1)
ax.axvline(0,color="#758290",lw=1)
ax.set_xlim(-.6,11.2);ax.set_ylim(-.55,3.75)
ax.set_xticks([0,1,2,5,10]);ax.set_yticks([0,1,2,3])
ax.set_xlabel("输入 x",fontsize=13);ax.set_ylabel("输出 y",fontsize=13)
ax.set_title(r"$y=\sqrt{x-1}$：先看哪些数能输入，再看能得到哪些输出",fontsize=15,pad=15)
for a,b in [(1,0),(2,1),(5,2)]:
 ax.scatter([a],[b],s=36,color="#1769aa",zorder=5)
 ax.annotate(f"({a}, {b})",(a,b),xytext=(9,9),textcoords="offset points",fontsize=11)
 if b:
  ax.plot([a,a],[0,b],ls="--",color="#a5adb6",lw=1)
  ax.plot([0,a],[b,b],ls="--",color="#a5adb6",lw=1)
ax.annotate("",xy=(10.7,-.28),xytext=(1,-.28),arrowprops=dict(arrowstyle="->",color="#00897b",lw=2))
ax.text(6,-.46,"允许的输入：从 1 开始，向右延伸",ha="center",fontsize=11,color="#00796b")
ax.text(7,1.1,"输出从 0 开始，可以不断增大",fontsize=11,color="#1769aa")
ax.text(1,3.3,"实点 (1, 0)：输入可以等于 1，输出可以等于 0",fontsize=11)
ax.spines[["top","right"]].set_visible(False)
fig.text(.5,.015,"教学演示，非真题；图只画出一部分，曲线向右上方继续延伸。",ha="center",fontsize=10,color="#617080")
fig.tight_layout(rect=(0,.045,1,1))
p=pathlib.Path(__file__).with_suffix("")
fig.savefig(str(p)+".png",bbox_inches="tight");fig.savefig(str(p)+".svg",bbox_inches="tight")
