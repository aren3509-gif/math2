import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"]="Microsoft YaHei"
plt.rcParams["axes.unicode_minus"]=False
fig,ax=plt.subplots(figsize=(8.8,2.8),dpi=160)
ax.set_xlim(-2.8,5.3);ax.set_ylim(-.75,1.15);ax.axis("off")
ax.set_title(r"$h(x)=\frac{\sqrt{4-x}}{x-1}$ 的允许输入范围",fontsize=16,pad=14)
ax.annotate("",xy=(5.05,0),xytext=(-2.5,0),arrowprops=dict(arrowstyle="->",color="#8793a0",lw=1.2))
ax.plot([-2.2,1],[0,0],color="#1769aa",lw=4)
ax.plot([1,4],[0,0],color="#1769aa",lw=4)
ax.annotate("",xy=(-2.45,0),xytext=(-1.9,0),arrowprops=dict(arrowstyle="->",color="#1769aa",lw=2.6))
ax.scatter([1],[0],s=125,facecolor="white",edgecolor="#1769aa",lw=2.5,zorder=5)
ax.scatter([4],[0],s=110,color="#1769aa",zorder=5)
for x in [1,4]:ax.text(x,-.14,str(x),ha="center",va="top",fontsize=13)
ax.text(5.06,-.12,"x",fontsize=13)
ax.annotate("空心点：排除 1\n分母等于 0",xy=(1,.055),xytext=(.1,.6),ha="center",fontsize=12,arrowprops=dict(arrowstyle="->",color="#8793a0"))
ax.annotate("实心点：保留 4\n分子为 0，分母为 3",xy=(4,.055),xytext=(3.65,.6),ha="center",fontsize=12,arrowprops=dict(arrowstyle="->",color="#8793a0"))
ax.text(1.1,-.6,"蓝色部分：小于或等于 4，同时挖去 1",ha="center",fontsize=12,color="#1769aa")
fig.tight_layout()
base=pathlib.Path(__file__).with_suffix("")
fig.savefig(str(base)+".png",bbox_inches="tight");fig.savefig(str(base)+".svg",bbox_inches="tight")
