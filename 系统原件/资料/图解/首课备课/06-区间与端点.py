import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"]="Microsoft YaHei"
plt.rcParams["axes.unicode_minus"]=False
fig,axes=plt.subplots(2,1,figsize=(8,3.4),dpi=160)
for ax,closed in zip(axes,[False,True]):
 ax.set_xlim(-1,6);ax.set_ylim(-.5,.8);ax.axis("off")
 ax.annotate("",xy=(5.7,0),xytext=(-.8,0),arrowprops=dict(arrowstyle="->",color="#9ba5ad",lw=1))
 ax.plot([-.3,4],[0,0],color="#1769aa",lw=3)
 ax.annotate("",xy=(-.7,0),xytext=(0,0),arrowprops=dict(arrowstyle="->",color="#1769aa",lw=2))
 ax.scatter([4],[0],s=95,facecolor="#1769aa" if closed else "white",edgecolor="#1769aa",lw=2,zorder=5)
 ax.text(4,-.12,"4",ha="center",va="top",fontsize=12)
 title=r"$x\leq4\quad\longleftrightarrow\quad(-\infty,4]$" if closed else r"$x<4\quad\longleftrightarrow\quad(-\infty,4)$"
 ax.text(2.2,.45,title,ha="center",fontsize=17)
 ax.text(4.3,.16,"包含4" if closed else "不含4",fontsize=11)
fig.suptitle("区间括号表示端点能不能取到",fontsize=15,y=.99)
fig.tight_layout(rect=[0,0,1,.96])
b=pathlib.Path(__file__).with_suffix("");fig.savefig(str(b)+".png",bbox_inches="tight");fig.savefig(str(b)+".svg",bbox_inches="tight")
