from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
root=Path(__file__).resolve().parent
font=font_manager.FontProperties(fname=r'C:\Windows\Fonts\msyh.ttc')
plt.rcParams['font.family']=font.get_name()
plt.rcParams['axes.unicode_minus']=False
fig,axs=plt.subplots(2,2,figsize=(10,8),dpi=150)
pairs=[(np.linspace(-3,3,500),lambda x:np.exp(x),r'$y=e^x$','向右，输出不断增大'),
(np.linspace(-3,3,500),lambda x:np.exp(-x),r'$y=e^{-x}$','向左，输出不断增大'),
(np.linspace(-4*np.pi,4*np.pi,1000),lambda x:np.cos(x),r'$y=\cos x$','所有输出都在 −1 与 1 之间'),
(np.linspace(-4*np.pi,4*np.pi,1200),lambda x:np.exp(x/4)*np.cos(x),r'$y=e^{\frac{x}{4}}\cos x$','余弦等于 1 处的输出随指数增大')]
for a,(x,f,title,desc) in zip(axs.ravel(),pairs):
 a.axhline(0,color='#929da8',lw=.8);a.axvline(0,color='#929da8',lw=.8)
 a.plot(x,f(x),color='#2465a7',lw=2)
 a.set_title(title+'\n'+desc,fontsize=14,pad=10)
 a.set_xlabel('输入 x');a.set_ylabel('输出 y');a.grid(alpha=.18)
 a.spines[['top','right']].set_visible(False)
a=axs[1,0]
for y in [-1,1]: a.axhline(y,color='#b57720',ls='--',lw=1)
a.set_ylim(-1.55,1.55)
a=axs[1,1]
p=2*np.pi*np.arange(-2,3)
a.scatter(p,np.exp(p/4),c='#d36331',zorder=4,s=25)
a.set_ylim(-20,27)
fig.tight_layout(pad=2.2)
fig.savefig(root/'01-全实轴上指数与振荡解.png',facecolor='white')
plt.close(fig)
