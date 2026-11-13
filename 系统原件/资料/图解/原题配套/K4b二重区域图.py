from pathlib import Path
import os
os.environ['MPLCONFIGDIR']='/tmp/math2-mpl-cache'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
root=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc').get_name(),'axes.unicode_minus':False,'font.size':12,'svg.fonttype':'none'})
figs=[]
def save(name,fn):
 fig,ax=plt.subplots(figsize=(6.4,5.4));fn(ax);ax.set_xlabel('$x$');ax.set_ylabel('$y$',rotation=0);ax.grid(alpha=.2);ax.set_aspect('equal',adjustable='box');fig.tight_layout();fig.savefig(root/(name+'.png'),dpi=150);fig.savefig(root/(name+'.svg'));figs.append((name,fig));plt.close(fig)
def patch(ax,x,y):ax.fill(x,y,color='#d1e9f4');ax.plot(x,y,color='#176e8b',lw=2)
def q2020(ax):
 x=np.linspace(0,1,400);patch(ax,np.r_[x,1,0],np.r_[x*x,0,0]);ax.plot([.7,.7],[0,.49],c='#cc6b23',lw=3);ax.plot([.5,1],[.25,.25],c='#4b9456',lw=3);ax.text(.72,.10,r'$0\leq y\leq x^2$',fontsize=12);ax.text(.52,.28,r'$\sqrt{y}\leq x\leq1$',fontsize=12);ax.text(.13,.75,r'$y=x^2$',color='#176e8b');ax.scatter([0,1,1],[0,0,1],s=20);ax.set(xlim=(-.1,1.15),ylim=(-.1,1.15),title='2020年第10题：同一区域，两种切片')
def q2017(ax):
 patch(ax,[0,1,1,0],[0,0,1,0]);ax.plot([.65,.65],[0,.65],c='#cc6b23',lw=3);ax.plot([.3,1],[.3,.3],c='#4b9456',lw=3);ax.text(.15,.72,r'$y=x$');ax.text(.67,.1,r'$0\leq y\leq x$');ax.set(xlim=(-.1,1.15),ylim=(-.1,1.15),title='2017年第13题：竖切片长度为x')
def q2025(ax):
 x=np.linspace(-2,2,500);ax.fill_between(x,4-x*x,4,color='#d1e9f4');ax.plot(x,4-x*x,c='#176e8b',lw=2);ax.plot([-2,2],[4,4],c='#176e8b',lw=2);s=np.sqrt(2);ax.plot([-2,-s],[2,2],c='#cc6b23',lw=4);ax.plot([s,2],[2,2],c='#cc6b23',lw=4);ax.plot([-s,s],[2,2],c='#9b9b9b',ls='--');ax.text(-.65,2.15,'中间空白不积分',fontsize=11);ax.scatter([0],[2],marker='x',c='#bd3232');ax.text(.08,1.75,'(0,2)在域外');ax.set(xlim=(-2.3,2.3),ylim=(-.2,4.5),title='2025年第5题：水平切片分为两段')
def q2024(ax):
 th=np.linspace(np.arctan(1/3),np.arctan(3),350);l=np.sqrt((1/3)/(np.sin(th)*np.cos(th)));u=np.sqrt(3/(np.sin(th)*np.cos(th)));patch(ax,np.r_[l*np.cos(th),u[::-1]*np.cos(th[::-1]),l[0]*np.cos(th[0])],np.r_[l*np.sin(th),u[::-1]*np.sin(th[::-1]),l[0]*np.sin(th[0])]);tt=np.pi/4;rr=[np.sqrt((1/3)/.5),np.sqrt(3/.5)];ax.plot(np.array(rr)*np.cos(tt),np.array(rr)*np.sin(tt),c='#cc6b23',lw=3);ax.plot([0,3.2],[0,3.2],ls='--',c='gray');ax.text(.1,2.7,'关于 y=x 交换对称');ax.text(1.6,.2,r'$y=\frac{x}{3}$');ax.set(xlim=(0,3.5),ylim=(0,3.5),title='2024年第17题：射线与双曲线围成的区域')
def q2023(ax):
 th=np.linspace(0,np.pi/3,400);a=1-np.sin(th)*np.cos(th);l=1/np.sqrt(a);u=np.sqrt(2/a);patch(ax,np.r_[l*np.cos(th),u[::-1]*np.cos(th[::-1]),l[0]],np.r_[l*np.sin(th),u[::-1]*np.sin(th[::-1]),0]);ax.text(.05,1.9,r'$0\leq\theta\leq\frac{\pi}{3}$');ax.text(.05,1.65,r'$1\leq r^2(1-\sin\theta\cos\theta)\leq2$',fontsize=11);ax.set(xlim=(0,2.1),ylim=(0,2.1),title='2023年第20题：径界随角度改变')
def q25big(ax):
 th=np.linspace(0,np.pi/2,400);rr=4*np.minimum(np.sin(th),np.cos(th));patch(ax,np.r_[0,rr*np.cos(th),0],np.r_[0,rr*np.sin(th),0]);t=np.linspace(0,2*np.pi,450);ax.plot(2+2*np.cos(t),2*np.sin(t),ls='--',c='gray');ax.plot(2*np.cos(t),2+2*np.sin(t),ls='--',c='gray');ax.plot([0,2.8],[0,2.8],ls='--',c='#cc6b23');ax.text(.1,3.5,r'$r\leq\min(4\sin\theta,4\cos\theta)$',fontsize=11);ax.set(xlim=(-.2,4.3),ylim=(-.2,4.3),title='2025年第20题：交集取较小径上界')
def q20big(ax):
 patch(ax,[1,2,2,1,1],[0,0,2,1,0]);ax.plot([1.5,1.5],[0,1.5],c='#cc6b23',lw=3);ax.text(.9,2.25,r'$1\leq x\leq2,\ 0\leq y\leq x$');ax.set(xlim=(0,2.5),ylim=(-.1,2.6),title='2020年第19题：直角切片与内层比例换元')
def q19big(ax):
 th=np.linspace(np.pi/4,3*np.pi/4,400);r=np.sin(th)**2;patch(ax,np.r_[0,r*np.cos(th),0],np.r_[0,r*np.sin(th),0]);ax.plot([0,1],[0,1],ls='--',c='gray');ax.plot([0,-1],[0,1],ls='--',c='gray');ax.text(-.65,1.18,r'$r\leq\sin^2\theta$');ax.text(-.75,1.38,r'$\frac{\pi}{4}\leq\theta\leq\frac{3\pi}{4}$');ax.set(xlim=(-1.1,1.1),ylim=(-.1,1.6),title='2019年第18题：非圆径界与左右对称')
def q18big(ax):
 t=np.linspace(0,2*np.pi,500);x=t-np.sin(t);y=1-np.cos(t);ax.fill_between(x,0,y,color='#d1e9f4');ax.plot(x,y,c='#176e8b',lw=2);ax.plot([np.pi,np.pi],[0,2.5],ls='--',c='#cc6b23');ax.text(2.35,2.25,r'$x=\pi$');ax.set(xlim=(-.2,6.5),ylim=(-.1,2.8),title='2018年第17题：摆线下方区域关于x=π对称')
for name,fn in [('原题-2020Q10抛物线换序',q2020),('原题-2017Q13三角换序',q2017),('原题-2025Q05两段换序',q2025),('原题-2024Q17双曲线射线',q2024),('原题-2023Q20非圆径界',q2023),('原题-2025Q20两圆交集',q25big),('原题-2020Q19比例换元',q20big),('原题-2019Q18非圆径界',q19big),('原题-2018Q17摆线区域',q18big)]:save(name,fn)
# Re-open rendered PNG files as a contact sheet for actual visual inspection.
from PIL import Image,ImageOps,ImageDraw
thumbs=[]
for name,_ in figs:
 im=Image.open(root/(name+'.png')).convert('RGB');im.thumbnail((550,470));thumbs.append(im)
sheet=Image.new('RGB',(1650,1410),'white')
for i,im in enumerate(thumbs):sheet.paste(im,((i%3)*550,(i//3)*470))
sheet.save('/tmp/K4b二重区域图拼页.png')
