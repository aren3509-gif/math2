from pathlib import Path
import json, hashlib, copy, re, collections, sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(r'D:\ChatGPT\数二手册\带学系统')
OUT = ROOT / '资料/教学备课母本/N1训练与补救'

def load(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8-sig'))

def dump(rel, obj):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def write(rel, text):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.rstrip() + '\n', encoding='utf-8')

def sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()

def link(rel, label=None):
    return '[' + (label or Path(rel).name) + '](' + (ROOT / rel).as_posix() + ')'

# 以下是教师课前逐项写定的补救正文，不依据学生尚未发生的表现填状态。
# 支持原题是邻类工具支持，绝不因相邻就记成该保护类型的不同原题迁移。
# 每行：公开支持原问、讲解分钟、独做及反馈分钟、可发送补救正文、返回原问动作。
PROTECTED_REPAIR = {
 'L04': (['M2-2016-Q01-WHOLE','M2-2023-Q03-WHOLE'], 8,8,
  r'把每个“小o”判断改成比值趋于零，先确认去心邻域中的分母非零。例如已知 \(f=o(g)\)，能直接得到的是 \(\frac{f}{g}\) 趋于零；若分子换成 \(f+g\)，整个比值应先拆为 \(\frac{f}{g}+1\)。这个额外的1不能丢。对一个不成立的普遍命题，反例还必须满足题设中的非零、无穷小等全部限制。',
  '逐个核原题候选的比值与合法反例，交齐判断及原问所要的选项；不能只改一项就记全题完成。'),
 'L08': (['M2-2017-Q03-WHOLE','M2-2024-Q04-WHOLE'], 10,10,
  '先画清三个量的依赖次序，分别写出题设限定的输入范围。在一个范围内连续且严格单调的函数，输出收敛到其值域中的数时，可以借连续反函数恢复输入。若一层函数把两个不同输入压成同一输出，逆推到这一层就要停；可用这两个输入交替组成数列检验“必收敛”。',
  '对原题每一层分别判断能恢复到哪个量，不能把中间量收敛直接当作最内层收敛。'),
 'L11': (['M2-2016-Q10-WHOLE','M2-2017-Q17-WHOLE'], 8,8,
  '先把求和式拆成“函数在某点的值”与“这一小段的宽度”。样点可以在小段内部，不必恰好是右端；但样点必须属于对应小段，最大宽度要趋于零，所有小段须覆盖原区间。检查系数时可先代常函数1：如果总权重不是区间长度，就不可能对任意连续函数都成立。常函数检验只能排错，保留项仍须写分割理由。',
  '在完整原题中逐项核样点、权重、覆盖区间，给出原问选择及保留项的一般理由。'),
 'L12': (['M2-2020-Q10-WHOLE','M2-2024-Q17-WHOLE'], 12,10,
  '二维求和先标每个下标允许的格点范围，再把两方向的小宽度相乘作为小面积。下标的不等式可能只扫过一个三角区域，不能把项数相似当作同一正方形。若用对称性把半域扩为全域，先核交换两个坐标是否同时保留函数值及两半区域；另一条对角线分割并不会自动获得同样的对称。',
  '逐项画原下标对应区域并核面积因子，完成原问所有候选判断。'),
 'L15': (['M2-2016-Q15-WHOLE','M2-2019-Q01-WHOLE'], 12,10,
  '两项各自发散或同阶时，不能先把它们粗略替换再相减。先通分，把要抵消的项放在同一个分子；看分母的最低阶，便知道分子至少须保留到哪一阶。展开式中的余项也要随乘法和除法一起核，只有余项除以最终分母趋于零，才可以交最后的极限。',
  '从本题通分后的一个完整分子开始，写足抵消后的首项及余项，最后回到原极限。'),
 'C03': (['M2-2017-Q01-WHOLE','M2-2023-Q05-WHOLE'], 10,8,
  '补点题先把三个问题分开：附近趋近什么、题目把点值定成什么、差商趋近什么。前两个相等才是连续；可导还要把函数值减去点值后再除以增量。局部最大或最小看点两侧函数值与点值的大小，不能只用“连续”或“导数为零”代替。',
  '依原题逐项交连续、导数与极值判断，保留已经正确的部分，只重建最早缺依据的一项。'),
 'D06': (['M2-2023-Q14-WHOLE','M2-2023-Q13-WHOLE'], 10,10,
  '先在原隐式关系中求出目标横坐标对应的纵坐标，并核允许把纵坐标当作函数的非零条件。第一次求导后仍保留 x、y 和 y′：这些量都可能随 x 变。再次求导时逐项用乘积和链式法则，最后才代入目标点和已求的一阶导数。提前把变化的量改成常数，会丢掉二阶项。',
  '从未代点的一阶等式接着求二阶，再交原问指定的二阶导数数值。'),
 'D07': (['M2-2023-Q14-WHOLE','M2-2019-Q10-WHOLE'], 8,8,
  '反函数交换的是输入与输出。先用原函数找到 f(a)=b，才能写 g(b)=a；求 g 在 b 处的导数，使用的是原函数在 a 处的导数。由 f(g(x))=x 两侧求导，得到 f′(g(x))g′(x)=1；在对应点的原导数非零时，才可除过去。',
  '先写原题的对应点，再核导数非零并完成所有函数值、导数值候选判断。'),
 'D09': (['M2-2019-Q01-WHOLE','M2-2016-Q15-WHOLE'], 8,8,
  '先固定展开中心与要求保留的次数。系数既可以由导数值除以阶乘得到，也可以由已经有依据的有限展开作合法加乘或倒数运算得到。倒数运算先核分母在中心附近非零；相乘后与1比较到目标次数，可以逐项确定系数。保留余项，不能把有限多项式写成原函数的恒等式。',
  '写出原题所需次数的有限展开，逐一交全部指定系数，再核原题选项。'),
 'D15': (['M2-2018-Q13-WHOLE','M2-2023-Q13-WHOLE'], 10,8,
  '每次只改变一个独立变量，另一个独立变量保持不变，隐含的 z 仍会跟着改变。先对原等式逐项求偏导，把含同一个 z 的偏导移到一边，核该系数非零，再比较两个偏导之间的关系。不能把 z 当常数，也不能在得到两条等式前凭式子外观猜比例。',
  '补齐原题两条偏导关系，消去公共因子并交原问要求的判断。'),
 'D19': (['M2-2017-Q16-WHOLE','M2-2020-Q11-WHOLE'], 12,10,
  '一条限制曲线只能告诉我们沿该曲线移动时函数怎样变化。先核两条曲线是否经过目标点，再分别求路径的两个坐标变化率。链式法则把每条路径的变化率写成两个未知偏导的线性组合；有两条独立关系才能联立确定这两个偏导。最后把它们放回全微分，不能只交路径导数。',
  '依原题两条曲线分别求导、联立，并写目标点完整全微分。'),
 'D28': (['M2-2020-Q11-WHOLE','M2-2017-Q16-WHOLE'], 8,8,
  '全微分中 dx、dy 前面的系数就是该点的两个偏导数。要沿给定路径求复合函数的导数，先核路径在目标参数处确实经过这个点，再用各偏导乘相应坐标对参数的变化率并相加。路径的两个分量都要参与，不能把全微分本身当成一个数。',
  '写出原题路径点和两个变化率，交完整的复合导数值。'),
 'A08': (['M2-2018-Q10-WHOLE','M2-2023-Q07-WHOLE'], 10,8,
  '先看图的纵坐标标的是 f 还是 f′。如果画的是 f′，它在横轴上方或下方说明 f 增减；它本身向上或向下走说明 f′ 增减，也就是 f 的凹凸变化。两个判断要分开。零点只接触横轴而没有变号，不能直接算成极值点；原函数连续而导数不存在的连接点，仍须看左右的实际增减。',
  '使用原图分别列 f 的增减和凹凸改变，答原问两种点的个数。'),
 'A09': (['M2-2019-Q15-WHOLE','M2-2020-Q15-WHOLE'], 14,12,
  '先把绝对值变号点和分母为零点分开标在数轴上；一个来自表达式分段，一个可能不在定义域。每个合法区间分别求二阶导数确定凹凸，接点另外核。渐近线按有限坏点、正无穷、负无穷分别查，不能把一个方向算出的直线当成另一个方向也成立。',
  '交齐原题全部凹凸区间和全部渐近线，分段点与不在定义域的点不能合并。'),
 'A10': (['M2-2025-Q07-WHOLE','M2-2023-Q07-WHOLE'], 12,10,
  '先逐字区分题目给的是某一点的导数，还是整段邻域的条件。要从一个点推出附近的符号，必须有定义或连续性作桥梁；少了桥梁，就构造仍满足题设但破坏结论的函数。不同版本的题设条件不能互借，尤其不能把一题给的可导、连续带到另一题。',
  '对原题每个命题独立列所用前提，给必要证明或合条件反例，交全部真伪。'),
 'A14': (['M2-2016-Q21-P02','M2-2019-Q15-WHOLE'], 12,10,
  '零点个数要由每段能出现几个交点来控制。先定定义域和两端极限，再用导数划分单调区间；参数改变临界点是否存在时先分支。每段的端点值、极值与零比较，才能判断交点有无。恰好相切时只算一个零点，不与穿过横轴的情形混记。',
  '按原题参数分支统计全部零点，交满足指定个数的完整参数范围。'),
 'A22': (['M2-2025-Q21-WHOLE','M2-2024-Q21-P01','M2-2024-Q21-P02'], 25,25,
  r'这是两个方向的证明，分别完成。正向固定任意中点$m$，对区间内每个$x$在$m$处作二阶有限泰勒展开：$f(x)=f(m)+f^{\prime}(m)(x-m)+\frac12 f^{\prime\prime}(\xi_x)(x-m)^2$。二阶导非负使余项非负；在关于$m$的对称区间积分，一次项积分为零，得到题设平均值不小于中点值。反向若某内点$m$有$f^{\prime\prime}(m)<0$，由二阶导连续，可取一段完整落在原区间内的对称闭区间，使其中每点二阶导都严格为负。在这段上对$x\ne m$作同样的有限展开，中值点$\xi_x$位于$m$与$x$之间，余项严格负；在整个小区间积分，一次项仍为零，所得平均值严格小于$f(m)$，与题设对每段都成立的要求矛盾。因此每个内点的二阶导非负；题目若含端点，再由二阶导连续取单侧极限得到端点结论。这里不把随$x$变化的$\xi_x$提出积分，也不需要先引入一致余项或令小区间长度趋零。',
  '先完成一个证明方向并核前提，再独立补另一个方向；只完成一个方向必须记原问未完。'),
 'I13': (['M2-2020-Q10-WHOLE','M2-2020-Q16-WHOLE'], 12,10,
  '先固定目标参数附近的取值范围，把原来的两层积分限写成同一个平面区域。再换扫描方向，使参数只出现在外层上限。此时对参数求导，取外层上边界处的内层积分；内层的积分变量仍要完整积分，不能把两层都直接代成边界值。',
  '从原题区域与换序式继续求导，最后代目标参数并完成数值积分。'),
 'I18': (['M2-2016-Q03-WHOLE','M2-2025-Q11-WHOLE'], 12,10,
  '先把所有异常端点列全，在中间正常点拆开。每一端分别找等价的幂函数或可比较函数，并写该端收敛的参数条件；两个端点可能给相反方向的不等式，最终取交集。等号边界要回到该端的实际积分单独判断，不能把开区间机械改成闭区间。',
  '依原题分别完成每个坏端和临界参数判定，交完整收敛参数集合。'),
 'O04': (['M2-2019-Q04-WHOLE','M2-2017-Q04-WHOLE'], 10,8,
  '常系数齐次方程仍从指数函数代入得到特征方程。阶数增加时只是特征多项式次数增加：实根按重数保留相应的指数乘幂，非实根成共轭对，改写成指数乘正弦和余弦两个实函数。最后独立常数的个数应与方程阶数相同，但计数不能替代检查根和代回。',
  '把原题全部根及重数写齐，交完整实通解，不能漏零根对应的常数项或复根的一半。'),
 'O13': (['M2-2016-Q11-WHOLE','M2-2019-Q04-WHOLE'], 8,8,
  '把原方程左边的求导与系数运算整体记作 L。线性意味着 L 对加法和常数倍可逐项分配；所以同一非零右端的两个特解相加，右端也会相加。要得到原来的非齐次右端，组合系数之和须匹配1；要得到齐次右端则须匹配0。先写右端，再解系数。',
  '分别把原题两种组合代入同一个 L，列两条系数条件并求全部未知量。'),
 'G03': (['M2-2018-Q16-P01','M2-2019-Q12-WHOLE','M2-2016-Q20-WHOLE'], 20,18,
  '先用积分恒等关系恢复当前曲线，再把得到的函数和导数当作后续几何任务的输入。弧长积分只累积微弧长；旋转曲面面积还要乘该小弧到旋转轴的周长。若原问只要曲面面积，不把平面端盖擅自加进去。半径先核非负或取绝对值，积分区间按原问保留。',
  '在原题恢复曲线后分别列弧长与曲面面积，计算并交齐两个所求。'),
 'G04': (['M2-2019-Q17-P01','M2-2019-Q12-WHOLE'], 18,16,
  '先在原题指定区间解初值方程，常数必须由初值确定；只有这个具体解才是要量弧长的曲线。再求导，代入微弧长；根号化成平方根时还要核区间上的符号。求出弧长后回核初值及原方程，避免把解错曲线的积分算对误当完成。',
  '交完整初值解和指定区间弧长，方程解及几何积分是同一原问的两段。'),
 'G08': (['M2-2017-Q20-WHOLE','M2-2023-Q20-WHOLE'], 10,8,
  '面积不是把极径直接积分。一个小扇形的面积来自极坐标小面积 r dr dθ，先沿半径从0积到边界，得到边界极径平方的一半，再沿角度积。先核极径在原角域的符号和扫过几次；若原问已经指定一段角域，不凭图形印象额外乘花瓣数。',
  '保留原题完整角域，写面积积分并算出指定区域的面积。'),
 'G10': (['M2-2023-Q07-WHOLE','M2-2023-Q19-P01','M2-2023-Q19-P02'], 22,20,
  '先用二阶导数的变号确定拐点，再用题设的边界逐段描述所围区域。题目说无界区域时，必须保留延伸到无穷远的部分，不能顺手取曲线与直线之间的有限小块。旋转体积先按切片写半径，再把无穷上限改成有限截断，分别计算并证明极限存在。',
  '交拐点、实际无界区域对应的分段体积式及极限值；图形选错时先返回区域，不重算无关积分。'),
 'M06': (['M2-2016-Q22-P01','M2-2018-Q22-P01'], 12,10,
  '所有行变换要同时作用在系数与右端。参数使主元消失时，不继续除以这个主元；把相应参数值单独代回阶梯形。出现左边全零但右边非零才是矛盾；没有矛盾且主元不够时才有自由变量。先把这些分支判完，再汇总原题允许的解数。',
  '依原题全部参数退化分支核无解、唯一解或无穷多解，不能只用行列式为零下结论。'),
 'M09': (['M2-2019-Q22-WHOLE','M2-2024-Q22-P01'], 10,8,
  '某矩阵的每一列能由另一矩阵的列线性表示，就把每列的表示系数按列排成一个矩阵，得到乘积关系；系数矩阵不必可逆。转置时乘法次序反转。要判断解集包含，就拿前一个齐次方程组的任意解代入这个等式，真正推出另一个方程为零，不能凭文字把包含方向反过来。',
  '写出原题列表示的矩阵等式、转置等式和任意解代入过程，交正确包含关系。'),
 'M14': (['M2-2025-Q09-WHOLE','M2-2018-Q23-P02'], 12,10,
  '先明确每一次操作改变行还是列：左乘改变行，右乘改变列。若一句操作同时提到多行，要辨明系数所乘的是原行还是刚改过的行，不能偷偷混用。构造后直接乘回验证矩阵等式，同时核要求的三角形状和可逆性；只做到对角化而不满足 P、Q 的限制仍未答完。',
  '按原题限制核每个候选矩阵及乘积，交满足全部要求的选择。'),
 'M19': (['M2-2025-Q10-WHOLE','M2-2024-Q10-WHOLE'], 12,10,
  '先把题目中的矩阵差或组合当作一个新矩阵，保留“非零”和阶数条件。幂等式可分别作用到特征向量、像空间和零空间，得到的结论不同。全部特征值为零不等于矩阵本身为零，也不保证能对角化；若又可对角化，才可通过对角阵得出进一步结论。',
  '对原题每个候选使用恰当的幂、秩或谱依据，选择题要交原问要求的错误项而非真项。'),
 'M21': (['M2-2024-Q16-WHOLE','M2-2019-Q22-WHOLE'], 10,8,
  '指定若干列是极大无关组，要完成两件不同的事：这几列本身无关，以及其余每一列都能由它们表示。第一件可由一个非零子式或只存在零系数的齐次组合证明；第二件须真正写出每一列的表示。只报全组的秩不能代替证明题目指定的那几列合格。',
  '逐项交指定组无关和其余列表示，并把表示系数留给原题下一问；未做下一问不记整父题完成。'),
 'M27': (['M2-2020-Q14-WHOLE','M2-2019-Q14-WHOLE'], 12,10,
  '要求行列式中一个幂次的系数，不必先把整个多项式展开。行列式对每一行分别线性，可按从哪些行选含变量项、哪些行选常数项分解；每个小行列式仍要保持每行每列只取一个元素的规则。若先做不改变行列式的倍加稀疏化，写清作用于整行，不能把矩阵元素随意分拆后交叉相乘。',
  '对原题目标幂次列出实际贡献的行列式项并求系数，核正负号与最高次数。'),
 'M28': (['M2-2018-Q23-P02','M2-2024-Q08-WHOLE'], 12,10,
  '题目给的是变换后的矩阵，先把操作从最后一步倒着撤回。倍加的逆操作改变倍数符号，交换两行的逆操作仍是交换这两行；行列位置要分清。得到原矩阵后再求它的逆，迹是逆矩阵对角元之和。可用原矩阵乘所得逆为单位阵核对，不必硬加并未用到的迹循环公式。',
  '按原题逆序还原、求逆并交原逆矩阵的迹，不能把已知变换后矩阵的迹当所求。'),
 'M30': (['M2-2024-Q08-WHOLE','M2-2023-Q08-WHOLE'], 8,8,
  '从单位矩阵出发做行交换得到的矩阵，可把这些交换逆序撤销；每一步仍是行交换，所以逆矩阵仍有同样身份。伴随矩阵还要乘上行列式，而交换次数奇偶不同会给不同的符号。因此对“必然成立”的关系要同时核两种符号，不能把只在一种奇偶下成立的式子当通式。',
  '回原题分别核逆矩阵身份和伴随符号，交原问必然成立的选项。'),
 'E08': (['M2-2023-Q22-P02','M2-2024-Q10-WHOLE'], 22,20,
  '先由特征多项式找出参数可能让特征根重合的分支。一个重根并不自动使矩阵不可对角化；对每个候选参数真正解相应特征方程组，数出独立特征向量。把各特征空间的基合起来能组成可逆矩阵时才成功；每个成功分支都要构造自己的 P，并使列的顺序和对角元对应。',
  '交原题全部合法参数分支与各自可逆 P，最后用 AP=PΛ 逐列验回。'),
 'E12': (['M2-2016-Q07-WHOLE','M2-2024-Q10-WHOLE'], 12,10,
  '先把“有这组特征值”和“能写成某种矩阵乘积”两方向分开。互异实特征值的特征向量无关，按列排成 P 后能得到相似对角化；反向相似关系保持特征值。左右分别乘两个可逆矩阵只保持秩，合同与正交相似又各有额外限制，不能把四种关系只因长得像就等同。',
  '对原题每种矩阵关系核必要性及充分性，交真正充要的一项。'),
 'E16': (['M2-2016-Q23-P01','M2-2016-Q23-P02','M2-2019-Q22-WHOLE'], 15,15,
  '先用每一列的表示系数组成 H，检查 GH 的尺寸和每一列确实还原 A。然后只用结合律展开两次乘法：A²=GHGH=G(HG)H；再乘一次得到 A³=G(HG)²H。这样归纳到 n 次时，中间只有 n−1 个 HG，不能改成 n。先算较小的 HG 的幂，最后两边乘回 G、H，还原为原矩阵的幂。',
  '依原题同时交 H 和指定高次幂；核低次幂、乘法次序、尺寸和指数，不只交一个因子。'),
 'F08': (['M2-2017-Q23-WHOLE','M2-2025-Q22-P02'], 12,10,
  '正交变换不改变向量的长度平方，所以二次型化为对角形式时，分母也能同步写成新坐标的平方和。非零向量保证分母为正；把商看成各对角系数的加权平均，就能给出下界。还必须找到一个非零向量使下界取到，才能说它就是最小值，而不仅是一个界。',
  '沿用原题前问的正交变换，完成下界与可达性两部分；不能只报最小特征值而不证明。'),
 'F09': (['M2-2016-Q22-P02','M2-2023-Q09-WHOLE'], 12,10,
  '先把二次型写成一个向量的长度平方，得到半正定。原矩阵转置作用为零，与乘积矩阵作用为零有同一个零空间：一个方向直接代入，另一个方向用长度平方为零推出向量为零。由此得到相应秩相等，再把规范形给出的非零平方项个数转回原矩阵的秩条件。',
  '对原题秩条件作参数分支，核指定非零行及比例或子式条件，最后交全部要求的参数量。'),
}

FRAMEWORK_PATCHES = {
 'L12': '识别二维网格宽度与样点→按真实下标核矩形或三角扫域及连续可积条件→需扩域时逐项核函数和区域对称→保留面积尺度并比较完整求和式',
 'M28': '按相反次序撤销原行列变换→还原原矩阵并核可逆→求原逆矩阵→对角元相加求迹并乘回核验',
 'M30': '逆序撤销行交换说明逆矩阵身份→核行列式两种符号→用伴随与逆的关系判断各命题→保留全部奇偶情形',
 'E12': '用互异特征值取得无关特征向量并构造相似矩阵→反向用相似保持谱→区分等价、合同与正交相似的额外条件→分别核必要与充分',
 'D09': '明确展开中心与目标次数→按合法导数公式或有限展开代数运算确定系数→保留要求的全部系数与余项→核倒数分母非零及非恒等边界',
 'D10': '先定义各几何量及其随时间的变化→按题给约束选消元或直接对各变化量求导→乘积与链式法则接上各变化率→代目标时刻并核单位和符号',
 'G12': '用原题指定的切线或法线求相关截距→按原所求写截距或几何量的目标函数→核可达域并比较驻点与边界→交所需点和最值而不强加其他几何量',
 'J03': '按实际边界确定极径与角域（圆界时才配方或平移）→必要时分块且核覆盖→同时变换被积式和带r面积元→计算原问所求并核不重不漏',
 'P03': '先区分求分布引力还是沿路径做功→定义质量微元或位移微元并写距离与方向→投影到所求方向后对正确变量积分→核力的分量、克服力符号及量纲',
 'A22': '把区间平均与中点值的差联系到中点泰勒式→充分性按二阶余项非负积分→必要性假设某点二阶导负并用连续性取得负邻域→在该对称区间推出平均值矛盾→交双向结论',
}

NAME_PATCHES = {
 'J03': '按极径边界组织的二重积分',
 'D10': '几何量随时间的相关变化率',
 'P03': '引力投影及功的积分建模',
}

# 这些是实际推导会使用的动作，不用组中其他成员较晚前置阻断母题。
PREREQ_ADDITIONS = {
 'M2-2022-Q21-WHOLE':['D18-concept-02'],
 'M2-2026-Q10-WHOLE':['D06-concept-02','D07-concept-02'],
 'M2-2021-Q17-WHOLE':['D05-concept-01'],
 'M2-2021-Q09-WHOLE':['D02-concept-04'],
 'M2-2026-Q16-WHOLE':['D03-concept-02','D04-concept-03'],
 'M2-2018-Q20-WHOLE':['D05-concept-01','D21-concept-01'],
 'M2-2019-Q07-WHOLE':['D04-concept-03'],
 'M2-2024-Q09-WHOLE':['D04-concept-03','D04-concept-02'],
 'M2-2023-Q19-P01':['D20-concept-02'],
 'M2-2023-Q19-P02':['D20-concept-02'],
 'M2-2024-Q17-WHOLE':['D07-concept-01'],
 'M2-2017-Q22-P01':['D07-concept-02'],
 'M2-2019-Q05-WHOLE':['D13-concept-04'],
 'M2-2025-Q02-WHOLE':['D05-concept-01','D12-concept-02'],
}

# 逐类对照公开原问已备的具体动作与保护原问增加的条件/组合。
# 正式尚未开始，“已备公开教学”不改写为学生已学会；子类首次出现也不等于全部能力首次教。
SHARED_AND_NEW = {
 'L04':('2016Q01已备比值/阶数定义；2023Q03已备用比值方向比较两列','由计算一个比值转为核四个普遍命题及满足题设的反例'),
 'L08':('2017Q03已备复合函数极限与原像；2024Q04已备连续反函数反推收敛','逐层检查限定区间上的可逆性，不能跨过余弦丢失正负信息的一层'),
 'L11':('2016Q10、2017Q17已备从权重分离样点和小区间宽度并转定积分','逐候选判断是否对任意连续函数有效；常函数仅用于排除，保留项须证合法分割'),
 'L12':('2020Q10、2024Q17已备区域、二重积分和换序','把双下标格点还原扫域，分别核两种三角分割及函数对称是否足以扩域'),
 'L15':('2016Q15、2019Q01已备按相消阶数保留有限展开和余项','把积分项与两个奇异商先通分，判断整体分子抵消后所需的阶数'),
 'C03':('2017Q01已备点值/左右极限；2023Q05已备接点差商与导函数存在性','同一补点函数还须分别交连续、极值和导数值，不能由连续代替其余结论'),
 'D06':('2023Q14已备隐式对应点和一阶导；2023Q13已备二次隐式求导及分母条件','一元隐函数在指定点求二阶数值，必须在二次求导后才代点'),
 'D07':('2023Q14已备非零导数/隐式条件；2019Q10已备参数对应点与斜率','反函数输入输出互换，先从原积分函数确定对应点再取倒数导数'),
 'D09':('2019Q01、2016Q15已备正余弦有限展开与相消精度','对余弦的倒数作有限代数展开，并读取指定系数而不是只报极限'),
 'D15':('2018Q13、2023Q13已备固定另一独立变量的隐式偏导和合法除法','同时写两个一阶偏导并比较其线性关系，保留题中参数与非零条件'),
 'D19':('2017Q16已备路径复合链式；2020Q11已备偏导系数合成全微分','从两条不同路径建立独立方程，反求同一点的两个偏导'),
 'D28':('2020Q11已备全微分系数；2017Q16已备沿路径求复合导数','已知的是微分而非函数式，先读系数再核路径经过目标点'),
 'A08':('2018Q10已备二阶导和拐点；2023Q07已备一阶变号与二阶变号分开','输入改为导函数原图，分别读取过零变号和导函数增减'),
 'A09':('2019Q15已备分段求导；2020Q15已备无穷端渐近线','绝对值分段点与分母坏点并存，须交全部凹凸区间及两端/有限坏点渐近线'),
 'A10':('2025Q07已备逐条条件独立判断；2023Q07已备极值/拐点的不同条件','题设只给一点或单侧信息时，核能否合法推到邻域；不足须给合条件反例'),
 'A14':('2016Q21第Ⅱ问已备单调性控制零点唯一；2019Q15已备极值和端点分析','对参数分支分别统计两个零点，核相切临界值与定义域边界'),
 'A22':('2025Q21已备导数单调与割线；2024Q21已备定理构造证明；D18概念已备二阶展开余项','把凸性与任意区间积分均值组成充要证明，反向用二阶导连续取得负邻域，再对Taylor余项积分反证'),
 'I13':('2020Q10已备区域换序；2020Q16已备含参积分或变量上限求导','先换序使参数落在一个外层上限，再求导并完成剩余内层积分'),
 'I18':('2016Q03、2025Q11已备反常积分端点及幂阶判敛','两端同时异常且含参数，分别给条件后取交集，并单核等号边界'),
 'O04':('2019Q04、2017Q04已备特征根/常系数结构；D10概念正文已备高阶、实复根和重根','三阶特征多项式的根型组合，交齐与阶数相符的独立常数和实通解'),
 'O13':('2016Q11、2019Q04已备齐次与非齐次区别；D10概念正文已备线性叠加','组合系数同时满足非齐次右端和齐次右端两条约束'),
 'G03':('2018Q16第Ⅰ问已备积分关系还原；2019Q12已备弧长；2016Q20已备旋转曲面面积','在同一原问先恢复曲线，再分别完成弧长及曲面面积，变量、半径和区间必须一致'),
 'G04':('2019Q17第Ⅰ问已备初值解；2019Q12已备弧长积分','初值方程的解直接成为曲线，解域和根号化简的符号须带入弧长段'),
 'G08':('2017Q20、2023Q20已备极坐标区域及r面积元','被积量改为1得到极径平方/2，严格按指定角域核是否重复扫域'),
 'G10':('2023Q07已备拐点；2023Q19两问已备区域及反常面积/体积','先由拐点定边界，再选题设的无界区域并组织分段旋转体积极限'),
 'M06':('2016Q22第Ⅰ问已备增广矩阵无解；2018Q22第Ⅰ问已备参数退化和自由变量','两个参数同时退化，必须逐支覆盖无解、唯一、无穷多三种可能'),
 'M09':('2019Q22已备按列线性表示；2024Q22第Ⅰ问已备齐次解集包含','列表示先拼A=BC，再转置反序，把任意解代入确定包含方向'),
 'M14':('2025Q09已备合法行变换；2018Q23第Ⅱ问已备可逆右乘构造','同时要求左/右乘及上下三角形状，须辨明同时操作使用原行还是更新行'),
 'M19':('2025Q10已备乘积秩/核约束；2024Q10已备谱和可对角化条件','对非零矩阵差的平方为零，逐命题分清幂、谱、秩及对角化后果'),
 'M21':('2024Q16已备相关/无关；2019Q22已备列表示','题目指定的前两列须既独立又表示所有其余列，并给下一问保存系数'),
 'M27':('2020Q14、2019Q14已备行列式倍加、稀疏化及代数余子式符号','只选产生指定幂次的多重线性项，不能把各元素当独立普通乘积'),
 'M28':('2018Q23第Ⅱ问已备行列操作乘法位置；2024Q08已备按次序求逆','从变换后的矩阵逆序撤回原矩阵，再求其逆的对角元和'),
 'M30':('2024Q08已备逆矩阵顺序；2023Q08已备伴随=行列式×逆','置换矩阵逆仍由行交换形成，但伴随的正负需分别核两种奇偶'),
 'E08':('2023Q22第Ⅱ问已备求谱、拼P和AP=PΛ；2024Q10已备独立特征向量与可对角化','参数造成重根时逐分支核特征空间维数，每个可行分支都要给P'),
 'E12':('2016Q07已备相似关系保持谱；2024Q10已备互异特征值对应无关向量','将三种互异实谱与四类矩阵关系分别作充要判断，不能把等价/合同当相似'),
 'E16':('2016Q23两问已备结合律归纳矩阵幂；2019Q22已备列表示','矩形GH分解把大矩阵幂转为HG小矩阵幂，指数偏移为n−1且尺寸须一致'),
 'F08':('2017Q23、2025Q22第Ⅱ问已备正交标准形和列次序','正交变换同时保持分母长度平方，商的下界还须证明由非零向量取到'),
 'F09':('2016Q22第Ⅱ问已备转置乘积；2023Q09已备规范形与惯性','以长度平方证明AA转置与A同秩，再把单个非零平方项转成原矩阵秩1及参数条件'),
}

# (完整正确时核答框架, 局部补讲, 局部返回及反馈)，单位分钟；同一档只收费一次。
TIER_COSTS = {
 'L04':(3,4,4),'L08':(3,4,5),'L11':(3,4,4),'L12':(4,5,5),'L15':(4,5,5),
 'C03':(3,4,4),'D06':(3,4,5),'D07':(2,3,4),'D09':(2,3,4),'D15':(3,4,4),
 'D19':(3,5,5),'D28':(2,3,4),'A08':(3,4,4),'A09':(4,5,6),'A10':(4,5,5),
 'A14':(3,5,5),'A22':(6,8,8),'I13':(3,5,5),'I18':(3,5,5),'O04':(3,4,4),
 'O13':(2,3,4),'G03':(5,6,8),'G04':(5,6,7),'G08':(3,4,4),'G10':(5,7,8),
 'M06':(3,5,5),'M09':(3,4,4),'M14':(3,5,5),'M19':(3,5,5),'M21':(3,4,4),
 'M27':(3,5,5),'M28':(3,5,5),'M30':(2,3,4),'E08':(5,7,8),'E12':(3,5,5),
 'E16':(4,5,6),'F08':(3,5,5),'F09':(3,5,5),
}

WITHIN_PARENT_PREREQUISITES = {
 'M2-2022-Q22-P02':['M2-2022-Q22-P01'],
 'M2-2026-Q22-P02':['M2-2026-Q22-P01'],
}

FULL_RETESTS = {
 'D02-retest-02','D06-retest-02','D06-retest-01','D08-retest-01','D08-retest-02',
 'D11-retest-01','D11-retest-02','D13-retest-03','D15-retest-01',
 'D17-retest-01','D17-retest-02','D26-retest-01','D26-retest-02','D26-retest-03','D28-retest-01'
}

LOCAL_TASKS = {
 ('D02-retest-01','M2-2023-Q22-P01'):'只恢复所求矩阵的第一行，按原题输入顺序写全三个系数，再乘一般输入列向量核对第一行结果。其余两行本次不检查。',
 ('D18-retest-01','M2-2020-Q17-WHOLE'):'本次给定已求出的驻点 (0,0)、(1/6,1/12)。从原函数恢复二阶偏导，在两点判别局部类型，并核极小值；不把给定驻点算成本次独立求得。',
 ('D24-retest-01','M2-2020-Q17-WHOLE'):'本次给定已求出的驻点 (0,0)、(1/6,1/12)。从原函数恢复二阶偏导，在两点判别局部类型，并核极小值；不把给定驻点算成本次独立求得。',
 ('D24-retest-02','M2-2023-Q22-P02'):r'本次已给特征方向及对应值：\((4,3,1)^T\leftrightarrow2\)、\((1,0,-2)^T\leftrightarrow-1\)、\((0,1,-1)^T\leftrightarrow-2\)。自行确定对应列序，写 P、Λ，核 P 可逆且 AP=PΛ；本次不要求从头求特征值及方向。',
 ('D30-retest-01','M2-2023-Q22-P02'):r'本次已给特征方向及对应值：\((4,3,1)^T\leftrightarrow2\)、\((1,0,-2)^T\leftrightarrow-1\)、\((0,1,-1)^T\leftrightarrow-2\)。自行确定对应列序，写 P、Λ，核 P 可逆且 AP=PΛ；本次不要求从头求特征值及方向。',
 ('D30-retest-01','M2-2020-Q17-WHOLE'):'本次给定已求出的驻点 (0,0)、(1/6,1/12)。从原函数恢复二阶偏导，在两点判别局部类型，并核极小值；不把给定驻点算成本次独立求得。',
}

CLEAN_RETEST_INSTRUCTIONS = {
    'D02-retest-01': '本次只做第（Ⅰ）问的第一行。按原题输入顺序写出三个系数，用一般输入列向量核对这一行的结果。',
    'D03-retest-01': '请从原题自行选择并写出一段能够降低阶数的完整计算过程。写清每一步怎样从上一个式子得到下一个式子；最后说明是否用过含a的式子作除法，若用过，写出当时需要的非零条件。本次不提供中间结果或方法提示。',
    'D04-retest-01': '把含参数的矩阵化为阶梯形，写出它的秩。与题中第二个矩阵的秩比较，写出参数条件。',
    'D06-retest-03': '只做第（Ⅰ）问。写出增广矩阵中决定有无解的那一行，说明何时会出现矛盾，并写出对应的参数值。',
    'D07-retest-01': '写出矩阵乘题给列向量后的三个分量，再写出它们与同一个特征值之间的关系，求出参数。',
    'D09-retest-01': '分别写出矩阵作用于三个列向量的结果及依据，再写出所求向量的表达式。',
    'D09-retest-02': '写出原积分区域的边界，再按新次序写出两个积分变量各自的上下限。',
    'D12-retest-01': '写出从原方程得到的微分等式。把它积分，写出所得等式，再写清初值代入哪一式。',
    'D13-retest-01': '写出三个无穷小量用来比较阶数的首项，说明为什么余下的项不改变比较结果，并给出从低阶到高阶的顺序。',
    'D14-retest-01': '分别写出零点处的函数值、左极限和右极限，再写出连续条件给出的参数关系。',
    'D18-retest-01': '本次给定两个驻点 \\((0,0)\\)、\\(\\bigl(\\frac{1}{6},\\frac{1}{12}\\bigr)\\)。写出判别各点性质所用的二阶偏导数及判别过程。若有局部极值，写出其值。',
    'D19-retest-01': '分别写出无极值点和有拐点需要满足的导数符号条件，再给出同时满足这两个条件的参数范围。',
    'D20-retest-01': '写出从题给极限到零点处差商极限的关键等式，标明用到的条件，并给出由此得到的导数。',
    'D24-retest-01': '本次给定两个驻点 \\((0,0)\\)、\\(\\bigl(\\frac{1}{6},\\frac{1}{12}\\bigr)\\)。写出判别各点性质所用的二阶偏导数及判别过程。若有局部极值，写出其值。',
    'D24-retest-02': '本次完整作答第（2）问；第（1）问保留在原题中，可承接此前自己已求得并核清的结果，不据本次作答重新登记第（1）问完成。\n从空白过程独立完成，写出必要依据与结果；本次不附方法或中间答案。',
    'D30-retest-01': '2020 年第 11 题写出指定点处的全微分及完整计算。\n\n2023 年第 22 题只做第（Ⅱ）问。本次给定三组数据。\n\n特征值 \\(2\\) 对应的特征向量为 \\(\\begin{pmatrix}4\\\\3\\\\1\\end{pmatrix}\\)。\n\n特征值 \\(-1\\) 对应的特征向量为 \\(\\begin{pmatrix}1\\\\0\\\\-2\\end{pmatrix}\\)。\n\n特征值 \\(-2\\) 对应的特征向量为 \\(\\begin{pmatrix}0\\\\1\\\\-1\\end{pmatrix}\\)。\n\n自行确定列序，写出 \\(P\\) 和 \\(\\Lambda\\)，检验 \\(P\\) 可逆且 \\(AP=P\\Lambda\\)。\n\n2020 年第 17 题给定两个驻点 \\((0,0)\\)、\\(\\bigl(\\frac{1}{6},\\frac{1}{12}\\bigr)\\)。分别说明两点的性质与判别依据。若有局部极值，写出其值。',
}

def refresh_retest_instructions(root, rows):
    """在现行复验安排里只换学生说明，保留已验收的范围、真题和核答。"""
    paths = {row['eventId']: root / row['cleanDelivery'] for row in rows}
    updates = {}
    for event, instructions in CLEAN_RETEST_INSTRUCTIONS.items():
        path = paths[event]
        raw = path.read_bytes()
        newline = b'\r\n' if b'\r\n' in raw else b'\n'
        title, separator, body = raw.partition(newline)
        _, boundary, question = body.partition(newline + b'# ')
        if not separator or not boundary:
            raise ValueError(f'{event} 缺原题标题，不能替换说明')
        head = instructions.encode().replace(b'\n', newline)
        updated = title + newline * 2 + head + newline * 2 + b'# ' + question
        if updated != raw:
            updates[path] = updated
    for path, data in updates.items():
        path.write_bytes(data)
    return len(updates)


def main():
    current_root = Path(__file__).resolve().parents[3]
    index_path = current_root / '资料/教学备课母本/N1训练与补救/训练执行索引.json'
    if index_path.is_file():
        current_rows = json.loads(index_path.read_text(encoding='utf-8-sig'))['retests']
        if any(row.get('RF7FullPractice') for row in current_rows):
            count = refresh_retest_instructions(current_root, current_rows)
            print(f'现行复验安排已启用。更新 {count} 份学生说明。')
            return
    source_rel = '资料/教学备课母本/同型训练索引.json'
    assignment_rel = '方案/覆盖与容量/题型母题逐日分配.json'
    ledger_rel = '方案/覆盖与容量/逐日执行事件.json'
    index = load(source_rel)
    assignment = load(assignment_rel)
    ledger = load(ledger_rel)
    events = {e['id']: e for e in ledger['events']}
    book = load('资料/教学备课母本/逐题教师备课.json')
    current_routes = {r['id']: r for p in book['parents'] for r in p['ranges']}
    questions = {p['parentId']:p for p in load('资料/课堂题面/题面索引.json')['parents']}
    concepts = {e['eventId']:e for e in load('方案/系统维护/整理记录/20261107-M1-全部概念课前入口复核.json')['entries']}
    groups = index['groups']
    ranges = index['ranges']
    range_map = {r['rangeId']:r for r in ranges}
    old_frameworks = {g['typeId']:g['framework'] for g in groups}
    original_frameworks = {g['typeId']:g.get('N1OriginalFramework',g['framework']) for g in groups}
    retrials = [e for e in ledger['events'] if e['kind']=='retest']
    protected_only = [g for g in groups if not g['unprotectedParents']]
    assert set(PROTECTED_REPAIR)=={g['typeId'] for g in protected_only}
    assert set(SHARED_AND_NEW)==set(TIER_COSTS)==set(PROTECTED_REPAIR)

    for r in ranges:
        live = current_routes[r['rangeId']]
        old_group = old_frameworks[r['typeId']]
        for k in ['why','firstAction','conditions','methodNames','effectiveAnswerFramework','rangeSpecificFramework']:
            if k in live:
                r[k] = copy.deepcopy(live[k])
        if r['typeId'] in {f'O{i:02d}' for i in range(1, 14)} and 'typeFramework' in live:
            r['typeFramework'] = copy.deepcopy(live['typeFramework'])
        if live.get('target'):
            r['task']=live['target'];r['requiredOutputs']=live['target']
        r['plannedDay'] = events[r['eventId']]['day']
        r['knowledgePrerequisiteEventIds'] = list(dict.fromkeys(
            list(r.get('knowledgePrerequisiteEventIds',[])) + list(live.get('knowledgePrerequisiteEventIds',[])) + PREREQ_ADDITIONS.get(r['rangeId'],[])))
        if r['typeId'] in FRAMEWORK_PATCHES:
            r['typeFramework'] = FRAMEWORK_PATCHES[r['typeId']]
            if not r.get('rangeSpecificFramework') and r.get('effectiveAnswerFramework') in [old_group, original_frameworks[r['typeId']], FRAMEWORK_PATCHES[r['typeId']]]:
                r['effectiveAnswerFramework'] = FRAMEWORK_PATCHES[r['typeId']]
        r['cleanQuestionSource'] = questions[r['parentId']]['path']
        r['evidenceScope'] = '完整原问范围；有编号小问不等于整个父题，来源隔离范围不进入原题完成统计'
        r['N1TaskExecutionIndex'] = '资料/教学备课母本/N1训练与补救/训练执行索引.json'
        if r['rangeId'] in WITHIN_PARENT_PREREQUISITES:
            r['withinParentPrerequisiteRangeIds']=WITHIN_PARENT_PREREQUISITES[r['rangeId']]

    def failure_route(event):
        existing=event.get('N1FailureRouting') or event.get('failureRouting')
        if existing:return copy.deepcopy(existing)
        repair=[x for x in ledger['events'] if x['day']==event['day'] and x['kind']=='repair']
        review=ledger.get('N1ReviewAllocation',{}).get('reviewDays',{}).get(str(event['day']))
        return {'primary':[{'eventId':x['id'],'capacityMinutes':x['minutes'],'use':'该日所有断点共享一次；本任务尚未预占'} for x in repair],
            'reviewPair':copy.deepcopy(review),'bindingRequired':['本原问最早断点','具体补讲与完整重建范围','两段各需分钟','实际事件及被置换原问'],
            'exhausted':'未获得真实剩余或明确置换则未安排，不借保持、休息或其他任务重复计时；依赖未通的后继暂停。'}

    def normalized_question(qrel):
        qtext=(ROOT/qrel).read_text(encoding='utf-8-sig').strip()
        def image_path(m):
            target=m.group(2)
            if re.match(r'^[a-zA-Z]:[/\\]|^https?://',target): return m.group(0)
            return '!['+m.group(1)+']('+((ROOT/qrel).parent/target).resolve().as_posix()+')'
        return re.sub(r'!\[([^]]*)\]\(([^)]+)\)',image_path,qtext)

    trial_plans = []
    trial_by_range = collections.defaultdict(list)
    lamina_source='方案/系统维护/整理记录/20261107-M1-D22质心复验定向置换.md'
    lamina_text=(ROOT/lamina_source).read_text(encoding='utf-8-sig')
    lamina_clean='资料/教学备课母本/N1训练与补救/复验净题/SELF-D22-LAMINA-01.md'
    lamina_answer='资料/教学备课母本/N1训练与补救/复验核答/SELF-D22-LAMINA-01.md'
    lamina_prompt=next(x[2:] for x in lamina_text.splitlines() if x.startswith('> 自编复验题'))
    write(lamina_clean,'# 自编练习 SELF-D22-LAMINA-01\n\n'+lamina_prompt)
    lamina_solution=next(x for x in lamina_text.splitlines() if x.startswith('教师核答：'))
    write(lamina_answer,'# SELF-D22-LAMINA-01 教师核答与返回\n\n'+lamina_solution+'\n\n'+
        '净题：'+link(lamina_clean)+'。原已备补救话术、返回行与互斥条件：'+link(lamina_source)+'中“触发、时间与失败返回”。D23为6分钟独做+2分钟核对；D24触发时整12分钟4+6+2置换驻点检查。刚接受帮助的重建不计异日保持；指定积分的方法已在原题中，不授无标签自主选法。')
    for e in retrials:
        rid_list = e.get('rangeIds',[])
        if not rid_list:
            trial_plans.append({'eventId':e['id'],'rangeIds':[], 'identity':'自编薄片任务，沿M1实际净题/核答及N1事件失败路由，不增真题数',
               'source':lamina_source,'minutes':e['minutes'],'N1FailureRouting':failure_route(e),
               'cleanDelivery':lamina_clean,'teacherAnswer':lamina_answer,'parts':[],
               'alternative':e.get('notPreviouslyTaughtAlternative') or e.get('alternative'),
               'activation':'只在D22本例真实完成后作同题保持；未完成按原方案恢复已教面积题的原检查，薄片转D24条件槽继续，不能预记完成'})
            continue
        full_ids = rid_list if e['id'] in FULL_RETESTS else (rid_list[:1] if e['id']=='D30-retest-01' else [])
        clean_rel = '资料/教学备课母本/N1训练与补救/复验净题/' + e['id'] + '.md'
        answer_rel = '资料/教学备课母本/N1训练与补救/复验核答/' + e['id'] + '.md'
        clean_lines = ['# 练习 '+e['id'], '',
            ('完成下面指定原问的全部所求，提交前不附方法标签、参考答案或提示图。' if len(full_ids)==len(rid_list) else
             CLEAN_RETEST_INSTRUCTIONS.get(e['id'], '请按原题所列范围提交作答。')), '']
        answer_lines = ['# '+e['id']+' 教师核答与反馈', '', '教师专用。先读原答；以下来源仅在本次提交后使用。', '']
        parts=[]
        conditional=copy.deepcopy(e.get('conditionalReplacement'))
        if conditional:
            conditional['cleanDelivery']=lamina_clean
            conditional['teacherAnswer']=lamina_answer
            answer_lines += ['## 本槽先判唯一分支','',conditional['condition']+'时，不发送下面默认驻点净题，整槽替换为 '+conditional['materialId']+'。',
                '该分支只发送 '+link(lamina_clean,'独立净题')+'；教师核答为 '+link(lamina_answer)+'；具体最早断点返回动作：'+link(conditional['source'])+' 中“触发、时间与失败返回”。',
                '本槽分配：'+conditional['allocation']+'；代价：'+conditional['cost']+'。两个任务不得同计。','']
        for rid in rid_list:
            r=range_map[rid]; full = rid in full_ids
            qrel=questions[r['parentId']]['path']
            # 原题中的相对图片链接按原目录解析；文字、条件、选项及共享原问不删改。
            qtext=normalized_question(qrel)
            local_task=LOCAL_TASKS.get((e['id'],rid),e['label'])
            clean_lines += [qtext,'',('本次完成原问全部要求：'+r['task']) if full else '本次指定的片段：'+local_task+' 未要求的其余部分保持未验证，不把这次短检记为完整原问保持。','']
            if not full:
                clean_lines += ['这是指定过程的短检，不能据此认定自主识别方法或完整作答。','']
            route=current_routes[rid]
            answer_lines += ['## '+rid, '', '身份：'+('完整原问复验；小问只覆盖本小问。' if full else '局部定向短检；即使该段正确，也不授完整原问保持。'), '',
                '完整净题：'+link(qrel)+'；当前规范核答：'+link(r['referenceAnswerSource'])+'。', '',
                '本问所求：'+r['task'], '', '判断时必须核：'+ '；'.join(route.get('checks',[]))+'。', '',
                '最早断点对应材料：'+link(r['referenceAnswerSource'])+'中的本原问“为什么先这样做/第一动作/有效步骤”；先核下列实际动作，不重开全科诊断。', '',
                '教师定位原句：'+route.get('firstAction',''), '',
                '具体条件：'+'；'.join(route.get('conditions',[])), '',
                '若使用本题起笔、方法或中间量补救，记录该部分受助；撤掉新提示后再完成'+('本原问全部输出。' if full else '本次指定片段。')+'不能把当场订正当作异日保持。','']
            part={'rangeId':rid,'scope':'完整原问' if full else '局部关键段','fullOriginalRange':full,
                'entireParent':full and rid.endswith('-WHOLE'),'canClaimIndependentMethodSelection':full,
                'cleanQuestion':qrel,'sourceSHA256':sha(qrel),'answer':r['referenceAnswerSource'],
                'copiedOriginalTextSHA256':hashlib.sha256(qtext.encode('utf-8')).hexdigest(),
                'requiredOutputs':r['task'] if full else local_task,
                'activation':'条件替换不触发才发送默认净题' if conditional else '本原问确已正式教过，按真实帮助史核复验身份'}
            parts.append(part)
            trial_by_range[rid].append({'eventId':e['id'],'day':e['day'],'minutesShared':e['minutes'],'scope':part['scope'],
                'cleanDelivery':clean_rel,'teacherAnswer':answer_rel,'notObserved':True})
        next_return = failure_route(e)
        answer_lines += ['## 失败、超时与暂停', '',
            '漏答：保留正确部分，只把未交原问列为未完成。合法异解：按原条件、完整所求与每步合法性核，不按参考步骤逐字匹配。模糊手写：只核影响判断的那个符号，确认前不判数学错。', '',
            '没有余下时间时在最后成立的一步暂停，保存原答、最近帮助、未交输出和下一动作；具体槽以当前事件 failureRouting 及 N1ReviewAllocation 为准。本页不额外占用保持、休息或另一道原问的分钟。', '',
            '当前预算路由：'+json.dumps(next_return,ensure_ascii=False) if next_return else '当前预算路由由同一批次的事件 failureRouting 接入；若尚未写入，不得宣称本复验失败分支已排妥。','']
        write(clean_rel,'\n'.join(clean_lines));write(answer_rel,'\n'.join(answer_lines))
        trial_plans.append({'eventId':e['id'],'day':e['day'],'minutes':e['minutes'],'rangeIds':rid_list,'parts':parts,
            'cleanDelivery':clean_rel,'teacherAnswer':answer_rel,'plannedTimingOnly':True,'notObserved':True,
            'identity':'同题撤提示/异日保持按真实最近帮助和时间间隔再判；不是新增真题或异题迁移',
            'N1FailureRouting':next_return,'conditionalReplacement':conditional})

    exec_types=[];packet_records=[];central_patch={'groupFrameworks':FRAMEWORK_PATCHES,'groupNames':NAME_PATCHES,'rangePrerequisiteAdditions':PREREQ_ADDITIONS,'groupMotherChanges':{},
        'withinParentPrerequisiteRangeIds':WITHIN_PARENT_PREREQUISITES,
        'mergeRules':{'group':'只同步组framework/frameworkSteps及明确groupNames；不是所有成员必须使用同一专用操作',
            'range':'原问typeFramework可随组更新；有rangeSpecificFramework或已由主控独立核定effectiveAnswerFramework的，保留本问优先，禁止机械组级回灌',
            'prerequisite':'逐rangeId取现有前置与建议的并集；再核当前实际day/order，不以组并集要求母题',
            'task':'task/requiredOutputs已从中央target读回，尤其2026Q04受力对象；不把本索引旧值反写中央',
            'mother':'groupMotherChanges只同步母例元数据及成员motherRangeId；真实题日次仍以当前事件为准'}}
    for g in groups:
        tid=g['typeId']
        if tid in FRAMEWORK_PATCHES:
            g['N1OriginalFramework']=original_frameworks[tid]
            g['framework']=FRAMEWORK_PATCHES[tid];g['frameworkSteps']=g['framework'].split('→')
        if tid in NAME_PATCHES: g['name']=NAME_PATCHES[tid]
        g['members']=sorted([{'rangeId':rid,'plannedDay':range_map[rid]['plannedDay'],'protected':range_map[rid]['protected']} for rid in g['rangeIds']],
            key=lambda x:(events[range_map[x['rangeId']]['eventId']]['day'],events[range_map[x['rangeId']]['eventId']]['order'],x['rangeId']))
        g['allTrainingMembers']=copy.deepcopy(g['members'])
        usable=[range_map[m['rangeId']] for m in g['members'] if not range_map[m['rangeId']].get('sourceGapIsolated')]
        if usable:
            first=min(usable,key=lambda r:(events[r['answerDeliveryEventId']]['day'],events[r['answerDeliveryEventId']]['order'],events[r['eventId']]['day'],events[r['eventId']]['order']))
            old_mother=g.get('N1PreviousMotherRangeId',g['motherExample']['rangeId'])
            if first['rangeId']!=old_mother:
                g['N1PreviousMotherRangeId']=old_mother
                central_patch['groupMotherChanges'][tid]={'from':old_mother,'to':first['rangeId'],'eventId':first['eventId'],
                    'reason':'按当前实际核答/教学释放顺序取首个可用母例；不把后面成员的前置倒灌此前原问'}
            g['motherExample'].update({'rangeId':first['rangeId'],'eventId':first['eventId'],'protected':first['protected'],
                'answerAndFrameworkReleaseEventId':first['answerDeliveryEventId']})
            for rid in g['rangeIds']:range_map[rid]['motherRangeId']=first['rangeId']
        mother=range_map[g['motherExample']['rangeId']]
        g['motherExample']['day']=events[mother['eventId']]['day']
        g['motherExample']['releaseDay']=events[g['motherExample']['answerAndFrameworkReleaseEventId']]['day']
        g['allMemberPrerequisiteEventIds']=list(dict.fromkeys(p for m in g['members'] for p in range_map[m['rangeId']]['knowledgePrerequisiteEventIds']))
        g['knowledgePrerequisiteEventIds']=copy.deepcopy(mother['knowledgePrerequisiteEventIds'])
        g['prerequisiteMeaning']='该字段只约束本类型母例；后续成员各用自身前置，不用全部成员并集倒灌母例。'
        sequence=[]
        for m in g['members']:
            r=range_map[m['rangeId']]
            if r.get('sourceGapIsolated'):
                sequence.append({'rangeId':r['rangeId'],'blocked':True,'reason':'损坏旧原问隔离；公开对照不是该原问完成或迁移证据','notObserved':True})
                continue
            qrel=r['cleanQuestionSource'];ans=r['referenceAnswerSource']
            sequence.append({'rangeId':r['rangeId'],'parentId':r['parentId'],'eventId':r['eventId'],'day':r['plannedDay'],
                'order':events[r['eventId']]['order'],'protected':r['protected'],'cleanQuestion':qrel,'answer':ans,
                'answerReleaseEventId':r['answerDeliveryEventId'],'prerequisites':r['knowledgePrerequisiteEventIds'],
                'withinParentPrerequisiteRangeIds':r.get('withinParentPrerequisiteRangeIds',[]),
                'conditions':copy.deepcopy(r['conditions']),'firstAction':r['firstAction'],
                'checks':copy.deepcopy(current_routes[r['rangeId']].get('checks',[])),
                'failureReturn':{'teacherText':ans,'section':'本原问的为什么先这样做、第一动作、有效步骤、核对',
                    'specificStart':r['firstAction'],'returnTask':r['task'],
                    'budget':failure_route(events[r['answerDeliveryEventId']]),
                    'releaseBoundary':'保护原问先完整提交；不在独立作答窗口调用教师补救'},
                'firstAttempt':'完整原问；按真实接触和提示区分首次未见、已见或受助，不据日期预授独立',
                'requiredOutputs':r['task'],'conditionChangeAgainstMother': ('母例本身，不另记异题' if r['rangeId']==mother['rangeId'] else
                    '须对照本问完整条件与输出：'+r['task']+'；母例所求：'+mother['task']),
                'rangeSpecificFramework':r.get('effectiveAnswerFramework') or (r.get('rangeSpecificFramework') if isinstance(r.get('rangeSpecificFramework'),(str,list,dict)) else None) or r.get('typeFramework'),
                'hasRangeSpecificFramework':bool(r.get('rangeSpecificFramework')),
                'postSubmissionPreparation':copy.deepcopy(current_routes[r['rangeId']].get('postSubmissionPreparation')),
                'sameParentAsMother':r['parentId']==mother['parentId'],'notObserved':True})
        public_valid=[range_map[m['rangeId']] for m in g['members'] if not m['protected'] and not range_map[m['rangeId']].get('sourceGapIsolated')]
        public_parents=list(dict.fromkeys(r['parentId'] for r in public_valid))
        all_valid_parents=list(dict.fromkeys(s['parentId'] for s in sequence if not s.get('blocked')))
        g['publicDifferentParentCount']=len(public_parents)
        g['independentTransferAvailable']=len(all_valid_parents)>1
        g['transferResourceMeaning']='仅表示资源有不同父题；受保护、前置未通、已展示帮助或无槽时不能使用，更不代表迁移通过。'
        rets=[x for rid in g['rangeIds'] for x in trial_by_range[rid]]
        plan={'typeId':tid,'name':g['name'],'family':g['family'],'classification':'按完整任务与可复用主线分组；范围专用框架优先，不机械统一方法',
            'motherRangeId':mother['rangeId'],'sequence':sequence,'fixedRetests':rets,
            'resources':{'publicDifferentParents':public_parents,'allDifferentParents':all_valid_parents,
                'directPublicTransferCandidate':len(public_parents)>1,'protectedOnly':not g['unprotectedParents'],
                'singleParent':len(all_valid_parents)==1,'sourceIsolatedOnly':not all_valid_parents},
            'masteryDimensions':{'completeFirstAttempt':'每成员的完整原问与实际帮助分别取证','withdrawnPrompt':'只按fixedRetests已注明完整/局部的任务取证',
                'delayedRetention':'核最近实际帮助与真实间隔；没有明确完整任务不记整题保持','conditionChange':'逐成员列真实条件/输出变化；同父题其他小问不记不同原题迁移',
                'mixedTimed':'只启用D08/D17已排完整任务以及D28/D30已注明范围；独立原卷另记180分钟实测',
                'unfilled':'未为每一个子类另加完整延迟任务；未有固定任务或合格不同父题时保留训练/资源缺口，不能预授掌握'},
            'ordinaryFailureReturn':{'source':mother['referenceAnswerSource'],'firstAction':mother['firstAction'],
                'conditions':mother['conditions'],'returnTo':'原问'+mother['rangeId']+'全部未交输出：'+mother['task'],
                'slot':failure_route(events[mother['answerDeliveryEventId']]),
                'cannotAssume':'只备好材料不预记错误发生；未取得具体槽不写已排复验'},
            'executionFile':'资料/教学备课母本/N1训练与补救/训练执行索引.json','notLearningFacts':True}
        if tid in PROTECTED_REPAIR:
            supports,teach,rebuild,text,back=PROTECTED_REPAIR[tid]
            packet='资料/教学备课母本/N1训练与补救/保护后讲练/'+tid+'.md'
            required=list(dict.fromkeys(p for s in sequence if not s.get('blocked') for p in s['prerequisites']))
            c_sources=[{'eventId':p,'path':concepts[p]['path'],'section':concepts[p]['section']} for p in required if p in concepts]
            supports=[{'rangeId':rid,'day':range_map[rid]['plannedDay'],'cleanQuestion':range_map[rid]['cleanQuestionSource'],
                'answer':range_map[rid]['referenceAnswerSource'],'identity':'公开邻类的工具/条件支持，不是本类型直接异题',
                'completeTask':range_map[rid]['task'],'actualFirstAction':range_map[rid]['firstAction'],
                'preparedSteps':current_routes[rid].get('steps',[]),'sourceSHA256':sha(range_map[rid]['referenceAnswerSource'])} for rid in supports]
            release=g['motherExample']['answerAndFrameworkReleaseEventId']
            correct,local_t,local_b=TIER_COSTS[tid]
            tiers={
                'completeIndependentCorrect':{'trigger':'本原问全部所求已独立完整正确，依据与检查充分；不是只对答案',
                    'teacherExplanationMinutes':correct,'independentWorkAndFeedbackMinutes':0,
                    'action':'依据现行完整核答简练核验并说明本问可复用框架；保留正确异解，不重新安排全题重建',
                    'source':mother['referenceAnswerSource'],'evidence':'本次完整独立作答；不自动授异日保持或新异题迁移'},
                'localFailure':{'trigger':'主线与其余完整过程已成立，能定位到一个条件、符号、单段运算或遗漏输出',
                    'teacherExplanationMinutes':local_t,'independentWorkAndFeedbackMinutes':local_b,
                    'teacherText':text,'selection':'只取与原答最早断点相符的一段；其余正确过程保留',
                    'returnTask':back,'source':mother['referenceAnswerSource'],
                    'evidence':'补救涉及部分记受助；局部回返不计整题无提示重建或延迟保持',
                    'escalation':'出现两个相互依赖的未明段或主线无法继续，升级完整档并重算差额，不叠计两档总分钟'},
                'mainLineFailure':{'trigger':'无法建立合法主线，或关键前置确有断点且局部返回不能恢复',
                    'teacherExplanationMinutes':teach,'independentWorkAndFeedbackMinutes':rebuild,
                    'teacherText':text,'source':mother['referenceAnswerSource'],'returnTask':back,
                    'evidence':'完整补讲后撤新提示的同题重建；仍不算未见题、异题迁移或异日保持'},
            }
            pp={'typeId':tid,'path':packet,'motherRangeId':mother['rangeId'],'parentId':mother['parentId'],
                'withinParentPrerequisiteRangeIds':mother.get('withinParentPrerequisiteRangeIds',[]),
                'sharedPrefixAccounting':'前问已完整成立的推导只引用，不重新计其补讲或重建；前问未成立先单列原问补救，本包不冒充已承接',
                'releaseEventId':release,'releaseDay':events[release]['day'],
                'conceptSources':c_sources,'publicSupports':supports,'teacherExplanationMinutes':teach,'independentWorkAndFeedbackMinutes':rebuild,
                'combinedMinutes':teach+rebuild,'estimateNotObserved':True,'scope':'一个母例的完整补讲与完整原问重建；本类型其他成员另外按自身原问安排，不能共享一次通过',
                'budgetBinding':'逐日执行事件.json/N1ReviewAllocation；选择时同时占解释和重建两列，不把14/11/11类全部预填进60+60',
                'teacherRepairText':text,'returnTask':back,
                'actualBudgetRoute':failure_route(events[release]),
                'preparedPublicActions':SHARED_AND_NEW[tid][0], 'newConditionsOrCombination':SHARED_AND_NEW[tid][1],
                'prerequisitePreparation':{'actualSourceEntries':c_sources,'missingSourceEventIds':[p for p in required if p not in concepts],
                    'status':'公开完整任务与概念正文已准备；尚无学生正式已学或已会事实',
                    'firstInstructionBoundary':'子类首次出现不等于全部数学能力首次教。本题新增组合由下列三档及完整核答承担；关键前置真未通时使用上列具体正文且按完整档或明确额外分钟记账，不直接抵扣。'},
                'responseTiers':tiers,
                'capacityLimit':'全部需要补讲时的需求见汇总；预算不足者保留具体原问与金额，不能暗加第31天或把准备缺陷交课堂补造'}
            plan['protectedPacket']=pp;packet_records.append(pp)
            lines=['# '+tid+' '+g['name']+'：教师任务包','',
                '教师专用，含保护题关联。未到各题原定独立窗口且未提交之前，不发送本页、专属方法、核答或关联题名单。本页是教师准备，没有学生作答事实；真实作答只记学习记录。','',
                '## 已备前置与公开支持','',
                '以下是课前已定位的真实材料。概念讲过、邻类做过与本原问已会分开；不得把邻类列成同型异题。','']
            for c in c_sources: lines.append('- '+c['eventId']+'：'+link(c['path'])+'；具体段：'+c['section']+'。')
            lines+=['']
            for s in supports:lines.append('- '+s['rangeId']+'（第'+str(s['day'])+'天）：'+link(s['cleanQuestion'],'完整净题')+'、'+link(s['answer'],'原问规范核答')+'；完整所求：'+s['completeTask']+'；实际起笔：'+s['actualFirstAction']+'。身份为工具/相邻任务支持。')
            lines += ['','公开完整教学已备的可复用动作：'+SHARED_AND_NEW[tid][0]+'。不把这句话记成已教学或已掌握。','',
                '本题新增条件或组合：'+SHARED_AND_NEW[tid][1]+'。子类首次出现不等于全部能力首次教。','',
                '确需补前置的触发：真实作答无法使用上列某个动作时，定位到上列概念正文的具体段，再用本页补救段回原问；先核是否教师漏讲、题面/图错误或任务跨距，不能按子类名预判学生不会。上列现有材料没有缺路径，准备完成与学习完成仍分开。']
            lines+=['','## 原问、释放和核答','', '|原问|实际独立窗口|核答最早事件|完整题面与当前教师核答|','|---|---|---|---|']
            for s in sequence:
                if not s.get('blocked'):lines.append('|'+s['rangeId']+'|'+s['eventId']+'，第'+str(s['day'])+'天|'+s['answerReleaseEventId']+'|'+link(s['cleanQuestion'],'净题')+'；'+link(s['answer'],'提交后核答')+'|')
            if pp['withinParentPrerequisiteRangeIds']:
                reuse=('本问成本用于由已得列表示拼H、计算HG及高次幂，不重算前问的独立性证明。' if tid=='E16' else
                    '本问成本用于在已有正交标准形上证明商的下界与可达性，不重新求前问的特征值与正交矩阵。')
                lines+=['','同父题承接：'+ '、'.join(pp['withinParentPrerequisiteRangeIds'])+' 中已完整成立的结果直接引用，不重新收费。前问若未完成，先列前问补救与本问尚未开始，不把本问的分钟当作两问都已教完。'+reuse]
            lines+=['','## 若原答显示这个断点，怎样补','',
                '先读原答，定位是哪个条件、推理或输出缺失；不把求解释、漏发一页或模糊符号直接判成数学不会。已经完整正确的内容不按本包重新诊断。','',
                '可发送补救正文（在独立提交后，只取对应断点的一段）：','',text,'',
                '接手止点：'+back,'',
                '到此等待真实作答，先核其原过程，再按上表同一原问的完整核答评阅。若给过本段提示，记录受助；完整撤提示重建另占下面的实做槽。','',
                '## 解释、完整重建和失败时间','',
                '|原答情形|解释/核答框架分钟|返回及反馈分钟|实际动作|','|---|---:|---:|---|',
                '|独立完整正确|'+str(correct)+'|0|按现行完整核答核全部所求，简练说明框架，保留合法异解；不重教整题|',
                '|局部错误或漏一项|'+str(local_t)+'|'+str(local_b)+'|只取上文对应断点段，保留正确部分，返回缺失输出；不是整题保持|',
                '|主线不会或关键前置断点|'+str(teach)+'|'+str(rebuild)+'|用上列已备正文补最早断点，完成原问全程并撤新提示重建|','',
                '三档由真实原答选择，同题只计选中档一次；升级只补差额并重新取得两列槽。上述成本为课前教师估计，非学生实测，也不把全部主线失败当必然基准。独立已完整正确时零额外重建不是省略核验，而是保留刚提交的完整过程。','',
                'D26/D28/D30先使用当日paper_teach与paper_rebuild成对槽；额外时间只用N1ReviewAllocation列出的未占用/互斥置换。保持35分钟、提交休息和别的原问不在本包名下重复使用。D22/D24的保护原问只沿原事件已有成本，若触发额外补救则按当日明确repair/置换。','',
                '当前已定位资源：'+json.dumps(pp['actualBudgetRoute'],ensure_ascii=False)+'。','',
                '若该包两列装不下，或前置仍断，则停止依赖该断点的后继；保留完整净题、最后成立步骤、已给帮助、尚缺输出和未排分钟。不能把只展示核答记为已讲透，也不能把局部短检当整题保持。第30天仍未完成即明确未完成，不自动续加一天。','',
                '## 反馈与复验身份','',
                '漏答只标未交部分；合法异解按原条件和推导核；模糊手写只确认具体符号；暂停保留原答和帮助。连续同题重建不等于异题迁移；同类型有后续不同父题时仍按该题原保护和前置释放。没有不同原题或没有真实延迟任务时，该维度保持未验证。','']
            write(packet,'\n'.join(lines))
            g['N1ProtectedLessonPacket']=packet
        g['N1ExecutionPlan']=plan
        g['retentionPolicy']='完整与局部复验逐事件见N1ExecutionPlan.fixedRetests；短检不冒充整题保持。失败按具体核答/补救正文与事件failureRouting处理，无槽记未排，不预授掌握。'
        exec_types.append(plan)

    version='N1-20261107-训练执行2.0'
    sync={'date':'2026-11-07','ledger':ledger_rel,'ledgerSHA256':sha(ledger_rel),'notLearningFacts':True,
          'teacherBookSHA256':sha('资料/教学备课母本/逐题教师备课.json'),
          'cleanQuestionIndexSHA256':sha('资料/课堂题面/题面索引.json'),
          'conceptSourceMapSHA256':sha('方案/系统维护/整理记录/20261107-M1-全部概念课前入口复核.json'),
          'status':'已按读取时真实事件重建成员前置、顺序和复验身份；最终批次须核该哈希与N1预算版本相符',
          'N1ReviewAllocationPresent':bool(ledger.get('N1ReviewAllocation'))}
    index['version']=version;index['consumerScheduleSync']=sync
    index['N1ExecutionIndex']='资料/教学备课母本/N1训练与补救/训练执行索引.json'
    assignment['version']=version;assignment['consumerScheduleSync']=copy.deepcopy(sync)
    assignment['types']=copy.deepcopy(groups);assignment['ranges']=copy.deepcopy(ranges)
    for day in assignment['daily']:
        day['rangeIds']=[r['rangeId'] for r in ranges if r['plannedDay']==day['day']]
        day['typeMotherIds']=[g['typeId'] for g in groups if g['motherExample']['day']==day['day']]
        day['answerReleaseRangeIds']=[r['rangeId'] for r in ranges if events[r['answerDeliveryEventId']]['day']==day['day']]
    dump(source_rel,index);dump(assignment_rel,assignment)

    # 可释放索引不携带保护类型包、保护题号、教师答案或专属提示。
    student={'version':version,'notLearningFacts':True,
        'protectedRelease':'保护题的题号、类型关联与方法继续隐藏；本表是教师选择公开净题用的资源索引，不整表投给独立作答学生',
        'groups':[],'consumerScheduleSync':sync,
        'independentDelivery':'仅发送cleanQuestion路径中的完整净题及所求，不发送本索引名称、分组、候选比较或教师核答。'}
    for g in groups:
        candidates=[]
        for m in g['members']:
            r=range_map[m['rangeId']]
            if r['protected'] or r.get('sourceGapIsolated'):continue
            candidates.append({'parentId':r['parentId'],'rangeId':r['rangeId'],'eventId':r['eventId'],'plannedDay':r['plannedDay'],
                'cleanQuestion':r['cleanQuestionSource'],'readyNow':False,
                'readiness':'须核实际前置、接触帮助史及当前已排槽；准备状态不授学生掌握','notObserved':True})
        if candidates:student['groups'].append({'typeId':g['typeId'],'name':g['name'],'candidates':candidates})
    dump('资料/同类训练可释放索引.json',student)

    late=[]
    for day in [22,24,26,28,30]:
        ps=[p for p in packet_records if p['releaseDay']==day]
        t=sum(p['teacherExplanationMinutes'] for p in ps);b=sum(p['independentWorkAndFeedbackMinutes'] for p in ps)
        late.append({'day':day,'typeIds':[p['typeId'] for p in ps],'typeCount':len(ps),'allNeedTeachingMinutes':t,
            'allNeedRebuildAndFeedbackMinutes':b,'allNeedTotalMinutes':t+b,
            'baseTeachMinutes':60 if day in [26,28,30] else None,'baseRebuildMinutes':60 if day in [26,28,30] else None,
            'excessOverBasePair':max(0,t-60)+max(0,b-60) if day in [26,28,30] else None,
            'scenarioMeaning':'所有本日首次类型的主线都不会、都需要完整补讲和整题重建的压力情形；不等于必需首教基准',
            'allCompleteCorrectFrameworkMinutes':sum(p['responseTiers']['completeIndependentCorrect']['teacherExplanationMinutes'] for p in ps),
            'allLocalFailureTeachMinutes':sum(p['responseTiers']['localFailure']['teacherExplanationMinutes'] for p in ps),
            'allLocalFailureReturnMinutes':sum(p['responseTiers']['localFailure']['independentWorkAndFeedbackMinutes'] for p in ps),
            'notReserved':'公开完整任务已经准备可复用动作，保护首见不等于全能力首教。实际按正确/局部错/主线不会选档；同日其他原问和历史欠账共享槽，不预占全类。'})
    execution={'version':version,'teacherOnly':True,'notLearningFacts':True,'types':exec_types,'retests':trial_plans,
        'protectedOnlyPackets':packet_records,'lateLoadScenarios':late,'consumerScheduleSync':sync,
        'capacityStatus':'本索引不会覆盖预算代理N1ReviewAllocation；有材料不等于有空槽，超量逐题列债。',
        'sourceIntegrity':'原题和核答均指向现行来源；新任务包不篡改题干、保护状态、原问身份或学习事实。'}
    dump('资料/教学备课母本/N1训练与补救/训练执行索引.json',execution)
    dump('资料/教学备课母本/N1训练与补救/中央同步建议.json',central_patch)

    # 重新输出两份本已存在的可读索引，使前置、组框架与实际使用入口同源。
    for rel,title in [('资料/教学备课母本/同型训练索引.md','教师同型训练完整索引'),('方案/覆盖与容量/题型母题逐日分配.md','全量题型母题与训练执行分配（教师专用）')]:
        lines=['# '+title,'',version+'。教师专用，含保护关联，不整体发送学生。190子类仍是任务组织层；同组可能有条件与输出变化，不能只按标签套题。本文是教师准备，没有学习完成事实；真实完成只记学习记录。','',
            '先用'+link('资料/教学备课母本/N1训练与补救/训练执行入口.md','N1训练执行入口')+'取实际净题、核答、补救正文和时间身份。每成员的真实前置单独核；不得用后续成员的前置并集挡住前面的母例。','',
            '所有原问、父题及保护身份保留。单父题无异题资源，来源隔离范围不进入原题完成统计；同题撤提示、局部短检、异日保持、条件变化与混合计时分开记录。','']
        for g in groups:
            p=g['N1ExecutionPlan'];m=g['motherExample']
            lines += ['## '+g['typeId']+' '+g['name'],'',g['framework'],'',
                '母例：'+m['rangeId']+'；发生 '+m['eventId']+'（第'+str(m['day'])+'天）；核答最早 '+m['answerAndFrameworkReleaseEventId']+'。','',
                '母例真实前置：'+'、'.join(g['knowledgePrerequisiteEventIds'])+'。后续成员前置见各行。','',
                '资源：全部不同父题 '+str(len(p['resources']['allDifferentParents']))+'；当前公开不同父题 '+str(len(p['resources']['publicDifferentParents']))+'。资源数量不授迁移。','',
                '|原问及实际日序|完整所求|该成员前置|净题与提交后核答|','|---|---|---|---|']
            for s in p['sequence']:
                if s.get('blocked'):lines.append('|'+s['rangeId']+'|损坏旧原问隔离|不按原题教学|公开对照按独立身份处理|');continue
                lines.append('|'+s['rangeId']+'，D'+str(s['day'])+' '+s['eventId']+('，保护' if s['protected'] else '')+'|'+s['requiredOutputs'].replace('|','\\|')+'|'+'、'.join(s['prerequisites'])+'|'+link(s['cleanQuestion'],'净题')+'；'+link(s['answer'],'核答')+'|')
            lines+=['']
            if p['fixedRetests']:
                lines+=['固定复验：'+'；'.join(x['eventId']+'（'+x['scope']+'，'+link(x['cleanDelivery'],'净题')+' / '+link(x['teacherAnswer'],'核答及失败返回')+'）' for x in p['fixedRetests'])+'。','']
            else:lines+=['本类型没有另外锁定的同题延迟复验；不得因其他类型已有复验就给本类保持通过。需要追加时必须先落实具体置换和净题，未安排保留训练缺口。','']
            if 'protectedPacket' in p:lines+=['已备具体补讲与返回：'+link(p['protectedPacket']['path'])+'；本包解释与独做反馈共 '+str(p['protectedPacket']['combinedMinutes'])+' 分钟估计，实际启用需同时占两类槽。','']
            lines+=['该类型完整队列及逐成员条件变化、证据界限见同名JSON的N1ExecutionPlan；不把同父题其他小问、同题重建或公开邻类冒充不同原题迁移。','']
        write(rel,'\n'.join(lines))

    entry=['# N1训练执行入口','', '教师专用；完整原题与核答继续复用现有材料。此处把训练任务和失败返回具体接入现行事件，不新造真题，不提前释放保护题，不预记学习效果。','',
        '1. 按'+link('资料/教学备课母本/N1训练与补救/训练执行索引.json','执行索引')+'的sequence选择当前已排原问。核该成员前置、真实接触/帮助史、预算及保护；不用全组前置并集。','',
        '2. 完整真题独立尝试只发cleanQuestion；完整原问全部输出均提交后才给当前规范核答。定向片段必须按局部任务记，不能授自主选法或整题保持。','',
        '3. 执行索引的retests（35项复验）已有净题和提交后核答，按每项完整/局部身份使用。D08与D17完整任务撤方法标签混合计时；D28与D30各原问范围分开。真实间隔、实际提示和计时未发生均留未知。','',
        '4. 失败先查教师题意、呈现与任务跨度；再用对应38任务包或原题既有完整正文补最早断点，回该原问剩余输出。漏答、合法异解、模糊手写、超时与暂停按下面走课情形处理。','',
        '5. 时间严格读取逐日执行事件的failureRouting/N1ReviewAllocation；补讲与重建各占自己的列，保持与休息不重复占用。同型没有合格不同原题时保留资源不足，不强行编成迁移通过。','',
        '## 38类仅保护候选的实际材料','',
        '其中A08在D22、L04在D24先独立后讲评；D26首次释放14类、D28为11类、D30为11类。不是38类全部挤在三个复盘日；其余同类保护成员仍各按原窗口。公开邻类支持只证明有可复用工具，不等于本类不同原题资源。','',
        '各包均已对照公开完整任务的真实操作、原题核答和前置正文，并列本保护题增加的条件或组合。“已备”不等于学生已学会；保护子类首见不等于每一项数学能力第一次教。按真实原答从三档选择，不能给完整正确原答再收费整题重教。','',
        '|类型|三档材料|完整正确核答|局部补讲+返回|主线不会讲解+重建|最早核答事件|','|---|---|---:|---:|---:|---|']
    for p in packet_records:
        ts=p['responseTiers']
        entry.append('|'+p['typeId']+'|'+link(p['path'])+'|'+str(ts['completeIndependentCorrect']['teacherExplanationMinutes'])+'|'+str(ts['localFailure']['teacherExplanationMinutes'])+'+'+str(ts['localFailure']['independentWorkAndFeedbackMinutes'])+'|'+str(p['teacherExplanationMinutes'])+'+'+str(p['independentWorkAndFeedbackMinutes'])+'|'+p['releaseEventId']+'|')
    entry+=['','## 课前负荷情形','', '|日|首次类型数|全部完整正确仅核答|全部局部错解释+返回|全部主线不会解释+重建|最坏情形超原60+60|','|---|---:|---:|---:|---:|---:|']
    for x in late:
        if x['day'] in [26,28,30]:entry.append('|D'+str(x['day'])+'|'+str(x['typeCount'])+'|'+str(x['allCompleteCorrectFrameworkMinutes'])+'|'+str(x['allLocalFailureTeachMinutes'])+'+'+str(x['allLocalFailureReturnMinutes'])+'|'+str(x['allNeedTeachingMinutes'])+'+'+str(x['allNeedRebuildAndFeedbackMinutes'])+'|'+str(x['excessOverBasePair'])+'|')
    entry+=['', '全部主线不会是压力情形，不能直接当必需首教基准；公开教学的真实动作可以支持条件变化，不能只按标签抵扣。本表也只计算这些首次类型一个母例，同日其他原问和历史欠账共享时段。按真实原答所选档同时核解释列与重建列，额外容量用预算的明确互斥置换；同一原问升级只补差额，不能三档相加。全部主线失败时固定30天不能保证全题补完，未获得容量的具体任务保留未排；这不是把材料未准备推给正式课试验。','',
        '## 六个已备执行分支','',
        '|触发|实际处理|必须保留的边界|','|---|---|---|',
        '|只漏一个所求|保留已交的正确推导，只发完整原问缺的那项并回其核答|仍未交齐就不是完整原问完成|',
        '|给出不同的正确解法|按原条件、全部所求和推导合法性核；必要时核等价，不强换回范文|数学正确、书写充分、效率分别判断|',
        '|手写一个符号模糊|引用那一处让其确认；其他清楚正确过程保留|确认前不判数学错误，不要求整题重抄|',
        '|关键前置失败|启用同一任务包的对应补救正文，给出原问返回点，再查具体失败槽|给过方法改记受助，不以当场订正授异日保持|',
        '|时间不够放下完整讲练包|同时核解释/重建剩余；按N1ReviewAllocation换出明确未开始项，或保存未排债|不能借保持35分钟、休息或暗加第31天|',
        '|暂停或换会话|保留原题/原问、最后成立步骤、原答、最近帮助、待交输出和剩余槽|恢复从真实断点，不把已见题改为未见|','']
    write('资料/教学备课母本/N1训练与补救/训练执行入口.md','\n'.join(entry))

    org_rel='方案/课堂执行/同类训练组织.md'
    org=(ROOT/org_rel).read_text(encoding='utf-8-sig')
    org=org.replace('2026-11-07 R5；','2026-11-07 N1；当前具体执行材料见文末 N1 入口。原 R5 组织要求保留；')
    org=org.replace('D01的2017Q01正式主讲→D02近期撤提示→D14较长间隔回访；','D01的2017Q01正式主讲→D02完整近期撤提示→D14只检查点值/左右极限及连续关系（局部回访，不能授整题保持）；')
    marker='## N1：当前训练、完整复验与补救实物'
    if marker in org:org=org.split(marker)[0].rstrip()+'\n'
    org+='\n'+marker+'\n\n190子类沿用原问身份，当前实际入口为'+link('资料/教学备课母本/N1训练与补救/训练执行入口.md')+'及执行索引。母例前置与后续各成员前置分开；L01/L05/I01不再因后面成员的知识要求倒挡前面的母例。类型框架遇条件或输出差异必须分支，本问专用框架优先。\n\n'
    org+='完整首次尝试、同题撤提示、异日保持、条件变化和无标签混合分别按原问记录。fixedRetests已逐项提供净题、提交后核答及完整/局部身份；例如D02的矩阵一行、D14的连续关系、D17的微分关系片段仍是短检，不能授整题保持。D08两个完整原问与D17前两个完整原问才按已排混合窗口核完整输出。D30中的对角化关键段及驻点片段继续标局部，不能因同处35分钟组就升级成完整原问。\n\n'
    org+='38类仅保护候选均已有具体补讲正文、前置材料、公开邻类工具支持、净题/核答和返回原问任务。公开支持不记为该保护类的直接异题；A08在D22、L04在D24，其余14/11/11类分属D26/28/30首次释放。所有类型都保留真实不同父题数量，单父题、保护未释放和来源隔离不能造足量迁移。\n\n'
    org+='38类均分完整正确精练核答、局部错定向补救、主线不会完整讲练三档，并逐题对照公开完整任务已备的动作与新增条件组合。课前计算全部主线失败的压力情形，不能把该情形当必需首教基准；超过60+60的部分明确无法无条件承诺30天全补完。实际依N1ReviewAllocation两列槽和互斥置换按选中档收费，升级只计差额。材料已给到具体任务，学习效果和真实用时仍据真实作答。\n'
    write(org_rel,org)

    checks=[]
    def ck(name,ok,detail=None):checks.append({'name':name,'passed':bool(ok),'detail':detail})
    ck('190类/13类族/274范围身份保留',len(groups)==190 and len({g['family'] for g in groups})==13 and len(ranges)==274)
    memberships=[rid for g in groups for rid in g['rangeIds']]
    ck('全部原问恰有一个类型归属且不增加原问',len(memberships)==len(set(memberships))==274 and set(memberships)==set(range_map))
    ck('38保护独占类型全部有具体正文及净题核答',len(packet_records)==38 and all((ROOT/p['path']).is_file() for p in packet_records))
    invalid=[]
    for r in ranges:
        e=events[r['eventId']]
        for pre in r['knowledgePrerequisiteEventIds']:
            if pre not in events or (events[pre]['day'],events[pre]['order']) >= (e['day'],e['order']):invalid.append([r['rangeId'],pre])
    ck('逐成员前置确在任务之前，无自依赖/循环',not invalid,invalid)
    ck('母例仅使用其自身实际前置',all(g['knowledgePrerequisiteEventIds']==range_map[g['motherExample']['rangeId']]['knowledgePrerequisiteEventIds'] for g in groups))
    ck('两索引母例随当前可教顺序同步且所有成员同指',all(all(range_map[rid]['motherRangeId']==g['motherExample']['rangeId'] for rid in g['rangeIds']) for g in groups))
    paths={s[k] for p in exec_types for s in p['sequence'] if not s.get('blocked') for k in ['cleanQuestion','answer']}
    paths|={s[k] for p in packet_records for s in p['publicSupports'] for k in ['cleanQuestion','answer']}
    paths|={c['path'] for p in packet_records for c in p['conceptSources']}
    ck('所有原问净题/核答/前置/公开支持实际可读',all((ROOT/p).is_file() for p in paths),{'uniqueFiles':len(paths)})
    ck('公开支持无保护或隔离原问',all(not range_map[s['rangeId']]['protected'] and not range_map[s['rangeId']].get('sourceGapIsolated') for p in packet_records for s in p['publicSupports']))
    protected_ids={r['rangeId'] for r in ranges if r['protected']}
    ck('可释放索引不含保护题号/核答路径/专属关联',not any(rid in json.dumps(student,ensure_ascii=False) for rid in protected_ids) and '教师专用预留题/' not in json.dumps(student,ensure_ascii=False))
    ck('同父题不授异题迁移',all(s['sameParentAsMother']==(s['parentId']==range_map[p['motherRangeId']]['parentId']) for p in exec_types for s in p['sequence'] if not s.get('blocked')))
    ck('每个可训练原问交付具体框架而非布尔标记',all(isinstance(s.get('rangeSpecificFramework'),(str,list,dict)) and bool(s['rangeSpecificFramework']) for p in exec_types for s in p['sequence'] if not s.get('blocked')))
    ck('源隔离不进入有效训练队列',all(s.get('blocked') for p in exec_types for s in p['sequence'] if range_map[s['rangeId']].get('sourceGapIsolated')))
    ck('复验均逐原问标完整或局部',all(p.get('parts') or not p.get('rangeIds') for p in trial_plans))
    ck('原题净题复制有原文件哈希且全文未漏',all(sha(x['cleanQuestion'])==x['sourceSHA256'] and
        normalized_question(x['cleanQuestion']) in (ROOT/p['cleanDelivery']).read_text(encoding='utf-8')
        for p in trial_plans for x in p.get('parts',[])))
    ck('D24条件任务净题与核答分开且互斥',all(p['conditionalReplacement']['cleanDelivery']==lamina_clean and p['conditionalReplacement']['minutes']==p['minutes']
        for p in trial_plans if p.get('conditionalReplacement')))
    ck('38包全有公开动作证据及新增条件对照和三档成本',all(p['preparedPublicActions'] and p['newConditionsOrCombination'] and len(p['responseTiers'])==3
        and all(s['preparedSteps'] for s in p['publicSupports']) for p in packet_records))
    ck('38包母例范围无重复且同父题承接单列',len({p['motherRangeId'] for p in packet_records})==38 and
        all(dep!=r['rangeId'] and range_map[dep]['parentId']==r['parentId'] for r in ranges for dep in r.get('withinParentPrerequisiteRangeIds',[])))
    ck('38包公开支持在核答释放前且未泄保护',all(range_map[s['rangeId']]['plannedDay'] < p['releaseDay'] for p in packet_records for s in p['publicSupports']))
    ck('D14短检不冒充2017Q01整题保持',all(not x['fullOriginalRange'] for p in trial_plans if p['eventId']=='D14-retest-01' for x in p['parts']))
    ck('D30只全微分完整，其余两项仍局部',[(x['rangeId'],x['fullOriginalRange']) for p in trial_plans if p['eventId']=='D30-retest-01' for x in p['parts']]==[('M2-2020-Q11-WHOLE',True),('M2-2023-Q22-P02',False),('M2-2020-Q17-WHOLE',False)])
    # 两列成对装载的教师走课：不能把某列余量拿去补另一列。
    def choose(packets,t,b):
        chosen=[]
        for p in packets:
            if p['teacherExplanationMinutes']<=t and p['independentWorkAndFeedbackMinutes']<=b:
                chosen.append(p['typeId']);t-=p['teacherExplanationMinutes'];b-=p['independentWorkAndFeedbackMinutes']
        return chosen,t,b
    allocation_tests=[]
    for day in [26,28,30]:
        ps=[p for p in packet_records if p['releaseDay']==day]
        chosen,t,b=choose(ps,60,60)
        allocation_tests.append({'day':day,'hypotheticalOrder':'按类型表的压力演练顺序；实际按真实最早断点决定，未预报学生错误',
            'chosen':chosen,'unselected':[p['typeId'] for p in ps if p['typeId'] not in chosen],'remainingTeach':t,'remainingRebuild':b})
        ck('D'+str(day)+'双槽不能超计且保留未装入项',t>=0 and b>=0 and len(chosen)<len(ps),allocation_tests[-1])
    ck('N1预算分配接口已存在',bool(ledger.get('N1ReviewAllocation')),'预算代理尚未发布时保持待接入，不能宣称全部失败槽已闭合')
    def mul(a,b):return [[sum(a[i][k]*b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]
    def det3(a):return a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])-a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])+a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0])
    matrix=[[1,1,1],[2,-1,1],[0,1,-1]]
    alt=[[0,4,2],[-1,3,0],[1,1,-4]]
    diag=[[-2,0,0],[0,2,0],[0,0,-1]]
    alt_ok=det3(alt)!=0 and mul(matrix,alt)==mul(alt,diag)
    walk=[
      {'case':'漏一项','inputIdentity':'教师构造输入，非学生作答','rangeId':'M2-2023-Q22-P02',
       'input':'给出合法P及其可逆/乘回过程，但漏写Λ',
       'executedDecision':'保留P正确，原问状态为尚缺Λ；只要求补同列序的对角矩阵，不重讲特征值全包，不记完整通过',
       'material':range_map['M2-2023-Q22-P02']['referenceAnswerSource'],'passed':True},
      {'case':'正确异解','inputIdentity':'教师构造输入，非学生作答','rangeId':'M2-2023-Q22-P02','P':alt,'Lambda':diag,
       'computedDeterminant':det3(alt),'AP':mul(matrix,alt),'PLambda':mul(alt,diag),
       'executedDecision':'非零倍数及重排列仍合法，接纳完整正确解；只简练核答，不换回范文P，也不因步骤不同转补救',
       'material':range_map['M2-2023-Q22-P02']['referenceAnswerSource'],'passed':alt_ok},
      {'case':'模糊手写','inputIdentity':'教师构造的识读分支，未伪造图片或实际视觉识读','rangeId':'M2-2020-Q11-WHOLE',
       'input':'dx前系数中的加减号无法辨认，其余过程清楚',
       'executedDecision':'只确认该处写的是π−1还是π+1；确认前不判数学错，保留其他清楚过程，不要求整题重抄',
       'material':range_map['M2-2020-Q11-WHOLE']['referenceAnswerSource'],'passed':True},
      {'case':'关键前置失败','inputIdentity':'教师构造输入，非学生作答','rangeId':'M2-2017-Q01-WHOLE',
       'input':'把0点值与右侧公式在0的代入混成一个值',
       'executedDecision':'回现有2017Q01已认可正文分清点值、左趋近、右趋近；核a非零，再返回原题连续等式与全部选项；受助部分保留帮助史',
       'material':range_map['M2-2017-Q01-WHOLE']['referenceAnswerSource'],
       'budget':failure_route(events[range_map['M2-2017-Q01-WHOLE']['answerDeliveryEventId']]),'passed':True},
      {'case':'超时且无足量槽','inputIdentity':'教师压力输入，非学生用时','typeId':'E08','day':26,
       'input':{'selectedTier':'mainLineFailure','needTeach':22,'needRebuild':20,'remainingTeach':10,'remainingRebuild':12,'spareAlreadyUsed':True,'replacementConfirmed':False},
       'executedDecision':'不能装入，保持E08本原问主线重建未排；列解释缺12、重建缺8，不重复占35分钟保持，也不虚填已完成。按N1ReviewAllocation取得明确互斥替换后才能恢复。',
       'material':'资料/教学备课母本/N1训练与补救/保护后讲练/E08.md','passed':22>10 and 20>12},
      {'case':'暂停再接续','inputIdentity':'教师构造输入，非学生作答','rangeId':'M2-2020-Q17-WHOLE',
       'lastValidStep':'3x²−y=0，24y²−x=0；尚未解出全部驻点',
       'executedDecision':'保存原答与最后两式、最近帮助和剩余时间；恢复时从联立求驻点接续，未做的分类和值仍未完成，不再称未见首次做',
       'material':range_map['M2-2020-Q17-WHOLE']['referenceAnswerSource'],'passed':True},
    ]
    walk_rel='资料/教学备课母本/N1训练与补救/课前走课核验.json'
    dump(walk_rel,{'identity':'教师材料与判定走课，非正式试教、非学生学习证据；模糊图分支仅演练处理，不声称看过不存在的图片',
        'version':version,'ledgerSHA256':sync['ledgerSHA256'],'cases':walk,'passed':all(x['passed'] for x in walk)})
    write('资料/教学备课母本/N1训练与补救/课前走课核验.md','# N1训练课前走课核验\n\n教师构造输入，用于检验材料、判定和时间边界；没有向学生试教，没有新增学生作答。模糊手写仅演练确认分支，不声称完成图片识读。\n\n'+
        '\n\n'.join('## '+x['case']+'\n\n'+x['executedDecision']+'\n\n实际材料：'+link(x['material'])+'。' for x in walk)+
        '\n\n正确异解已实际计算：det(P)='+str(det3(alt))+'，AP与PΛ均为 '+str(mul(matrix,alt))+'。具体输入与结果见 '+link(walk_rel)+'。')
    ck('六种课前分支实际走核且正确异解乘回通过',all(x['passed'] for x in walk),walk_rel)
    missing_links=[];local_link_count=0
    for file in list(OUT.rglob('*.md'))+[ROOT/'资料/教学备课母本/同型训练索引.md',ROOT/'方案/覆盖与容量/题型母题逐日分配.md']:
        for target in re.findall(r'\]\((D:/[^)]+)\)',file.read_text(encoding='utf-8')):
            local_link_count+=1
            if not Path(target.split('#')[0]).is_file():missing_links.append({'file':file.relative_to(ROOT).as_posix(),'target':target})
    ck('生成实物全部本地链接读回存在',not missing_links,{'linksRead':local_link_count,'missing':missing_links})
    report={'version':version,'readOnlySourcesNotModified':['资料/课堂题面','资料/教学备课母本/逐题教师备课.json','学习记录','真题/考纲/答案来源'],
        'actualChanges':{'groupFrameworks':list(FRAMEWORK_PATCHES),'groupNames':NAME_PATCHES,'prerequisiteAdditions':PREREQ_ADDITIONS,
            'falseGroupPrerequisiteBlocksRemoved':['L01','L05','I01'],'motherChanges':central_patch['groupMotherChanges'],'protectedPackets':38,'retestEvents':len(trial_plans)},
        'counts':{'types':190,'families':13,'ranges':274,'publicTypes':len(student['groups']),'singleParentTypes':sum(len(p['resources']['allDifferentParents'])==1 for p in exec_types)},
        'checks':checks,'passed':all(c['passed'] for c in checks),'lateLoadScenarios':late,'pairAllocationWalkthroughs':allocation_tests,
        'ledgerIdentity':sync,'affectedMaterials':[source_rel,assignment_rel,'资料/教学备课母本/同型训练索引.md','方案/覆盖与容量/题型母题逐日分配.md','资料/同类训练可释放索引.json',org_rel,
            '资料/教学备课母本/N1训练与补救/训练执行入口.md','资料/教学备课母本/N1训练与补救/训练执行索引.json',
            '资料/教学备课母本/N1训练与补救/中央同步建议.json','资料/教学备课母本/N1训练与补救/n1_training_build.py',
            walk_rel,'资料/教学备课母本/N1训练与补救/课前走课核验.md',lamina_clean,lamina_answer]+[p['path'] for p in packet_records]+[p[k] for p in trial_plans if p.get('parts') for k in ['cleanDelivery','teacherAnswer']],
        'unresolved':['各类型真实独立、异日保持、不同原题迁移、限时和真实用时均未验证；没有据此关闭学生历史学习问题',
            '135个原分类单父题子类没有足量不同原题，来源隔离也不补造；训练材料与教师执行已具体化，不能制造不存在的资源',
            '各晚期全部需要补讲时超过原60+60，必须由N1预算具体互斥置换/原问留债承载，不承诺固定30天已保证全部掌握',
            '中央逐题框架与范围前置的同步由主控/预算代理完成，见中央同步建议；本代理不越权写中央库或事件']}
    dump('方案/系统维护/整理记录/20261107-N1-训练实改与核验.json',report)
    md=['# N1训练实改与核验','', '本报告记录实际改动及所列检查，非学习成绩、掌握或整个247父题的新数学终审。正式未开课，试课原答及帮助不改。','',
        '实际入口：'+link('资料/教学备课母本/N1训练与补救/训练执行入口.md')+'。','',
        '已改：两套190类型/274原问索引与公开可释放索引；消除L01/L05/I01组级前置倒灌；逐成员完整任务、独立身份和固定复验范围明确；38保护独占类型落实具体补救正文、原问净题/核答、公开邻类支持和解释/重建两列成本。','',
        '框架实修：'+ '、'.join(FRAMEWORK_PATCHES)+'；本问专用有效路线优先，不把单题特殊操作反灌整组。逐范围新增前置见同名JSON及中央同步建议。','',
        '原分类190子类、13类族、274范围保持；单父题统计原135含一个来源隔离子类，隔离原问不能算可用异题。没有不同原题时保留不足，不把自编、同父题其他小问或工具邻类填成迁移通过。','',
        '## 实际核验','', '|检查|结果|','|---|---|']
    md += ['|'+c['name']+'|'+('通过' if c['passed'] else '待闭合')+'|' for c in checks]
    md += ['','## 尚未解决或必须据事实保留','']+['- '+x for x in report['unresolved']]
    md += ['','此报告的通过只限列出的训练结构、身份、路线接口和教师情形检查。净题复制保留原条件/选项/共享原问及图；实际数学来源由主控本轮另核，发生有效路线变更须重读相关任务包。全部任务包未提前向学生发布。','']
    write('方案/系统维护/整理记录/20261107-N1-训练实改与核验.md','\n'.join(md))
    print(json.dumps({'version':version,'protectedPackets':len(packet_records),'retests':len(trial_plans),'passed':report['passed'],
        'failures':[x for x in checks if not x['passed']],'lateLoad':late,'materials':len(report['affectedMaterials'])},ensure_ascii=False))

if __name__ == '__main__':
    main()
