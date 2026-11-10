import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams["font.family"]="Microsoft YaHei"
plt.rcParams["axes.unicode_minus"]=False
fig,ax=plt.subplots(figsize=(10,2.5),dpi=160)
ax.set_xlim(0,10);ax.set_ylim(0,2.5);ax.axis("off")
ax.text(5,2.23,"复合运算：前一步的输出，作为下一步的输入",ha="center",fontsize=16,color="#173f66")
positions=[.75,3.15,5.65,8.55]
labels=[r"$x$",r"$\sqrt{x}$",r"$\cos\sqrt{x}$",r"$1-\cos\sqrt{x}$"]
widths=[1.1,1.3,1.65,2.25]
for x,label,w in zip(positions,labels,widths):
 box=FancyBboxPatch((x-w/2,.85),w,.8,boxstyle="round,pad=.08",facecolor="#eff6fc",edgecolor="#1769aa",lw=1.6)
 ax.add_patch(box);ax.text(x,1.25,label,ha="center",va="center",fontsize=20)
ops=["开平方","取余弦","用1减去它"]
for i,op in enumerate(ops):
 left=positions[i]+widths[i]/2+.13;right=positions[i+1]-widths[i+1]/2-.13
 ax.annotate("",xy=(right,1.25),xytext=(left,1.25),arrowprops=dict(arrowstyle="->",color="#526b80",lw=1.7))
 ax.text((left+right)/2,1.88,op,ha="center",fontsize=12)
ax.text(5,.28,"原题右段中 x>0：按箭头依次运算，不能交换顺序。",ha="center",fontsize=12,color="#526b80")
fig.tight_layout()
b=pathlib.Path(__file__).with_suffix("");fig.savefig(str(b)+".png",bbox_inches="tight");fig.savefig(str(b)+".svg",bbox_inches="tight")
