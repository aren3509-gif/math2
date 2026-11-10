from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"]="Microsoft YaHei"
plt.rcParams["axes.unicode_minus"]=False
b=Path(__file__).parent
fig,axs=plt.subplots(1,2,figsize=(10,4),dpi=160)
x=np.linspace(-2.2,2.2,400)
for ax,n in zip(axs,[2,3]):
 ax.plot(x,x**n,color="#1769aa",lw=2);ax.axhline(0,color="#8696a5",lw=1);ax.axvline(0,color="#8696a5",lw=1)
 ax.scatter([-2,2],[(-2)**n,2**n],color="#d36824",zorder=4);ax.set_xlabel("输入 x");ax.set_ylabel("输出 y");ax.grid(alpha=.15)
 if n==2:
  ax.set_title(r"偶函数 $f(x)=x^2$：相反输入同高");ax.plot([-2,2],[4,4],ls="--",color="#d36824")
 else:
  ax.set_title(r"奇函数 $f(x)=x^3$：关于原点成对");ax.plot([-2,2],[-8,8],ls="--",color="#d36824")
fig.text(.5,.01,"定义域均为全体实数；图辅助理解，代入−x的恒等式说明全部输入。",ha="center",fontsize=10)
fig.tight_layout(rect=[0,.06,1,1])
for ext in ['png','svg']:fig.savefig(b/('09-奇偶性与对称.'+ext),bbox_inches='tight')
plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(10,3.6),dpi=160)
x=np.linspace(0,4*np.pi,500);axs[0].plot(x,np.cos(x),color="#1769aa",lw=2)
axs[0].set_xticks([0,2*np.pi,4*np.pi],["0",r"$2\pi$",r"$4\pi$"]);axs[0].set_title(r"$\cos(x+2\pi)=\cos x$")
axs[0].annotate("",xy=(2*np.pi,1.15),xytext=(0,1.15),arrowprops=dict(arrowstyle='<->'));axs[0].text(np.pi,1.23,r"$T=2\pi$",ha='center');axs[0].set_ylim(-1.3,1.55)
axs[1].plot([0,4],[1,1],color="#1769aa",lw=2);axs[1].set_ylim(0,2);axs[1].set_title(r"常数函数 $f(x)=1$");axs[1].text(2,.5,"任意正间隔都能重复\n没有最小正周期",ha='center',fontsize=12)
for ax in axs:ax.set_xlabel('输入 x');ax.set_ylabel('输出 y');ax.grid(alpha=.15)
fig.text(.5,.01,"三角图使用弧度；一整圈为2π。有限图形不代替全部输入的周期验证。",ha='center',fontsize=10)
fig.tight_layout(rect=[0,.06,1,1])
for ext in ['png','svg']:fig.savefig(b/('10-周期性与固定间隔.'+ext),bbox_inches='tight')
