from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

out = Path(__file__).resolve().parent
font = font_manager.FontProperties(fname=r'C:\Windows\Fonts\msyh.ttc')
plt.rcParams.update({'font.family':font.get_name(), 'axes.unicode_minus':False, 'font.size':12})
blue, orange = '#2465a7', '#ce6a35'

def axes(ax):
    ax.axhline(0,color='#8795a3',lw=.8)
    ax.axvline(0,color='#8795a3',lw=.8)
    ax.spines[['top','right']].set_visible(False)
    ax.grid(alpha=.15)
    ax.set_xlabel('x'); ax.set_ylabel('y',rotation=0)

fig, aa = plt.subplots(2,2,figsize=(10,8),dpi=150)
x = np.linspace(-2,2,400)
for ax in aa.ravel(): axes(ax)
aa[0,0].plot(x,x*x,c=blue,lw=2); aa[0,0].set_title(r'$y=x^2$'+'\n定义域：全体实数')
aa[0,1].plot(x,x**3,c=blue,lw=2); aa[0,1].set_title(r'$y=x^3$'+'\n定义域：全体实数')
for x in [np.linspace(-3,-.18,300),np.linspace(.18,3,300)]: aa[1,0].plot(x,1/x,c=blue,lw=2)
aa[1,0].axvline(0,c=orange,ls='--',lw=1.3)
aa[1,0].set_title(r'$y=x^{-1}=\frac{1}{x}$'+'\n定义域：x ≠ 0（虚线不是图像）')
x=np.linspace(0,4,400)
aa[1,1].plot(x,np.sqrt(x),c=blue,lw=2); aa[1,1].scatter([0],[0],c=blue,zorder=3)
aa[1,1].set_title(r'$y=x^{\frac{1}{2}}=\sqrt{x}$'+'\n定义域：x ≥ 0')
fig.tight_layout(pad=2.2); fig.savefig(out/'02-幂函数与允许输入.png',facecolor='white'); plt.close(fig)

fig,aa=plt.subplots(2,2,figsize=(11,8),dpi=150)
for ax in aa.ravel(): axes(ax)
x=np.linspace(-2*np.pi,2*np.pi,900)
aa[0,0].plot(x,np.sin(x),c=blue,lw=2,label=r'$\sin x$')
aa[0,0].plot(x,np.cos(x),c=orange,lw=2,label=r'$\cos x$')
aa[0,0].set_xticks([-2*np.pi,-np.pi,0,np.pi,2*np.pi],['−2π','−π','0','π','2π'])
aa[0,0].set_yticks([-1,0,1]); aa[0,0].set_ylim(-1.5,1.5)
aa[0,0].set_title('正弦、余弦：每隔 2π 重复'); aa[0,0].legend(loc='lower left',fontsize=11)
for k in [-1,0,1]:
    x=np.linspace(-np.pi/2+.06+k*np.pi,np.pi/2-.06+k*np.pi,350)
    aa[0,1].plot(x,np.tan(x),c=blue,lw=2)
for x in [-3*np.pi/2,-np.pi/2,np.pi/2,3*np.pi/2]: aa[0,1].axvline(x,c=orange,ls='--',lw=1)
aa[0,1].set_ylim(-4,4); aa[0,1].set_xticks([-np.pi,0,np.pi],['−π','0','π'])
aa[0,1].set_title('正切：每隔 π 重复\n橙虚线处没有函数值')
x=np.linspace(-1,1,400)
aa[1,0].plot(x,np.arcsin(x),c=blue,lw=2)
aa[1,0].scatter([-1,1],[-np.pi/2,np.pi/2],c=blue,zorder=3)
aa[1,0].set_yticks([-np.pi/2,0,np.pi/2],[r'$-\frac{\pi}{2}$','0',r'$\frac{\pi}{2}$'])
aa[1,0].set_xticks([-1,0,1]); aa[1,0].set_title(r'$y=\arcsin x$'+'\n输入在[−1,1]；输出取图示主值')
x=np.linspace(-7,7,800)
aa[1,1].plot(x,np.arctan(x),c=blue,lw=2)
for y in [-np.pi/2,np.pi/2]: aa[1,1].axhline(y,c=orange,ls='--',lw=1)
aa[1,1].set_yticks([-np.pi/2,0,np.pi/2],[r'$-\frac{\pi}{2}$','0',r'$\frac{\pi}{2}$'])
aa[1,1].set_ylim(-1.9,1.9); aa[1,1].set_title(r'$y=\arctan x$'+'\n输入任意实数；输出不到两条橙线')
fig.tight_layout(pad=2.2); fig.savefig(out/'03-三角周期与反函数主值.png',facecolor='white'); plt.close(fig)

fig,ax=plt.subplots(figsize=(9,5.6),dpi=150)
axes(ax)
ax.add_patch(Rectangle((-1,0),1,1,facecolor=blue,alpha=.12,edgecolor=blue,lw=2))
ax.add_patch(Rectangle((0,0),1,1,facecolor=orange,alpha=.12,edgecolor=orange,lw=2))
for s,c in [(-1,blue),(1,orange)]:
    ax.add_patch(Rectangle((s*.6-.08,.55),.16,.13,facecolor=c,alpha=.65))
    ax.scatter([s*.6],[.615],c=c,zorder=4)
ax.annotate('',xy=(.51,.615),xytext=(-.51,.615),arrowprops={'arrowstyle':'<->','color':'#626f80'})
ax.text(-.6,.78,r'$(-x,y)$',ha='center');ax.text(.6,.78,r'$(x,y)$',ha='center')
ax.text(0,1.15,'同一高度、左右配对的小块面积相等',ha='center',fontsize=14)
ax.text(0,-.27,r'$f(-x,y)=-f(x,y)$'+'：两块贡献相消',ha='center',fontsize=14)
ax.text(0,-.43,r'$f(-x,y)=f(x,y)$'+'：两块贡献相加',ha='center',fontsize=14)
ax.set_xlim(-1.3,1.3);ax.set_ylim(-.55,1.35);ax.set_xticks([-1,0,1]);ax.set_yticks([0,1]);ax.set_aspect('equal')
ax.set_title('一般对称矩形的左右配对（不是原题区域）',fontsize=15,pad=14)
fig.tight_layout(pad=1.8);fig.savefig(out/'04-对称区域的左右配对.png',facecolor='white');plt.close(fig)
