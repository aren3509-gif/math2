from pathlib import Path
import os
import sys
ROOT = Path(r'D:\ChatGPT\数二手册\带学系统')
os.environ['MPLCONFIGDIR'] = str(ROOT / '资料/图解/缓存/matplotlib')
sys.path.insert(0, str(Path(r'D:\ChatGPT\数二手册\数二手册word版\work\agents\figures-typeset\vendor')))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np

OUT = ROOT / '资料/图解'
OUT.mkdir(parents=True, exist_ok=True)
FONT = FontProperties(fname=r'C:\Windows\Fonts\msyh.ttc')
plt.rcParams.update({'font.family': FONT.get_name(), 'mathtext.fontset': 'dejavuserif',
                     'axes.unicode_minus': False, 'svg.fonttype': 'path'})
navy, teal, red, grey = '#173F68', '#007F82', '#BA3C27', '#AFBBC8'
fig, axes = plt.subplots(1, 2, figsize=(12, 6.5), dpi=180)
fig.patch.set_facecolor('white')
fig.suptitle('连续：靠近时趋向的值，要与点上的实际取值一致',
             fontsize=19, fontweight='bold', y=.965, color=navy)
fig.text(.5, .865, r'教学示意：$x\ne0$ 时，$f(x)=x+1$；$x=0$ 时，$f(0)=a$',
         ha='center', fontsize=14, color='#253746')
for ax, a, title, bottom in zip(axes, [3, 1],
        ['取 a = 3：接不上', '取 a = 1：接上了'],
        ['趋近值 1 ≠ 点值 3：不连续', '趋近值 1 = 点值 1：连续']):
    ax.set_xlim(-1.3, 1.3)
    ax.set_ylim(-.4, 3.65)
    for side in ['top', 'right']:
        ax.spines[side].set_visible(False)
    ax.spines['left'].set_position('zero')
    ax.spines['bottom'].set_position('zero')
    for side in ['left', 'bottom']:
        ax.spines[side].set_color(grey)
    ax.set_xticks([-1, 0, 1])
    ax.set_yticks([1, 2, 3])
    ax.tick_params(labelsize=11, color=grey, length=3)
    ax.text(1.23, -.30, '$x$', fontsize=14, color=navy)
    ax.text(.06, 3.48, '$y$', fontsize=14, color=navy)
    for interval in [np.linspace(-1.2, -.015, 150), np.linspace(.015, 1.2, 150)]:
        ax.plot(interval, interval+1, lw=2.7, color=navy, zorder=3)
    for start, finish in [((-.9, .1), (-.22, .78)), ((.9, 1.9), (.22, 1.22))]:
        ax.annotate('', xy=finish, xytext=start,
                    arrowprops={'arrowstyle': '-|>', 'color': teal, 'lw': 2.5,
                                'mutation_scale': 16}, zorder=4)
    ax.set_title(title, fontsize=16, color=red if a == 3 else teal, pad=13, fontweight='bold')
    if a == 3:
        ax.scatter([0], [1], s=115, facecolor='white', edgecolor=navy, linewidth=2.2, zorder=6)
        ax.scatter([0], [3], s=95, color=red, zorder=6)
        ax.annotate('实心点：实际取值3', xy=(0, 3), xytext=(-1.16, 3.4),
                    fontsize=12, color=red,
                    arrowprops={'arrowstyle': '->', 'color': red, 'lw': 1.2})
        ax.annotate('空心处：两边都趋向1', xy=(0, 1), xytext=(-1.18, 2.25),
                    fontsize=12, color=navy,
                    arrowprops={'arrowstyle': '->', 'color': navy, 'lw': 1.2})
    else:
        ax.scatter([0], [1], s=110, color=teal, zorder=6)
        ax.annotate('实际取值也是1', xy=(0, 1), xytext=(-1.16, 2.8),
                    fontsize=12, color=teal,
                    arrowprops={'arrowstyle': '->', 'color': teal, 'lw': 1.2})
    ax.text(.5, -.19, bottom, transform=ax.transAxes, ha='center',
            fontsize=14, fontweight='bold', color=red if a == 3 else teal)
fig.subplots_adjust(left=.065, right=.97, bottom=.18, top=.73, wspace=.23)
fig.savefig(OUT / '连续-点值与趋近值.png', facecolor='white')
fig.savefig(OUT / '连续-点值与趋近值.svg', facecolor='white')
print(OUT / '连续-点值与趋近值.png')
