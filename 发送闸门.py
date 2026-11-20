#!/usr/bin/env python3
"""数学二发送闸门：每条发给学生的课堂消息，先过闸，过了才原样发送。

作用：把系统里写明的规则、要求和问题落成发送前的检查，
审查不能漏。规则表和问题表原来只供教师阅读，现在每一条都落到本闸门的一项检查上：
程序能判的直接拦；判不了的变成审查必答项，并由闸门把草稿逐处拆开，审查必须逐处作答。
对照表见 发送闸门/规则.json 的“对照”；自检会核每条规则、要求和问题都有落点。

在仓库根目录用 python3 -B 运行：
  发送闸门.py 开课 --天 3 --原话 "开始第3天"     用户说开始后：自检、建立当天会话、报应发的第一项
  发送闸门.py 核 草稿.md                         过闸：机械检查、进度、保护、核算、审查记录；通过即登记放行
  发送闸门.py 试 草稿.md                         只检查不登记（写稿中途自查用）
  发送闸门.py 审查包 草稿.md [更多草稿]           生成交给独立审查者的审查包（含逐项、逐处必答清单）
  发送闸门.py 封存 第03天                        课前：整天成品按顺序逐条过闸、核两份独立审查后封存
  发送闸门.py 取 [文件]                          上课：取下一条封存成品，重新过闸（规则变了要重审）后放行
  发送闸门.py 新要求 "用户原话" [--禁用 词] [--必含 词]   课中新要求当场生效
  发送闸门.py 状态 | 日报                         当前进度；当天放行记录（日结写记录用）
  发送闸门.py 自检                               回归样例（坏样例必拦、好样例必过）＋对照表完整性

边界（如实）：程序拦不住不经闸门直接打出的文字；审查判断由审查者负责，闸门保证的是
每一处都被审到、审查结论绑定当前草稿。漏网的问题日结补成回归样例。
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import importlib.util
import json
import math
import re
import subprocess
import copy
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SYS = ROOT / '系统原件'
GATE = ROOT / '发送闸门'
RULES = GATE / '规则.json'
TERMS = GATE / '术语.json'
SESSION_DIR = GATE / '会话'
PREP_DIR = GATE / '备课'
REGRESS_DIR = GATE / '回归'
TZ = dt.timezone(dt.timedelta(hours=8))

TYPES = ('开场', '讲解', '核答', '净题', '重讲', '答疑', '收口', '事务')
TEACHING_TYPES = ('开场', '讲解', '核答', '净题', '重讲', '答疑', '收口')
REVIEW_TYPES = ('开场', '讲解', '重讲', '答疑', '收口')   # 一律要审（2026-11-20 审计：答疑、收口会含新讲解）
REVIEW_IF_CONTENT = ('核答',)                          # 超出“逐处判对错”的纯判定就要审


def now():
    return dt.datetime.now(TZ).isoformat(timespec='seconds')


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return default


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def norm(s: str) -> str:
    """比较用：NFKC、去空白、统一公式定界符。"""
    s = unicodedata.normalize('NFKC', s)
    s = s.replace('\\(', '$').replace('\\)', '$').replace('\\[', '$').replace('\\]', '$').replace('$$', '$')
    return re.sub(r'\s+', '', s)


# ---------------------------------------------------------------- 草稿读取

HEADER_LIST_KEYS = {'新讲', '原题', '核算', '挪动', '学生原答', '学生提问', '学生原话'}


def parse_draft(text: str):
    """草稿 = '---' 包起来的教师头 + 学生可见正文。头里每行“键：值”，可重复（如核算）。"""
    header, body = {}, text
    m = re.match(r'\ufeff?---\s*\n(.*?)\n---\s*\n?', text, flags=re.S)
    if m:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            mm = re.match(r'\s*([^：:]+?)\s*[：:]\s*(.*)$', line)
            if not mm:
                continue
            k, v = mm.group(1).strip(), mm.group(2).strip()
            if k in HEADER_LIST_KEYS:
                header.setdefault(k, []).append(v)
            else:
                header[k] = v
    return header, body


def split_items(v):
    if not v:
        return []
    if isinstance(v, list):
        v = '、'.join(v)
    return [x.strip() for x in re.split(r'[、,，;；]', v) if x.strip()]


def new_terms(header):
    """新讲：逆矩阵（可逆、A的逆）→ [(主词, [别名...])]"""
    out = []
    for raw in header.get('新讲', []):
        for part in re.split(r'[;；]', raw):
            part = part.strip()
            if not part or part in ('无', '—'):
                continue
            m = re.match(r'(.+?)[（(](.*)[)）]\s*$', part)
            if m:
                out.append((m.group(1).strip(), split_items(m.group(2))))
            else:
                out.extend((p, []) for p in split_items(part))
    return out


# ---------------------------------------------------------------- 公式切分

MATH_RE = re.compile(r'(\$\$.+?\$\$|\\\[.+?\\\]|\\\(.+?\\\)|(?<!\\)\$[^$\n]+?(?<!\\)\$)', re.S)
IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')


def math_spans(body):
    """[(是否展示式, 公式内容, 起点)]"""
    out = []
    for m in MATH_RE.finditer(body):
        s = m.group(0)
        if s.startswith('$$'):
            out.append((True, s[2:-2], m.start()))
        elif s.startswith('\\['):
            out.append((True, s[2:-2], m.start()))
        elif s.startswith('\\('):
            out.append((False, s[2:-2], m.start()))
        else:
            out.append((False, s[1:-1], m.start()))
    return out


def plain_text(body):
    """去掉公式与图片标记后的文字（公式处留〈式〉）。"""
    t = IMG_RE.sub('〈图〉', body)
    return MATH_RE.sub('〈式〉', t)


# ---------------------------------------------------------------- 分节

SECTION_NAMES = {
    '题目': ('题目与条件', '题目', '示范题', '例题', '原题'),
    '思路': ('思路',),
    '步骤': ('步骤',),
    '接手': ('接手作答', '接手', '轮到你', '本段接手'),
    '规范答卷': ('规范答卷',),
    '小总结': ('小总结', '小结'),
    '段尾': ('段尾',),
    '核答': ('核答', '逐问核答', '核对你的作答'),
    '作答要求': ('作答要求',),
    '复习': ('先复习', '复习'),
}
SECTION_LINE = re.compile(r'^\s*(?:#{1,6}\s*)?【?\s*([^】\n：:]{1,12}?)\s*】?\s*[：:]?\s*$')


def sections(body):
    """按“【名称】”或“### 名称”单独成行的标签切节，返回 [(标准名, 原标签, 文本)]。"""
    lines = body.splitlines()
    marks = []
    for i, line in enumerate(lines):
        m = SECTION_LINE.match(line)
        if not m:
            continue
        label = m.group(1).strip()
        for std, names in SECTION_NAMES.items():
            if any(label == n or label.startswith(n) for n in names):
                marks.append((i, std, label))
                break
    out = []
    head_end = marks[0][0] if marks else len(lines)
    out.append(('段首', '段首', '\n'.join(lines[:head_end])))
    for j, (i, std, label) in enumerate(marks):
        end = marks[j + 1][0] if j + 1 < len(marks) else len(lines)
        out.append((std, label, '\n'.join(lines[i + 1:end])))
    return out


def section_text(secs, name):
    return '\n'.join(t for s, _, t in secs if s == name)


def has_section(secs, name):
    return any(s == name for s, _, _ in secs)


# ---------------------------------------------------------------- 公式宽度估计（手机一屏）

LIMIT_EM = 16.5   # 390px 屏、354px 可用、数学字号19.8px ≈ 17.9em；留余量。
WIDTH_SCALE = 1.08  # 用 N1窄屏 307 式浏览器实测校准：超宽原式漏报 0，宁可多拆不放过（见自检“宽度校准”）。
REL_CMDS = {'times', 'cdot', 'div', 'pm', 'mp', 'leq', 'le', 'geq', 'ge', 'neq', 'ne', 'approx', 'equiv',
            'sim', 'to', 'rightarrow', 'leftarrow', 'Rightarrow', 'Leftarrow', 'leftrightarrow', 'in',
            'notin', 'subset', 'subseteq', 'cup', 'cap', 'mid', 'gets', 'mapsto', 'propto', 'perp',
            'parallel', 'circ', 'ast', 'star', 'cong', 'simeq', 'prec', 'succ', 'setminus', 'wedge', 'vee'}
LONG_REL = {'Leftrightarrow', 'iff', 'implies', 'longrightarrow', 'Longrightarrow', 'longleftarrow',
            'longleftrightarrow', 'Longleftrightarrow', 'impliedby'}
FUNC_CMDS = {'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'arcsin', 'arccos', 'arctan', 'ln', 'log', 'exp',
             'det', 'dim', 'ker', 'deg', 'arg', 'sinh', 'cosh', 'tanh', 'Pr', 'gcd', 'hom'}
LIMIT_OPS = {'lim', 'max', 'min', 'sup', 'inf', 'sum', 'prod', 'limsup', 'liminf', 'bigcup', 'bigcap'}
ZERO_CMDS = {'displaystyle', 'textstyle', 'scriptstyle', 'limits', 'nolimits', 'mathstrut', 'hline',
             'left', 'right', 'big', 'Big', 'bigg', 'Bigg', 'bigl', 'bigr', 'Bigl', 'Bigr', 'middle',
             'nonumber', 'notag', 'small', 'normalsize', 'large', 'footnotesize', 'tiny', 'scriptsize'}
SPACE = {',': 0.17, ';': 0.28, ':': 0.22, '!': -0.17, ' ': 0.25, 'quad': 1.0, 'qquad': 2.0,
         'enspace': 0.5, 'thinspace': 0.17, 'medspace': 0.22, 'thickspace': 0.28}
GRID_ENVS = {'pmatrix': 0.9, 'bmatrix': 0.9, 'vmatrix': 0.5, 'Vmatrix': 0.7, 'matrix': 0.0, 'smallmatrix': 0.0,
             'array': 0.0, 'cases': 0.7, 'Bmatrix': 0.9}
ROW_ENVS = {'aligned', 'gathered', 'split', 'align', 'align*', 'gather', 'gather*', 'alignedat'}


def _group(s, i):
    """s[i]=='{' → (内容, 结束后位置)"""
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == '\\':
            j += 2
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def _atom(s, i):
    """读取一个原子（组、命令或字符），返回 (文本, 结束位置)。"""
    while i < len(s) and s[i].isspace():
        i += 1
    if i >= len(s):
        return '', i
    if s[i] == '{':
        g, j = _group(s, i)
        return g, j
    if s[i] == '\\':
        m = re.match(r'\\([A-Za-z]+|.)', s[i:])
        return m.group(0), i + len(m.group(0))
    return s[i], i + 1


def _split_top(s, sep):
    """按顶层分隔符切分（不进入花括号与环境）。sep 为 '\\\\' 或 '&'。"""
    parts, depth, env, cur, i = [], 0, 0, [], 0
    while i < len(s):
        if s.startswith('\\begin{', i):
            env += 1
        elif s.startswith('\\end{', i):
            env -= 1
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            if sep == '\\\\' and s[i + 1] == '\\' and depth == 0 and env == 0:
                parts.append(''.join(cur))
                cur = []
                i += 2
                continue
            cur.append(s[i:i + 2])
            i += 2
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
        if sep == '&' and c == '&' and depth == 0 and env == 0:
            parts.append(''.join(cur))
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    parts.append(''.join(cur))
    return parts


def _text_width(t):
    w = 0.0
    for ch in t:
        if '\u4e00' <= ch <= '\u9fff' or unicodedata.east_asian_width(ch) in ('W', 'F'):
            w += 1.0
        elif ch.isspace():
            w += 0.25
        else:
            w += 0.5
    return w


def latex_width(s, scale=1.0, display=True):
    """估计排版宽度（em）。偏保守：宁可报宽，也不放过真正超宽的式子。"""
    w, i, prev_limit_op = 0.0, 0, False
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c in '^_':
            a, j = _atom(s, i + 1)
            sub = latex_width(a, 1.0, False) * 0.7
            if prev_limit_op and display:
                w += max(0.0, sub - 1.3)
            else:
                w += sub
            i = j
            continue
        prev_limit_op = False
        if c == '{':
            g, j = _group(s, i)
            w += latex_width(g, 1.0, display)
            i = j
            continue
        if c == '}':
            i += 1
            continue
        if c == '\\':
            m = re.match(r'\\([A-Za-z]+\*?|.)', s[i:])
            name = m.group(1)
            j = i + len(m.group(0))
            if name in ('frac', 'dfrac', 'tfrac', 'cfrac', 'binom'):
                a, j = _atom(s, j)
                b, j = _atom(s, j)
                f = 1.0 if (display or name == 'dfrac') and name != 'tfrac' else 0.75
                w += max(latex_width(a, 1, display), latex_width(b, 1, display)) * f + 0.3
            elif name == 'sqrt':
                if j < len(s) and s[j] == '[':
                    k = s.index(']', j)
                    j = k + 1
                    w += 0.4
                a, j = _atom(s, j)
                w += latex_width(a, 1, display) + 0.9
            elif name in ('text', 'textrm', 'mathrm', 'textbf', 'mathbf', 'mathit', 'operatorname',
                          'textit', 'mbox', 'mathsf', 'mathtt', 'mathcal', 'mathbb'):
                a, j = _atom(s, j)
                w += _text_width(a) if name.startswith('text') or name == 'mbox' else latex_width(a, 1, display)
            elif name == 'color':
                _, j = _atom(s, j)
            elif name == 'textcolor':
                _, j = _atom(s, j)
                a, j = _atom(s, j)
                w += latex_width(a, 1, display)
            elif name in ('boxed', 'fbox'):
                a, j = _atom(s, j)
                w += latex_width(a, 1, display) + 0.7
            elif name in ('overline', 'underline', 'hat', 'bar', 'vec', 'tilde', 'widehat', 'dot', 'ddot',
                          'mathring', 'check', 'breve', 'acute', 'grave'):
                a, j = _atom(s, j)
                w += latex_width(a, 1, display)
            elif name in ('phantom', 'hphantom'):
                a, j = _atom(s, j)
                w += latex_width(a, 1, display)
            elif name in ('vphantom',):
                _, j = _atom(s, j)
            elif name == 'begin':
                env, j = _atom(s, j)
                end_tag = '\\end{' + env + '}'
                depth, k = 1, j
                while k < len(s):
                    if s.startswith('\\begin{' + env + '}', k):
                        depth += 1
                    elif s.startswith(end_tag, k):
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                inner = s[j:k]
                j = k + len(end_tag)
                if env == 'array' and inner.startswith('{'):
                    _, p = _group(inner, 0)
                    inner = inner[p:]
                if env in ROW_ENVS:
                    rows = _split_top(inner, '\\\\')
                    w += max((sum(latex_width(c, 1, display) for c in _split_top(r, '&')) for r in rows),
                             default=0)
                else:
                    rows = [_split_top(r, '&') for r in _split_top(inner, '\\\\') if r.strip() or True]
                    ncol = max((len(r) for r in rows), default=1)
                    colw = [0.0] * ncol
                    for r in rows:
                        for ci, cell in enumerate(r):
                            colw[ci] = max(colw[ci], latex_width(cell, 1, False))
                    gap = 1.0 if env != 'cases' else 1.0
                    w += sum(colw) + gap * (ncol - 1) + GRID_ENVS.get(env, 0.6)
            elif name in SPACE:
                w += SPACE[name]
            elif name in ZERO_CMDS:
                if name in ('left', 'right', 'big', 'Big', 'bigg', 'Bigg', 'bigl', 'bigr', 'Bigl', 'Bigr', 'middle'):
                    d, j = _atom(s, j)
                    w += 0 if d == '.' else 0.45
            elif name in LONG_REL:
                w += 1.8
            elif name in REL_CMDS:
                w += 1.05
            elif name in FUNC_CMDS:
                w += 0.5 * len(name) + 0.15
            elif name in LIMIT_OPS:
                w += 0.5 * len(name) + 0.2 if name not in ('sum', 'prod', 'bigcup', 'bigcap') else 1.2
                prev_limit_op = True
            elif name in ('int', 'iint', 'iiint', 'oint'):
                w += 0.9 * (2 if name == 'iint' else 3 if name == 'iiint' else 1)
            elif name in ('cdots', 'ldots', 'dots', 'vdots', 'ddots', 'cdotp'):
                w += 1.0
            elif name in ('{', '}', '|', '#', '%', '&', '_', '$'):
                w += 0.5
            elif name == '\\':
                pass
            else:
                w += 0.6
            i = j
            continue
        if c.isdigit():
            w += 0.5
        elif c.isascii() and c.isalpha():
            w += 0.55
        elif c in '=<>':
            w += 1.05
        elif c in '+-':
            prev = s[:i].rstrip()[-1:] if s[:i].rstrip() else ''
            w += 0.8 if prev in ('', '(', '{', '[', '=', '&', ',') else 1.0
        elif c in ',;':
            w += 0.45
        elif c in '()[]|/':
            w += 0.4
        elif c in ".'":
            w += 0.28
        elif c == '&':
            pass
        elif '\u4e00' <= c <= '\u9fff' or unicodedata.east_asian_width(c) in ('W', 'F'):
            w += 1.0
        else:
            w += 0.6
        i += 1
    return w * scale


def formula_lines(content, display):
    """展示式：顶层 \\\\ 与 aligned/gathered/cases 的各行分别算；行内式：在顶层关系符处可折行。"""
    if display:
        return [content]
    pieces = re.split(r'(?<!\\)(?:=|\\le|\\ge|\\leq|\\geq|<|>|\\ne|\\Rightarrow|\\Leftrightarrow|,)', content)
    return pieces


# ---------------------------------------------------------------- 核算（数学正确性：教师写出的每个计算结论由程序重算）

class M:
    """有理数矩阵。"""

    def __init__(self, rows):
        self.r = [[Fraction(x) if not isinstance(x, Fraction) else x for x in row] for row in rows]
        if not self.r or any(len(row) != len(self.r[0]) for row in self.r):
            raise ValueError('矩阵各行长度不一致')

    @property
    def shape(self):
        return len(self.r), len(self.r[0])

    def __eq__(self, o):
        o = _as_m(o)
        return isinstance(o, M) and o.r == self.r

    def __add__(self, o):
        o = _as_m(o)
        if o.shape != self.shape:
            raise ValueError('加法尺寸不同')
        return M([[a + b for a, b in zip(x, y)] for x, y in zip(self.r, o.r)])

    def __sub__(self, o):
        return self + (-1) * _as_m(o)

    def __neg__(self):
        return (-1) * self

    def __mul__(self, o):
        if isinstance(o, (int, Fraction, float)):
            return M([[a * Fraction(o) for a in row] for row in self.r])
        o = _as_m(o)
        if self.shape[1] != o.shape[0]:
            raise ValueError(f'乘法尺寸不配：{self.shape}×{o.shape}')
        return M([[sum(self.r[i][k] * o.r[k][j] for k in range(self.shape[1])) for j in range(o.shape[1])]
                  for i in range(self.shape[0])])

    __matmul__ = __mul__

    def __rmul__(self, k):
        return M([[a * Fraction(k) for a in row] for row in self.r])

    def __truediv__(self, k):
        return self * (Fraction(1) / Fraction(k))

    def __repr__(self):
        return '[' + ', '.join('[' + ', '.join(str(x) for x in row) + ']' for row in self.r) + ']'


def _as_m(o):
    if isinstance(o, M):
        return o
    if isinstance(o, list) and o and isinstance(o[0], list):
        return M(o)
    return o


def det(a):
    a = _as_m(a)
    n, m = a.shape
    if n != m:
        raise ValueError('行列式只对方阵')
    x = [row[:] for row in a.r]
    d = Fraction(1)
    for c in range(n):
        p = next((r for r in range(c, n) if x[r][c] != 0), None)
        if p is None:
            return Fraction(0)
        if p != c:
            x[c], x[p] = x[p], x[c]
            d = -d
        d *= x[c][c]
        for r in range(c + 1, n):
            f = x[r][c] / x[c][c]
            x[r] = [u - f * v for u, v in zip(x[r], x[c])]
    return d


def rref(a):
    a = _as_m(a)
    x = [row[:] for row in a.r]
    n, m = a.shape
    piv, r = [], 0
    for c in range(m):
        p = next((i for i in range(r, n) if x[i][c] != 0), None)
        if p is None:
            continue
        x[r], x[p] = x[p], x[r]
        pv = x[r][c]
        x[r] = [v / pv for v in x[r]]
        for i in range(n):
            if i != r and x[i][c] != 0:
                f = x[i][c]
                x[i] = [u - f * v for u, v in zip(x[i], x[r])]
        piv.append(c)
        r += 1
        if r == n:
            break
    return M(x), piv


def rank(a):
    return len(rref(a)[1])


def inv(a):
    a = _as_m(a)
    n = a.shape[0]
    if det(a) == 0:
        raise ValueError('不可逆')
    aug = M([row + [Fraction(int(i == j)) for j in range(n)] for i, row in enumerate(a.r)])
    r, _ = rref(aug)
    return M([row[n:] for row in r.r])


def T(a):
    a = _as_m(a)
    return M([list(col) for col in zip(*a.r)])


def minor(a, i, j):
    a, i, j = _as_m(a), int(i), int(j)
    return det(M([[v for cj, v in enumerate(row) if cj != j - 1] for ri, row in enumerate(a.r) if ri != i - 1]))


def cofactor(a, i, j):
    i, j = int(i), int(j)
    return (-1) ** (i + j) * minor(a, i, j)


def adj(a):
    a = _as_m(a)
    n = a.shape[0]
    return M([[cofactor(a, j + 1, i + 1) for j in range(n)] for i in range(n)])


def E(n):
    n = int(n)
    return M([[int(i == j) for j in range(n)] for i in range(n)])


def _num(f, x):
    return float(f(x))


def D(f, x0, h=1e-5):
    return (_num(f, x0 + h) - _num(f, x0 - h)) / (2 * h)


def D2(f, x0, h=1e-4):
    return (_num(f, x0 + h) - 2 * _num(f, x0) + _num(f, x0 - h)) / (h * h)


def LIM(f, x0, side='双', h=1e-6):
    vals = []
    if side in ('双', '+', '右'):
        vals.append(_num(f, x0 + h))
    if side in ('双', '-', '左'):
        vals.append(_num(f, x0 - h))
    if len(vals) == 2 and abs(vals[0] - vals[1]) > 1e-3 * max(1, abs(vals[0])):
        raise ValueError('左右数值不一致，极限可能不存在')
    return sum(vals) / len(vals)


def INT(f, a, b, n=2000):
    a, b = float(a), float(b)
    hstep = (b - a) / n
    s = _num(f, a) + _num(f, b)
    for k in range(1, n):
        s += (4 if k % 2 else 2) * _num(f, a + k * hstep)
    return s * hstep / 3


SAFE_FUNCS = {
    '矩阵': lambda rows: M(rows), 'M': lambda rows: M(rows), '行列式': det, 'det': det, '秩': rank, 'rank': rank,
    '逆': inv, 'inv': inv, '转置': T, 'T': T, '伴随': adj, 'adj': adj, '余子式': minor, '代数余子式': cofactor,
    'E': E, '单位阵': E, '最简形': lambda a: rref(a)[0],
    '导数': D, '二阶导数': D2, '极限': LIM, '积分': INT,
    'sqrt': math.sqrt, 'sin': math.sin, 'cos': math.cos, 'tan': math.tan, 'ln': math.log, 'log': math.log,
    'exp': math.exp, 'arcsin': math.asin, 'arccos': math.acos, 'arctan': math.atan, 'abs': abs,
    'pi': math.pi, 'e': math.e, 'F': Fraction, '分数': Fraction,
}
SAFE_NODES = (ast.Expression, ast.Compare, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant,
              ast.List, ast.Tuple, ast.Lambda, ast.arguments, ast.arg, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt,
              ast.GtE, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd, ast.MatMult, ast.BoolOp,
              ast.And, ast.Or, ast.keyword)


def _close(a, b):
    if isinstance(a, M) or isinstance(b, M) or isinstance(a, list) or isinstance(b, list):
        return _as_m(a) == _as_m(b)
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a == b
    fa, fb = float(a), float(b)
    return abs(fa - fb) <= 1e-6 * max(1.0, abs(fa), abs(fb))


class _Approx(ast.NodeTransformer):
    """把 == 换成容差比较；整数字面量转为分数，保证矩阵精确运算。"""

    def visit_Constant(self, node):
        if isinstance(node.value, int) and not isinstance(node.value, bool):
            return ast.copy_location(ast.Call(ast.Name('F', ast.Load()), [node], []), node)
        return node

    def visit_List(self, node):
        self.generic_visit(node)
        if node.elts and all(isinstance(e, ast.List) for e in node.elts):
            return ast.copy_location(ast.Call(ast.Name('M', ast.Load()), [node], []), node)
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        if len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq):
            return ast.copy_location(ast.Call(ast.Name('_close', ast.Load()), [node.left, node.comparators[0]], []),
                                     node)
        return node


def check_calc(lines):
    """核算行：  定义 A = [[2,1],[4,3]]   或   逆(A) == [[F(3,2),F(-1,2)],[-2,1]]"""
    env, errs = dict(SAFE_FUNCS), []
    env['_close'] = _close
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        try:
            m = re.match(r'(?:定义\s+)?([A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff]*)\s*:?=\s*(.+)$', line)
            if m and '==' not in line:
                name, expr = m.group(1), m.group(2)
                tree = ast.parse(expr, mode='eval')
                _guard(tree)
                tree = ast.fix_missing_locations(_Approx().visit(tree))
                val = eval(compile(tree, '<核算>', 'eval'), {'__builtins__': {}}, env)
                env[name] = _as_m(val)
                continue
            tree = ast.parse(line, mode='eval')
            _guard(tree)
            tree = ast.fix_missing_locations(_Approx().visit(tree))
            val = eval(compile(tree, '<核算>', 'eval'), {'__builtins__': {}}, env)
            if val is not True:
                errs.append(f'核算不成立：{line}')
        except Exception as exc:  # noqa: BLE001 - 核算失败一律不放行
            errs.append(f'核算无法执行：{line}（{exc}）')
    return errs


def _guard(tree):
    for node in ast.walk(tree):
        if not isinstance(node, SAFE_NODES):
            raise ValueError(f'核算里不允许 {type(node).__name__}')
        if isinstance(node, ast.Name) and node.id.startswith('__'):
            raise ValueError('不允许的名字')


# ---------------------------------------------------------------- 规则与术语

def rules():
    return load_json(RULES)


def rules_version(extra=None):
    blob = RULES.read_bytes() + TERMS.read_bytes()
    if extra:
        blob += json.dumps(extra, ensure_ascii=False, sort_keys=True).encode()
    return sha256(blob)[:16]


def terms():
    return load_json(TERMS)


# ---------------------------------------------------------------- 会话状态

def session_path(day):
    return SESSION_DIR / f'第{int(day):02d}天.json'


def load_session(day):
    return load_json(session_path(day))


def current_session():
    ptr = load_json(SESSION_DIR / '当前.json')
    if not ptr:
        return None
    return load_session(ptr['天'])


def system_task():
    st = load_json(SYS / '学习记录/系统状态.json', {})
    return st.get('currentTask', {})


_S2_CACHE = {}


def day_events(day):
    day = int(day)
    if day in _S2_CACHE:
        return _S2_CACHE[day]
    r = subprocess.run([sys.executable, '-B', str(ROOT / 'phone_runtime.py'), 's2', 'view', '--day', str(day)],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit('取不到第%d天日表（phone_runtime.py s2 view 失败），停下诊断，不能凭记忆排课。\n%s'
                         % (day, r.stderr[-800:]))
    ev = json.loads(r.stdout)['events']
    _S2_CACHE[day] = sorted(ev, key=lambda e: e['order'])
    return _S2_CACHE[day]


def problem_index():
    idx = load_json(SYS / '资料/课堂题面/题面索引.json', {'parents': []})
    return {p['parentId']: p for p in idx['parents']}


def main_methods():
    d = load_json(SYS / '资料/教学备课母本/主干方法/题型挂靠.json', {'章节': {}})
    out = {}
    for ch in d.get('章节', {}).values():
        out.update(ch.get('主干方法', {}))
    return out


def t3_stages():
    m = load_json(SYS / '资料/教学备课母本/分阶段课堂/T3概念分段映射.json', {'events': []})
    return {e['eventId']: e['stages'] for e in m['events']}


# ---------------------------------------------------------------- 检查

class Result:
    def __init__(self):
        self.errors = []   # (编号, 说明)
        self.notes = []

    def add(self, code, msg):
        self.errors.append((code, msg))

    @property
    def ok(self):
        return not self.errors


TERM_CONTEXT_SKIP = re.compile(r'(下一段|下一项|下一步|今天(要|会)?学|本日|预告|之后(再)?学|后面(会|再)?讲|段尾)')


def detect_terms(text, term_list):
    """返回出现过的术语主词集合（长词优先，避免“向量”误吞“特征向量”）。"""
    found, masked = {}, text
    flat = []
    for t in term_list:
        for w in [t['词']] + t.get('同义', []):
            flat.append((w, t['词']))
    for w, main in sorted(flat, key=lambda x: -len(x[0])):
        if w in masked:
            found.setdefault(main, w)
            masked = masked.replace(w, '□' * len(w))
    return found


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[。！？!?；;])|\n', text) if s.strip()]


CN_NUM = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}


def cn_day(s):
    if s.isdigit():
        return int(s)
    if s in CN_NUM:
        return CN_NUM[s]
    if s.startswith('十'):
        return 10 + CN_NUM.get(s[1:], 0)
    if '十' in s:
        a, b = s.split('十', 1)
        return CN_NUM.get(a, 0) * 10 + CN_NUM.get(b, 0)
    return None


ROW_OP_RE = re.compile(r'(R_?\{?\d\}?\s*[+\-−]|r_?\{?\d\}?\s*[+\-−]|C_?\{?\d\}?\s*[+\-−]|c_?\{?\d\}?\s*[+\-−]|'
                       r'第[一二三四1-4]行[加减]|第[一二三四1-4]列[加减]|行倍加|列倍加|交换第|R_?\{?\d\}?\s*\\leftrightarrow|'
                       r'R_?\{?\d\}?\s*\\div|整行除以|每格除以)')
SO_RE = re.compile(r'(所以|因此|故|于是|从而|可得|得到|推出|\\Rightarrow|⇒)')


def run_checks(path, header, body, raw, state, ctx, simulate=False):
    """全部检查。state：会话状态（会被调用者在放行后推进）；ctx：规则、术语等。"""
    R = Result()
    rl, tl = ctx['rules'], ctx['terms']
    typ = header.get('类型', '')
    if typ not in TYPES:
        R.add('闸S00', f'头部“类型”必须是 {"、".join(TYPES)} 之一，现为“{typ}”')
        return R
    day = int(header.get('天', state.get('天', 0)) or 0)
    event = header.get('事件', '')
    try:
        seg = int(header.get('段', '1') or 1)
    except ValueError:
        R.add('闸S00', '“段”必须是数字')
        seg = 1
    secs = sections(body)
    text = plain_text(body)
    spans = math_spans(body)
    teaching = typ in TEACHING_TYPES

    # ---------- F：排版与语言
    no_path = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', body)
    no_math = MATH_RE.sub(' ', no_path)
    latin = [w for w in re.findall(r'[A-Za-z]{2,}', no_math)]
    allowed = set(rl['允许的拉丁字母串'])
    bad = sorted({w for w in latin if w not in allowed})
    if bad:
        R.add('闸F01', '正文夹了英文或字母串（公式外）：' + '、'.join(bad[:8]) + '。全程中文，字母只能出现在公式里')
    if '```' in body or re.search(r'(?<!`)`[^`\n]+`(?!`)', body):
        R.add('闸F02', '用了代码框或行内代码；矩阵、公式一律用 LaTeX')
    if '*' in no_math or '＊' in no_math:
        R.add('闸F03', '正文出现星号（含加粗记号）；学生正文不用星号')
    if 'ᵀ' in body:
        R.add('闸F04', '用了 Unicode 上标 ᵀ；转置写 $A^{\\mathsf T}$，列向量直接竖着写')
    TSUP = r'\s*\^\s*\{?\s*(?:T|\\mathrm\s*\{?\s*T\s*\}?|\\mathsf\s*\{?\s*T\s*\}?|\\top|\\intercal)\s*\}?'
    for _, m_, _ in spans:
        row_arrays = [x for x in re.findall(r'\\begin\{[pbv]?matrix\}(.*?)\\end\{[pbv]?matrix\}' + TSUP, m_, flags=re.S)
                      if '\\\\' not in x]
        if re.search(r'\([^()]*,[^()]*\)' + TSUP, m_) or row_arrays:
            R.add('闸F04', '用上标 T 把一行数写成列；列向量直接竖着写（真正的矩阵转置如 $A^{\\mathsf T}$ 可以用）')
            break
    for _, m, _ in spans:
        if re.search(r'(x_?0?|a|t)\s*\+\s*h\b|\bh\s*\\to\s*0|\{h\}', m):
            R.add('闸F05', '增量写成了 h；一律写 \\Delta x')
            break
    for _, m, _ in spans:
        hits = [c for c in rl['禁用LaTeX命令'] if re.search(r'\\' + re.escape(c) + r'(?![A-Za-z])', m)]
        if hits:
            R.add('闸F06', '用了手机显示不了的扩展命令：' + '、'.join('\\' + h for h in hits))
            break
    slash_math = [m for _, m, _ in spans if re.search(r'(?<![\\<])[0-9A-Za-z)}]\s*/\s*[0-9A-Za-z(\\{]', m)]
    if slash_math or re.search(r'(?<![0-9/])\d+\s*/\s*\d+(?![0-9/])', no_math):
        R.add('闸F07', '分式用了斜杠；一律写横线分式 \\frac{}{}（指数里的也一样）')
    if re.search(r'[₀-₉⁰-⁹⁻⁺]', no_math):
        R.add('闸F08', '公式外用了 Unicode 上下标字符；上下标一律写进 LaTeX')
    for disp, m, _ in spans:
        for piece in formula_lines(m, disp):
            rows = _split_top(piece, '\\\\') if disp else [piece]
            for row in rows:
                wd = latex_width(row, 1.0, disp) * WIDTH_SCALE
                if wd > LIMIT_EM:
                    R.add('闸F09', f'公式约 {wd:.1f} 个字宽，超过手机一屏（上限 {LIMIT_EM}）：{row.strip()[:60]}… 拆成几行')
                    break
    if re.search(r'^\s*\|.*\|\s*$', body, flags=re.M):
        R.add('闸F10', '用了表格；手机上课不用表格举例，改成分行或图')
    blocks = []
    for para in re.split(r'\n\s*\n', text):   # 列表的每一项单独算一块（审计第13条：标签加列表被当成一整段误拦）
        cur = []
        for line in para.splitlines():
            if re.match(r'^\s*(\d{1,2}[.、．]|[-•]|[①-⑳]|【)', line) and cur:
                blocks.append('\n'.join(cur))
                cur = []
            cur.append(line)
        if cur:
            blocks.append('\n'.join(cur))
    for blk in blocks:
        plain = re.sub(r'\s+', '', blk)
        if len(plain) > rl['段落字数上限']:
            R.add('闸F11', f'有一块文字 {len(plain)} 字，超过 {rl["段落字数上限"]} 字；分块、短句')
            break
    think = section_text(secs, '思路')
    for s in sentences(plain_text(think)):
        if len(re.sub(r'\s', '', s)) > rl['思路每句字数上限']:
            R.add('闸F11', f'思路里有长句（{len(s)}字）：{s[:30]}…；每环一句短话')
            break
    if re.search(r'[\ufffd\u0000-\u0008\u000b\u000c\u000e-\u001f\u200b-\u200f\u2028\u2029]', body):
        R.add('闸F12', '有乱码、零宽或控制字符')
    for item in rl['禁用说法']:
        if item['词'] in text:
            R.add('闸F13', f'用了已被否定的说法“{item["词"]}”：{item["原因"]}')
    if teaching:
        hits = [w for w in rl['施工词'] if w in text]
        if hits:
            R.add('闸F14', '课堂正文写了与学习无关的施工话：' + '、'.join(hits))
        tired = [w for w in rl['疲劳词'] if w in text]
        if tired and typ != '收口':
            R.add('闸F15', '把讲法问题归到疲劳或劝休息：' + '、'.join(tired) + '（只依据用户自述，收口只提一次）')
        if typ != '收口' and any(w in text for w in rl['收口建议词']):
            if state.get('收口建议次数', 0) >= 1:
                R.add('闸F15', '本次课已经提过一次收口，用户选了继续就不再催')
    if re.search(r'[（(][^）)\n]{0,30}[？?][）)]', text):
        R.add('闸F16', '括注里的反问句（让学生猜老师意思）；改成完整陈述句，交回动作逐条写')
    for _, m, _ in spans:
        if m.count('{') != m.count('}') or len(re.findall(r'\\begin\{', m)) != len(re.findall(r'\\end\{', m)):
            R.add('闸F17', f'公式括号或环境不配对，手机会显示乱码：{m[:40]}…')
            break
    if body.count('$') % 2 or body.count('\\(') != body.count('\\)') or body.count('\\[') != body.count('\\]'):
        R.add('闸F17', '公式定界符不成对')

    # 课中新要求（即时生效）
    for req in state.get('新要求', []):
        for w in req.get('禁用', []):
            if w and w in body:
                R.add('闸S23', f'违反课中新要求“{req["原话"]}”：出现了“{w}”')
        for w in req.get('必含', []):
            if teaching and typ in ('讲解', '重讲', '开场') and w and w not in body:
                R.add('闸S23', f'违反课中新要求“{req["原话"]}”：缺“{w}”')

    if typ == '事务':
        if spans or '$' in body or any(s not in ('段首', '正文') for s, _, _ in secs):
            R.add('闸S00', '“事务”只用于日号核对、授课权等非教学话；含公式或分节的讲课内容必须按教学类型过闸')
        if any(header.get(k) for k in ('事件', '段', '原题', '段名')):
            R.add('闸S00', '“事务”不写事件、段、原题：它不推进课堂，也不算任何事件的过闸')
        opened = (ctx.get('state') or {}).get('已开课')
        stage = (ctx.get('state') or {}).get('阶段')
        rest_ = re.sub(r'稍等一下|稍等|收到|好的|请拍照发我|拍好照片发我就行|我在|我看一下你的照片|我看一下照片|我看一下', '', body)
        if stage in ('待提交', '待重做') and (rest_ == body or re.sub(r'[\s，。！!、,.]', '', rest_)):
            R.add('闸S00', f'学生在作答（{stage}）时，“事务”只许说“稍等”“收到”“请拍照发我”这类短句，不能有任何别的话（题目保护）')
        if re.search(r'第[一二三四五六七八九十\d]+[行列]|这一[行列]|那一[行列]|[行列]变换|[行列]操作|展开|符号|提出|提醒|想法|降阶|零最多|代入|消掉|约分|换元|技巧|思路|步骤|答案|结果', body):
            R.add('闸S00', '“事务”里出现了做题用的词（行、列、展开、符号、思路、答案……）：涉及题目的话按教学类型过闸')
        if len(norm(body)) > (150 if opened else 600):
            R.add('闸S00', '“事务”超过字数（开课后150字，开课前接手报告600字）：长内容只能是讲课内容，按教学类型过闸、需审的先审')
        if opened and (not re.search(r'稍等|等我|马上|拍照|发我|收到|日号|第\s*\d+\s*天|授课权|换端|保存|先到这|继续|休息|好的|明白|停点|恢复|开课|接手|核实|确认', body)
                       or re.search(r'相乘|相加|相减|得到|叫做|就叫|算出|求出|办法|规律|等于|倒数|对角|消零|一定能|就能', body)):
            R.add('闸S00', '开课后的“事务”只用于稍等、拍照、日号核对、授课权、保存这类话，不能讲内容（审计二：短讲解改用白话也能混过）')
        hit = [w for w in (x['词'] for x in terms()['术语']) if len(w) >= 2 and w in body]
        if hit or re.search(r'定义|所以|因此|例如|公式|步骤|做法|方法|求法|算法', body):
            R.add('闸S00', '“事务”里出现了数学词或讲解说法（' + '、'.join(hit[:4]) + '）：讲课内容按教学类型过闸')
        return R

    # ---------- S：结构
    count_labels = {k: sum(1 for s, _, _ in secs if s == k) for k in ('思路', '接手', '规范答卷', '小总结', '段尾')}
    if any(v > 1 for v in count_labels.values()):
        R.add('闸S01', '一条消息里有两段（某一节出现两次）；一条消息只发一段，上一段收尾和下一段分开发')
    head_lines = [l.strip() for l in section_text(secs, '段首').splitlines() if l.strip()]
    if typ in ('讲解', '重讲', '开场'):
        if len(head_lines) < (2 if typ == '开场' else 3):
            R.add('闸S02', '段首要三句：标题（这一段做什么）、用途句（学什么、能解决哪类题）、承上句（用到前面哪个结论，第一段写“从头讲起”）')
        else:
            title = re.sub(r'^[#\s【]+|[】\s]+$', '', head_lines[0])
            if title.startswith('为什么'):
                R.add('闸S02', '标题不能用“为什么……”')
            if not any(k in ''.join(head_lines[1:]) for k in rl['用途句关键词']):
                R.add('闸S02', '段首缺用途句：说清学什么、学完能解决哪一类题（服务哪道真题）')
            if typ != '开场' and not any(k in ''.join(head_lines[1:]) for k in rl['承上句关键词']):
                R.add('闸S02', '段首缺承上句：要用到前面哪个结论；第一段写“从头讲起”')
    stems = header.get('原题', [])
    if stems and typ in ('讲解', '重讲', '净题'):
        idx = ctx['problems']
        for pid in split_items(stems):
            base = re.sub(r'-(WHOLE|P\d+)$', '', pid)
            p = idx.get(base)
            if not p:
                R.add('闸S03', f'原题 {pid} 在题面索引里找不到')
                continue
            if norm(p['stem']) not in norm(body):
                R.add('闸S03', f'{pid} 题干不是完整原文（不删、不缩写、不改写、不换数字）')
            for op in p.get('options', []):
                if norm(op['text']) not in norm(body):
                    R.add('闸S03', f'{pid} 选项 {op["label"]} 缺或被改写')
            if not re.search(r'20\d\d\s*年', body):
                R.add('闸S03', f'{pid} 没写出处（年份和题号）')
    if header.get('自编') == '是' and not re.search(r'自编|改编', body):
        R.add('闸S03', '自编或改编的示范题必须在正文明说“自编”或“改编自某题”')
    if think:
        for _, m, _ in math_spans(think):
            if re.search(r'\d', m) or '=' in m:
                R.add('闸S04', '思路里写了运算或本题数字；思路只讲为什么，结果留到步骤')
                break
        if re.search(r'[=＝]\s*-?\d', plain_text(think)):
            R.add('闸S04', '思路里写了结论数值')
    steps = section_text(secs, '步骤')
    step_heads = re.findall(r'^\s*(?:#{1,6}\s*)?(第[一二三四五六七八九十\d]+步[^\n]*)', steps, flags=re.M)
    if has_section(secs, '步骤') and not step_heads:
        R.add('闸S05', '步骤要分“第1步：做什么”这样的小标题')
    for h in step_heads:
        if re.match(r'第[^步]+步\s*[：:]?\s*为什么', h):
            R.add('闸S05', f'步骤标题不能写成“为什么……”：{h[:20]}')
    hand = section_text(secs, '接手')
    hand_items = re.findall(r'^\s*(?:[①②③④⑤⑥]|\d+[.、．)]|[（(]\d+[）)])', hand, flags=re.M)
    if has_section(secs, '接手') and len(hand_items) > 2:
        R.add('闸S06', f'接手一轮要做 {len(hand_items)} 项，超过两项')
    if typ == '讲解' and new_terms(header) and not has_section(secs, '接手') and not header.get('无接手理由'):
        R.add('闸S06', '新内容段要给接手题让学生自己做（讲到能接手为止）；确实不需要的在头部写“无接手理由”')
    if has_section(secs, '接手') and not hand_items and not re.search(r'(交|写出|算出|求|判断|说明)', hand):
        R.add('闸S06', '接手没有逐条写清要你交什么')
    ans = header.get('接手答案', '')
    if ans and typ in ('讲解', '重讲', '净题'):
        for a in split_items(ans):
            if len(norm(a)) >= 2 and norm(a) in norm(section_text(secs, '接手') + section_text(secs, '段尾')):
                R.add('闸S07', f'接手答案“{a}”出现在交回前的正文里')
        if has_section(secs, '规范答卷'):
            R.add('闸S07', '同一条消息里既发接手题又给规范答卷；规范答卷等真实提交、核完再给')
    if typ in ('讲解', '净题') and has_section(secs, '规范答卷') and has_section(secs, '接手'):
        R.add('闸S07', '提交前不能给规范答卷')
    summ = section_text(secs, '小总结')
    if summ:
        for line in [l for l in summ.splitlines() if re.match(r'^\s*(?:[-•·]|\d+[.、．)]|[①②③④⑤⑥⑦⑧])', l)]:
            if not (MATH_RE.search(line) or re.search(r'\d|例|如|比如|本题|本段', line)):
                R.add('闸S08', f'小总结这一条没配本段例子：{line.strip()[:30]}')
    tail = section_text(secs, '段尾')
    if typ in ('讲解', '重讲', '核答') and (has_section(secs, '小总结') or typ in ('讲解', '重讲')):
        if not tail.strip():
            R.add('闸S09', '缺段尾：进度一行、下一段是什么、这一轮要你做什么')
        else:
            if not re.search(r'下一(段|项)', tail):
                R.add('闸S09', '段尾没写下一段是什么')
            if typ in ('讲解', '重讲') and not (re.search(r'\d+\s*分', tail) and re.search(r'剩', tail)):
                R.add('闸S09', '段尾进度一行要写已用约几分钟、计划几分钟、还剩几段（D1F第8条）')
            nxt = header.get('下一段', '')
            if not nxt:
                R.add('闸S09', '头部缺“下一段”（照段表或日表原文）')
            elif nxt not in tail:
                R.add('闸S09', f'段尾写的下一段与头部“{nxt}”不一致')
            expect = ctx.get('next_label')
            if expect and nxt and nxt != expect:
                R.add('闸S09', f'下一段应为“{expect}”（照备课包顺序），现写“{nxt}”')
    paper = section_text(secs, '规范答卷')
    ekind = next((e.get('kind') for e in (ctx.get('events') or []) if e.get('id') == header.get('事件')), '')
    # 复验只核学生交出的那一段、不给中间结果（复验净题原文），规范答卷与主法不强制，由审查判断（审计二第6条）
    if typ == '核答' and header.get('原题') and header.get('下一步') != '等重做' and not paper and ekind != 'retest':
        R.add('闸S10', '讲题的核答要给规范答卷（J19）')
    if paper:
        for w in rl['答卷禁用讲解词']:
            if w in paper:
                R.add('闸S10', f'规范答卷里写了讲解性文字“{w}”；答卷按考场标准写')
        fin = header.get('最终答案', '')
        if fin and norm(paper).count(norm(fin)) > 2:
            R.add('闸S10', '规范答卷结论写了不止一次；一条线，结论只写一次')
    if typ == '净题':
        pids = split_items(header.get('原题', []))
        if not pids:
            R.add('闸S11', '净题头部要写“原题：题号”，程序据此核题干完整')
        extra = norm(plain_text(body))
        for pid in pids:
            p = ctx['problems'].get(re.sub(r'-(WHOLE|P\d+)$', '', pid))
            if p:
                extra = extra.replace(norm(plain_text(p['stem'])), '')
                for op in p.get('options', []):
                    extra = extra.replace(norm(plain_text(op['text'])), '')
        for w in rl['净题禁用词']:
            if norm(w) in extra:
                R.add('闸S11', f'净题里出现提示性的话“{w}”；交卷前只发中性标题、完整题目和作答要求')
        if IMG_RE.search(body) and not header.get('原题图'):
            R.add('闸S11', '净题附了图；只允许原题自带的图（头部写“原题图：路径”）')
        n1 = ctx.get('n1_result')
        if n1 is not None and not n1.get('pass'):
            R.add('闸S11', 'N1发送负载核验未通过：' + '；'.join(n1.get('errors', [])[:3]))
    if typ == '答疑':
        if not re.search(r'回到[：:]', body.strip().splitlines()[-1] if body.strip() else ''):
            R.add('闸S12', '答疑最后一行要写“回到：……”，说明回到原题哪一步')
        if not header.get('学生提问'):
            R.add('闸S21', '答疑头部要写“学生提问：用户原话”')
    if typ == '重讲':
        if not header.get('学生原话'):
            R.add('闸S21', '重讲头部要写“学生原话”（用户要求重讲的原话）')
        need = ('段首',) + (('接手',) if header.get('有接手', '是') == '是' else ())
        if not all(has_section(secs, k) or k == '段首' for k in need) or len(head_lines) < 3:
            R.add('闸S13', '重讲必须从段首开始完整发一段（段首→讲解→接手），不能只发改动处')
    verdict_only = typ == '核答' and pure_verdict(secs, header)   # 纯判定只复述学生做过的操作，不是新讲操作
    if ROW_OP_RE.search(text + ' ' + ' '.join(m for _, m, _ in spans)) and typ in ('讲解', '重讲', '核答', '答疑') \
            and not verdict_only:
        if not re.search(r'目标[：:]', text) or not re.search(r'找法[：:]', text):
            R.add('闸S14', '有行列操作，但没在操作前写“目标：……”和“找法：……”')
        ops = [m.start() for m in ROW_OP_RE.finditer(body)]
        shows = [m.start() for m in re.finditer(r'\\begin\{[pbvV]?matrix\}|!\[', body)]
        for p in ops:
            if not any(0 <= s - p <= 600 for s in shows):
                R.add('闸S15', '有一步行列操作后面没有紧跟完整矩阵或图；矩阵、行列式、消元每步配图')
                break
    for m in re.finditer(r'看图', body):
        after = body[m.end(): m.end() + 260]
        im = IMG_RE.search(after)
        if not im or after[:im.start()].count('\n') > 3:
            R.add('闸S16', '说了“看图”，后面没有紧跟图片（前文→图→后文）')
            break
    for alt, pth in IMG_RE.findall(body):
        p = Path(pth)
        cand = [p] if p.is_absolute() else [ROOT / p, SYS / p]
        if not any(c.exists() for c in cand):
            R.add('闸S16', f'图片不存在：{pth}')
        if not alt.strip():
            R.add('闸S16', f'图片缺说明：{pth}')
    if IMG_RE.search(body):
        first = body.strip().splitlines()[0] if body.strip() else ''
        if IMG_RE.match(first.strip()):
            R.add('闸S16', '图放在最前面；先一句引导，再紧接图')

    # ---------- 讲法硬检查（讲法类能程序判的全部程序判）
    nonempty = [i for i, l in enumerate(body.splitlines()) if l.strip()]
    cut = nonempty[2] + 1 if len(nonempty) >= 3 else len(body.splitlines())
    secs_after = '\n'.join(body.splitlines()[cut:])     # 段首三句之后的正文
    talk_text = '\n'.join(l for l in text.replace(tail, '').splitlines() if not TERM_CONTEXT_SKIP.search(l)) \
        if tail else '\n'.join(l for l in text.splitlines() if not TERM_CONTEXT_SKIP.search(l))
    declared_nt = new_terms(header)
    if typ in ('讲解', '重讲') and declared_nt:
        first_ex = None
        for disp, m, pos in math_spans(secs_after):
            if re.search(r'\d', m):
                first_ex = pos
                break
        for main, al in declared_nt:
            names = [main] + al
            hits = [secs_after.find(n) for n in names if secs_after.find(n) >= 0]
            first_name = min(hits) if hits else None
            if first_name is not None and (first_ex is None or first_name < first_ex):
                R.add('闸S26', f'“{main}”的名字出现在第一个具体例子之前；先用本题具体数演示，看懂后再命名')
    for fx in rl['固定说法']:
        w_ = fx['词']
        explaining = any(w_ == m or w_ in al for m, al in declared_nt) or \
            (w_ in talk_text and w_ not in state.get('已复习', []) and w_ not in state.get('本次已讲', []) and typ in ('讲解', '重讲', '答疑'))
        if explaining:
            miss = [k for k in fx['必含'] if k not in body]
            if miss:
                R.add('闸S27', f'讲或复习“{w_}”要用固定说法（{fx["来源"]}）：缺“{"、".join(miss)}”')
    sents = sentences(MATH_RE.sub(lambda m_: m_.group(0), body))
    for i, sx in enumerate(sents):
        for trig in rl['条件触发']:
            if not any(t in sx for t in trig['触发']):
                continue
            if trig.get('需结论') and not SO_RE.search(sx):
                continue
            window = ' '.join(sents[max(0, i - 3): i + 1])
            groups = trig['需有']
            lacking = [g for g in groups if not any(k in window for k in g)]
            if lacking:
                R.add('闸S28', f'“{sx[:30]}”之前缺条件：{"；".join("/".join(g) for g in lacking)}（{trig["来源"]}）')
    if typ in ('讲解', '重讲', '核答') and (header.get('原题') or has_section(secs, '规范答卷')) \
            and not (ekind == 'retest' and not has_section(secs, '规范答卷')):
        code = header.get('主法', '')
        methods = ctx.get('methods', {})
        if not code:
            R.add('闸S29', '讲题或给规范答卷要在头部写“主法：主干方法编号”（选最简单最不易错的主法）')
        elif code not in methods:
            R.add('闸S29', f'主法 {code} 不在主干方法表里')
    if '快法' in text:
        fast = header.get('快法', '')
        methods = ctx.get('methods', {})
        if not fast or fast not in methods or not ('快' in methods.get(fast, '') or fast.endswith('速')):
            R.add('闸S34', '提到快法，头部“快法”必须是主干方法表里确有的快法编号；没有快法就直接说主法就是最快的')
    if typ in ('讲解', '重讲') and has_section(secs, '接手'):
        mp = header.get('接手对应', '')
        heads_all = re.findall(r'第([一二三四五六七八九十\d]+)步', section_text(secs, '步骤') + section_text(secs, '题目'))
        nums = {str(cn_day(h)) for h in heads_all}
        if not mp:
            R.add('闸S31', '有接手题，头部要写“接手对应：①第1步；②第2步”，说明每问在本段哪一步示范过')
        else:
            for item in re.split(r'[;；]', mp):
                mm = re.search(r'第([一二三四五六七八九十\d]+)步', item)
                if not mm or str(cn_day(mm.group(1))) not in nums:
                    R.add('闸S31', f'接手对应“{item.strip()}”指向的步骤在本段没有示范')
            if len([x for x in re.split(r'[;；]', mp) if x.strip()]) < len(hand_items):
                R.add('闸S31', '接手对应没有覆盖每一问')
    if typ in ('讲解', '重讲') and len(head_lines) >= 2:
        if not re.search(r'真题|\d{4}\s*年|第\s*\d+\s*题|考题|考试', ''.join(head_lines[1:])):
            R.add('闸S32', '段首要说清这一段服务哪道真题或哪个考试任务（主线），不能只说学什么')
    # ---------- 2026-11-20 第二批：把审查类条目中能程序判断的改成程序拦截
    if typ == '开场':
        evs = ctx.get('events') or []
        ids_ = [e['id'] for e in evs]
        start = ids_.index(event) + 1 if event in ids_ else 0
        need_n = len([e for e in evs[start:] if e['kind'] not in ('buffer', 'repair')])
        listed = len(re.findall(r'^\s*(?:\d+[.、．)]|[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮])', body, flags=re.M))
        if need_n and listed < need_n:
            R.add('闸S35', f'开场要按顺序列出今天全部 {need_n} 项（现列 {listed} 项），不漏细项')
    if typ in ('讲解', '重讲') and header.get('原题') and len(step_heads) >= 2:
        if '连等' not in text:
            R.add('闸S36', '把一道题拆成几步讲时，要先说一句“考场上写成一条连等式”，并在规范答卷给连等版')
    if '右乘' in text and typ in ('讲解', '重讲', '答疑', '核答'):
        prod_pos = None
        for disp, m, pos in math_spans(body):
            if m.count('\\begin{') >= 2 and '=' in m:
                prod_pos = pos
                break
        col_talk = re.search(r'第\s*[一二三四\d]\s*列(不动|变|换|加|减|乘)|列(的)?变化', body)
        if col_talk and (prod_pos is None or prod_pos > col_talk.start()):
            R.add('闸S37', '讲右乘时，先按行配列算出完整乘积矩阵，再逐列比较，最后才归纳列的变化')
    for m in IMG_RE.finditer(body):
        before = [l for l in body[:m.start()].splitlines() if l.strip()]
        prev2 = before[-2:]
        if any('$$' in l or '\\begin{' in l for l in prev2):
            R.add('闸S38', '图前先抄了一遍计算；先一句引导，紧接图，图里有的不再用文字和公式重复')
            break
        if before and len(re.sub(r'\s', '', plain_text(before[-1]))) > 60:
            R.add('闸S38', '图前的引导要一句短话，紧接着放图')
            break
    if typ == '核答' and header.get('预写') != '是':
        parts_ = [x for x in re.split(r'[;；]', ' '.join(header.get('学生原答', []))) if x.strip()]
        verdicts = re.findall(r'^\s*(?:[①②③④⑤⑥⑦⑧]|第\s*[一二三四五六七八\d]+\s*[行步问])', section_text(secs, '核答'),
                              flags=re.M)
        if len(parts_) >= 2 and len(verdicts) < len(parts_):
            R.add('闸S39', f'学生交了 {len(parts_)} 处（学生原答用“；”分开），核答要逐处给出对错，现只有 {len(verdicts)} 处')
    sorry = [x for x in sentences(text) if re.search(r'抱歉|我错了|我的问题|我讲错|是我没|对不起', x)]
    if len(sorry) > 2:
        R.add('闸S40', '认错一两句就够，马上给改正后的讲法')
    if re.search(r'\\leftarrow|←|\\gets', body) and ROW_OP_RE.search(text + ' ' + ' '.join(m_ for _, m_, _ in spans)):
        R.add('闸S41', '行操作不用赋值箭头“←”；写成“原行经运算→新行”')
    if re.search(r'\\frac\{\s*[Rr]_|\\frac\{\s*\\text\{第', body):
        R.add('闸S41', '行除法不用无除数的横线；写“原行→每格除以几→新行”')
    for x in sentences(text):
        if '行' in x and re.search(r'减', x) and re.search(r'加上', x):
            R.add('闸S41', f'减法和加负数混在一句里说：“{x[:30]}”；先写要减去的完整倍数行，整排左侧写减号')
            break
    if re.search(r'累计|连续左乘|连乘起来', text) and not re.search(r'从\s*\$?E\$?\s*开始|从单位矩阵开始', body):
        R.add('闸S42', '要累计操作时，先写从E开始的完整过程，再说明E为什么能省去')
    if typ in ('讲解', '重讲'):
        early = section_text(secs, '思路') + section_text(secs, '段首') + section_text(secs, '接手')
        if re.search(r'答案(是|为|就是)|结果(一定|就)是|最后会得到', plain_text(early)):
            R.add('闸S43', '在学生动手前预报了答案或结果；只说要做什么、为什么')
    for sc in rl['适用范围说法']:
        if any(sc['词'] == m_ or sc['词'] in al for m_, al in new_terms(header)):
            if not any(all(k in body for k in alt) for alt in sc['必含其一']):
                R.add('闸S44', f'讲“{sc["词"]}”要一次讲全适用范围：{sc["说明"]}（{sc["来源"]}）')

    if summ and typ in ('讲解', '重讲', '核答'):
        for line in summ.splitlines():
            if re.search(r'认出它|认法', line) and not (MATH_RE.search(line) or re.search(r'[“「"].+?[”」"]', line)):
                R.add('闸S45', '小结里“认法/认出它”要写成题目里的具体样子（式子或题目原话），不写笼统的话')
                break

    # ---------- 已讲清单与出处
    taught = ctx['taught']        # 主词 → 天集合
    session_new = set(state.get('本次已讲', []))
    recapped = set(state.get('已复习', []))
    declared = new_terms(header)
    declared_main = [m for m, _ in declared]
    declared_all = set(declared_main) | {a for _, al in declared for a in al}
    if typ in ('讲解', '重讲') and len(declared_main) > 1:
        R.add('闸S18', '一段只引入一个新东西，现声明了：' + '、'.join(declared_main) + '；附带的另起一段')
    check_text = '\n'.join(l for l in text.splitlines() if not TERM_CONTEXT_SKIP.search(l))
    if typ not in ('开场', '净题'):
        check_text = check_text.replace(tail, '') if tail else check_text
        found = detect_terms(check_text, tl['术语'])
        for main, word in found.items():
            if main in declared_all or word in declared_all:
                continue
            if main in session_new:
                continue
            if main in taught:
                continue
            R.add('闸S18', f'用了没讲过的词“{word}”：先在本段定义（头部写“新讲”），或换成已讲过的说法')
        for main in found:
            if main in taught and main not in session_new and main not in recapped and ctx['need_recap'].get(main):
                days = sorted(taught[main])
                ok = any(re.search(r'第\s*(%s)\s*天' % '|'.join(str(d) for d in days), s) and
                         any(w in s for w in [main] + ctx['aliases'].get(main, [])) for s in sentences(text))
                if not ok:
                    R.add('闸S17', f'本次课第一次用到“{main}”（第{"、".join(map(str, days))}天学的），先一句话加例子复习，并说准第几天')
    for s in sentences(text):
        for m in re.finditer(r'第\s*([一二三四五六七八九十\d]+)\s*天', s):
            n = cn_day(m.group(1))
            hit = detect_terms(s, tl['术语'])
            for main in hit:
                if main in taught and n not in taught[main] and n != day and n is not None and n < day:
                    R.add('闸S17', f'出处说错：“{main}”是第{"、".join(map(str, sorted(taught[main])))}天学的，正文写第{n}天')
    for m in re.finditer(r'(前面|之前|上次|刚才|已经|第\s*[一二三四五六七八九十\d]+\s*天)(讲过|学过|教过)', text):
        seg_text = re.split(r'[；;。！？\n]', text[m.start(): m.start() + 40])[0]  # 只看同一分句，不跨到后面“今天新讲的…”
        hit = detect_terms(seg_text, tl['术语'])
        for main in hit:
            if main not in taught and main not in session_new:
                R.add('闸S18', f'说“{m.group(0)}{main}”，但已讲清单里没有它（没讲过不能说讲过）')

    # ---------- 进度
    prog = check_progress(typ, header, day, event, seg, state, ctx)
    for code, msg in prog:
        R.add(code, msg)

    # ---------- 核算
    calc = header.get('核算', [])
    has_calc_text = any(re.search(r'\d', m) and re.search(r'=|\\ne|<|>', m) for _, m, _ in spans)
    if has_calc_text and typ in ('讲解', '核答', '重讲', '答疑') and not calc:
        R.add('闸S20', '正文有计算结论，头部没有“核算”；每个算出来的结果都要写成核算让程序重算')
    if calc:
        for e in check_calc(calc):
            R.add('闸S20', e)

    # ---------- 审查记录
    if needs_review(typ, header, secs, body):
        ctx['_body'] = body
        rev = check_reviews(path, raw, header, body, secs, typ, ctx, simulate)
        for code, msg in rev:
            R.add(code, msg)
    return R


def needs_review(typ, header, secs, body=None):
    if typ in REVIEW_TYPES:
        return True
    if typ == '净题':   # 题干和标准作答要求之外多出一句就要审（审计四：净题能夹“先把四行加到第一行”）
        return bool(clean_extra(header, header.get('_body', '') if body is None else body))
    if typ in REVIEW_IF_CONTENT:
        if bool(new_terms(header)) or any(has_section(secs, k) for k in ('规范答卷', '步骤', '思路', '小总结', '接手')):
            return True
        return not pure_verdict(secs, header)
    return False


CLEAN_TITLE = re.compile(r'^(?:复验|练习|独立完成|题目|净题)?[：:]?\s*\d{4}年(?:数学二|数学（二）|数学\(二\))?第\d+题'
                         r'(?:[（(]第\d+天做过[）)])?[：:]?$')   # 括注只许“第N天做过”（审计五：标题括注夹提示）
CLEAN_HEADS = ('题目与条件', '题目', '作答要求')


def _ckey(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\\[()\[\]]|\$', '', s)
    return re.sub(r'[\s，。、；;：:！!？?“”"（）()·．.,—-]', '', s)


def clean_source(event):
    """复验净题原文里给学生的那一节（第一个标题下的说明），不含教师用的“指定片段”等。"""
    f = SYS / f'资料/教学备课母本/N1训练与补救/复验净题/{event}.md'
    if not event or not f.is_file():
        return ''
    parts = re.split(r'^#\s.*$', f.read_text(encoding='utf-8-sig'), flags=re.M)
    return parts[1] if len(parts) > 1 else ''


def clean_extra(header, body):
    """净题里多出来的句子：不是中性标题、节名、原题题干与选项、标准作答要求（规则.json“净题标准要求”）
    或复验净题原文说明里的原句。返回这些句子；有就要审。"""
    stems, figs = [], set()
    probs = problem_index()
    for pid in split_items(header.get('原题', [])):
        p = probs.get(re.sub(r'-(WHOLE|P\d+)$', '', pid))
        if p:
            stems.append(_ckey(p['stem']))
            stems += [_ckey(op['text']) for op in p.get('options', [])]
            figs |= {f.get('sha256') for f in p.get('figures', []) if f.get('sha256')}
    allowed = {_ckey(x) for x in rules().get('净题标准要求', [])}
    src = {_ckey(x) for x in re.split(r'[。；;！!]', clean_source(header.get('事件', ''))) if _ckey(x)}
    extra = []
    for m in IMG_RE.finditer(body):   # 图只许是这道题题面索引里登记的原题图（按 sha256 核，审计五：附别的题的图）
        cand = [ROOT / m.group(2), SYS / m.group(2)]
        f = next((c for c in cand if c.is_file()), None)
        if not f or sha256(f.read_bytes()) not in figs:
            extra.append('图：' + m.group(2))
    for line in body.splitlines():
        l = re.sub(r'^#{1,6}\s*', '', line.strip())
        l = IMG_RE.sub('', l).strip()
        hm = re.fullmatch(r'【([^】]{1,10})】[：:]?', l)
        if not l or (hm and hm.group(1) in CLEAN_HEADS) or CLEAN_TITLE.match(l):
            continue
        l = re.sub(r'^[（(]?[A-D][)）.．、]\s*', '', l)   # 选项标签
        k = _ckey(l)
        if not k or any(k in s for s in stems):
            continue
        l = re.sub(r'^(?:\d{1,2}[.、．]|[①-⑳])\s*', '', l)
        l = re.sub(r'^作答要求[：:]\s*', '', l)
        for pc in re.split(r'[。；;！!]', l):
            kp = _ckey(pc)
            if not kp or kp in allowed or re.fullmatch(r'限时\d+分钟', kp) or kp in src:   # 复验原文按整句比（审计五：子串拼接）
                continue
            extra.append(pc.strip())
    return extra


def pure_verdict(secs, header):
    """纯判定核答（审计二收紧）：只有【核答】一节；每行写成“①〈学生原答里的某一处〉：对/错/漏……”，
    判定词紧跟冒号，后面最多一短句（20字内）；定位要能在头部“学生原答”里找到；不出现学生原答里没有的数学词。"""
    if any(s not in ('段首', '核答') for s, _, _ in secs):
        return False
    txt = '\n'.join(x for _, _, x in secs)
    lines = [l.strip() for l in txt.splitlines() if l.strip() and not l.strip().startswith('下一步')]
    ans = norm(''.join(header.get('学生原答') or []))
    if not lines or not ans or len(norm(txt)) > 300 or '$' in txt:
        return False
    if re.search(r'所以|因此|因为|于是|可得|故|办法|方法|做法|技巧|快|招|先把|再把|就能|对照|记牢', txt):
        return False
    for l in lines:
        m = re.match(r'^[①-⑳\d]*[.、．)）]?\s*(.{1,30}?)[：:]\s*(对|错|不对|漏写|漏)[。.，,]?(.*)$', l)
        if not m or len(norm(m.group(3))) > 20:
            return False
        tail = norm(m.group(3))
        if tail and not (tail in ans or re.fullmatch(r'应为.{1,10}', tail)):
            return False   # 对错后面只许接学生原答里的原话，或“应为……”（审计三：尾巴里能夹新做法）
        if re.search(r'加到|提出|减|化成|成三角|变成|乘|除|移|代', m.group(3)):
            return False
        loc = norm(m.group(1))
        if not any(loc[i:i + 2] in ans for i in range(max(1, len(loc) - 1))):
            return False
    words = [w for w in (x['词'] for x in terms()['术语']) if len(w) >= 2 and w in txt and w not in ans]
    return not words


def check_progress(typ, header, day, event, seg, state, ctx):
    out = []
    if not state.get('已开课'):
        out.append(('闸S19', '还没有“开课”（用户明确说“开始”后运行 开课 --原话），不能发教学内容'))
        return out
    if typ in ('答疑', '收口'):
        return out
    events = ctx.get('events') or []
    ids = [e['id'] for e in events]
    kinds = {e['id']: e['kind'] for e in events}
    if event and ids and event not in ids:
        out.append(('闸S19', f'事件 {event} 不在第{day}天日表里'))
        return out
    ev = next((e for e in events if e['id'] == event), None)
    if ev and ev.get('rangeIds') and ev.get('kind') in ('question', 'retest') and typ in ('讲解', '重讲', '核答', '净题') \
            and (not header.get('原题') or not set(header.get('原题')) <= set(ev['rangeIds'])):   # 审计第10条：题目完整与保护不能靠自报
        out.append(('闸S03', f'{event} 是原题事件，头部“原题”要写日表登记的 {"、".join(ev["rangeIds"])}（据此核题干完整和题目保护）'))
    cur = state.get('位置')
    pending = state.get('阶段')
    if typ == '核答':
        if not header.get('学生原答') and header.get('预写') != '是':
            out.append(('闸S21', '核答头部必须写“学生原答”（真实提交的转写或摘要）；没有提交不核答、不给规范答卷'))
        if not cur or cur['事件'] != event or cur['段'] != seg:
            out.append(('闸S19', f'核答对象 {event} 第{seg}段 与当前待核的 {cur} 不一致'))
        elif pending not in ('待提交', '待重做', '已交待核'):
            out.append(('闸S19', '当前没有等待提交的接手或净题，不能发核答'))
        elif header.get('预写') == '是' and pending != '已交待核':
            out.append(('闸S19', '课前预写的规范答卷和小总结，要先发针对实际作答的核答反馈（头部“下一步：接规范答卷”）再发'))
        return out
    if typ == '重讲':
        if not cur or cur['事件'] != event or cur['段'] != seg:
            out.append(('闸S19', f'重讲对象应是当前段 {cur}'))
        return out
    # 开场、讲解、净题：新的一段
    if pending in ('待提交', '待重做'):
        out.append(('闸S19', f'上一段（{cur["事件"]} 第{cur["段"]}段）的接手还没提交核答，不能发下一段'))
        return out
    if pending == '待续讲':
        if not (typ == '讲解' and header.get('续讲') == '是' and cur and cur['事件'] == event and cur['段'] == seg):
            out.append(('闸S22', f'{cur["事件"]} 第{cur["段"]}段标了必讲续讲，续讲没讲完不能进下一段'))
        return out
    if typ == '开场':
        first = ids[0] if ids else None
        if event != first:
            out.append(('闸S19', f'开场的事件应为 {first}'))
        if cur and cur.get('事件') != state.get('恢复事件'):
            out.append(('闸S19', '本次课已经开讲，不能再发开场'))
        return out
    resume = state.get('恢复事件')
    if not cur:
        if event != resume:
            out.append(('闸S19', f'本次课第一段应从恢复位置 {resume} 接着讲，不从别处开始'))
        return out
    if event == cur['事件']:
        if typ == '讲解' and header.get('续讲') == '是':
            return out
        if seg != cur['段'] + 1:
            out.append(('闸S19', f'段号应为 {cur["段"] + 1}（上一段是第{cur["段"]}段）'))
        return out
    # 换到下一事件
    if seg != 1:
        out.append(('闸S19', '新事件要从第1段开始'))
    if cur['事件'] in ids and event in ids:
        a, b = ids.index(cur['事件']), ids.index(event)
        skipped = [x for x in ids[a + 1:b] if kinds.get(x) not in ('repair', 'buffer')]
        if b <= a:
            out.append(('闸S19', f'{event} 在 {cur["事件"]} 之前，不能倒回去重开'))
        elif skipped and not header.get('挪动'):
            out.append(('闸S19', '跳过了 ' + '、'.join(skipped) + '；挪动要用户同意，头部写“挪动：用户原话”'))
        if not state.get('事件已完成', {}).get(cur['事件']) and not header.get('挪动'):
            out.append(('闸S19', f'上一事件 {cur["事件"]} 还没讲完（头部“本事件完”未标），不能换下一事件'))
    if kinds.get(event) == 'retest' and typ != '净题':
        out.append(('闸S11', '复验事件第一条只能发净题'))
    if kinds.get(event) in ('question',) and ctx.get('protected_event') and typ != '净题':
        out.append(('闸S11', '保护题首次只能发净题'))
    return out


# ---------------------------------------------------------------- 逐处拆分与审查

def checkpoints(body, header, secs, ctx):
    """把草稿拆成必须逐处审到的点。返回 [(编号, 内容)]。"""
    pts = []
    text = plain_text(body)
    n = 0
    for s in sentences(MATH_RE.sub(lambda m: m.group(0)[:80], body)):
        if SO_RE.search(s):
            n += 1
            pts.append((f'所以-{n}', s[:160]))
    for i, h in enumerate(re.findall(r'^\s*(?:#{1,6}\s*)?(第[一二三四五六七八九十\d]+步[^\n]*)', section_text(secs, '步骤'),
                                     flags=re.M), 1):
        pts.append((f'步骤-{i}', h[:80]))
    found = detect_terms(text, ctx['terms']['术语'])
    for main in found:
        pts.append((f'术语-{main}', main))
    for i, (alt, pth) in enumerate(IMG_RE.findall(body), 1):
        pts.append((f'图-{i}', f'{alt}｜{pth}'))
    summ = section_text(secs, '小总结')
    k = 0
    for line in summ.splitlines():
        if re.match(r'^\s*(?:[-•·]|\d+[.、．)]|[①②③④⑤⑥⑦⑧])', line):
            k += 1
            pts.append((f'小总结-{k}', line.strip()[:100]))
    hand = section_text(secs, '接手')
    k = 0
    for line in hand.splitlines():
        if re.match(r'^\s*(?:[①②③④⑤⑥]|\d+[.、．)]|[（(]\d+[）)])', line):
            k += 1
            pts.append((f'接手-{k}', line.strip()[:100]))
    k = 0
    for disp, m, _ in math_spans(body):
        if disp and re.search(r'\d', m) and '=' in m:
            k += 1
            pts.append((f'算式-{k}', m.strip()[:120]))
    return pts


def review_items(typ, secs, ctx):
    items = []
    for q in ctx['rules']['审查项']:
        if typ not in q['适用']:
            continue
        need = q.get('需有节')
        if need and not any(has_section(secs, x) for x in need):
            continue
        body = ctx.get('_body', '')
        if q.get('需有图') and not IMG_RE.search(body):
            continue
        if q.get('需含') and not any(w in body for w in q['需含']):
            continue
        items.append(q)
    for i, req in enumerate(ctx['state'].get('新要求', []), 1):
        items.append({'编号': f'N{i:02d}', '问题': f'课中新要求（用户原话“{req["原话"]}”）在本段全部做到了吗？', '需引用': False})
    return items


# 考核样例：只取内容本身就看得出错的坏样例（不依赖进度、术语表、头部的）
CANARY_CODES = {'闸F01', '闸F02', '闸F03', '闸F04', '闸F05', '闸F06', '闸F07', '闸F08', '闸F10', '闸F12', '闸F13',
                '闸F14', '闸F15', '闸F16', '闸F17', '闸S04', '闸S05', '闸S06', '闸S14', '闸S26', '闸S27', '闸S28',
                '闸S34', '闸S36', '闸S37', '闸S40', '闸S41', '闸S42', '闸S43', '闸S44'}


GOOD_CANARIES = ('好-事务.md', '好-净题复验.md')   # 混入好样例：一律判“不过”的审查会答错
PROCESS_CODES = {'闸S09', '闸S19', '闸S21', '闸S22', '闸S24', '闸S25'}   # 样例只是片段才触发的流程检查，不算这段的内容错


def canary_pool():
    pool = []
    for c in sorted(REGRESS_DIR.glob('坏-*.md')):
        h, b = parse_draft(c.read_text(encoding='utf-8'))
        codes = set(split_items(h.get('期望', '').replace('拦', '')))
        if codes & CANARY_CODES and h.get('夹具审查') != '是':
            chk = {x['编号']: x.get('出处', '') for x in rules()['机械检查']}
            src = h.get('来源', '') + ' ' + ' '.join(chk.get(c_, '') for c_ in codes)
            if canary_ids(src) != {'__无__'}:
                pool.append((c.name, b.strip(), src))
    return pool


def canary_ids(src):
    """考核段对应的写明条文编号：来自样例的“来源”和所拦检查的出处。"""
    ids = set(re.findall(r'T\d{3}|J\d{2}|R\d{3}|V\d{2}|框架\s*\d+|要求\s*\d+|核对\s*\d+|系统S\d+', src))
    return {re.sub(r'\s+', '', i) for i in ids} or {'__无__'}


def frozen_pool():
    """考核池：规则.json 的“考核池”清单，只许在末尾追加（补回归样例不会改变已有审查分到的考核）。"""
    names = rules().get('考核池', [])
    out = []
    for n in names:
        c = REGRESS_DIR / n
        if c.is_file():
            h, b = parse_draft(c.read_text(encoding='utf-8'))
            out.append((n, b.strip(), h.get('来源', '')))
    return out


def canaries(digest, n=None):
    """按草稿哈希从考核池前 n 段里选两段（n 取审查包生成时的池长度，写进审查记录）。"""
    pool = frozen_pool()
    n = len(pool) if n is None else min(int(n), len(pool))
    pool = pool[:n]
    if len(pool) < 2:
        return []
    i = int(digest[:8], 16) % len(pool)
    j = (i + 1 + int(digest[8:16], 16) % (len(pool) - 1)) % len(pool)
    return [('K1', pool[i]), ('K2', pool[j])]


def q_sources(rl):
    """审查项 → 它负责的写明条目编号（来自对照表），给审查者对着原文审。"""
    out = {}
    for key, v in rl.get('对照', {}).items():
        for q in v.get('检查', []):
            if q.startswith('Q'):
                out.setdefault(q, []).append(key)
    return out


def review_files(path):
    p = Path(path)
    return sorted(p.parent.glob(p.name + '.审查*.json'))


def check_reviews(path, raw, header, body, secs, typ, ctx, simulate):
    out = []
    digest = sha256(raw.encode('utf-8'))
    files = review_files(path)
    need_n = 2 if ctx.get('package') else 1
    valid = []
    for f in files:
        rv = load_json(f, {})
        errs = validate_review(rv, digest, body, header, secs, typ, ctx)
        if errs:
            out.extend((c, f'{f.name}：{e}') for c, e in errs[:8])
        else:
            valid.append(rv)
    names = {v.get('审查者', '') for v in valid}
    if len(valid) < need_n or len(names) < need_n:
        out.append(('闸S24', f'需要 {need_n} 份与当前草稿一致的独立审查（不同审查者），现有效 {len(valid)} 份；'
                           f'先运行 审查包 生成清单交给审查者'))
    return out


def anchor_fp(name, window):
    return hashlib.sha256(('考核锚点|' + name + '|' + window).encode()).hexdigest()[:16]


def anchor_windows(name, text):
    """text 里能命中该考核段锚点指纹的8字片段。"""
    fps = set(rules().get('考核锚点指纹', {}).get(name, []))
    flat = re.sub(r'[\s$]', '', text)
    lens = {int(x.split(':', 1)[0]) for x in fps}
    return [flat[i:i + n] for n in sorted(lens) for i in range(max(0, len(flat) - n + 1))
            if f'{n}:' + anchor_fp(name, flat[i:i + n]) in fps]


def review_identity_problems(rv, digest):
    """审查记录的身份与考核（发送时和保存重放时共用）。"""
    errs = []
    who = rv.get('审查者', '')
    author = rv.get('写稿人', '')
    if '作者' in who or '自审' in who:
        errs.append(('闸S24', '写稿人自审不算独立审查（两边一律不许自审）'))
    if not author.strip():
        errs.append(('闸S24', '审查记录要写明写稿人'))
    elif norm(author) == norm(who):
        errs.append(('闸S24', '审查者和写稿人是同一个，不算独立审查'))
    if who.strip() and not re.search(r'子代理|独立会话|另一端|独立审查', who):
        errs.append(('闸S24', '审查者要写明独立方式（子代理、独立会话或另一端），例如“丙（Claude子代理，sonnet）”'))
    # 考核：两段以前真实出过的错，审查者必须都判“不过”并说出错在哪
    ans = rv.get('考核', {})
    try:
        npool = int(rv.get('考核池长度') or 0)
    except ValueError:
        npool = 0
    if npool < 20:
        errs.append(('闸S24', '审查记录要照审查包写“考核池长度”（不少于20）'))
        npool = None
    for kid, (cname, _, src) in canaries(digest, npool):
        a = ans.get(kid) or {}
        said = a.get('说明', '') + ' ' + a.get('违反', '')
        cited = set(re.findall(r'T\d{3}|J\d{2}|R\d{3}|V\d{2}|框架\d+|要求\d+|核对\d+|系统S\d+|D1F-[^\s、，,；;。（）()]{1,12}', re.sub(r'\s+', '', said)))
        if src == '好样例':
            if a.get('结论') != '过':
                errs.append(('闸S24', f'考核 {kid} 没答对：要判出它过不过；本份审查作废'))
            continue
        acc = canary_accept(cname, src)
        hit = {c_ for c_ in cited if c_ in acc}
        if not hit:   # 条文没有编号时（如讲课框架“排版”节），可以引条文原话（连续8个字以上）代替编号
            ns, wi = norm(said), written_items()
            for k_ in acc:
                tx = norm(re.sub(r'[*#|]', '', wi.get(k_, '')))
                if any(tx[i:i + 8] in ns for i in range(0, max(0, len(tx) - 7))):
                    hit.add(k_)
                    break
        # 要指出错处原文（考核锚点）：背一串常用编号、不读这段的，指不出来（审计三）
        # 锚点只存指纹（审计四：明文锚点放在规则.json里，不读考核段也能抄出错处）
        pointed = not rules().get('考核锚点指纹', {}).get(cname) or bool(anchor_windows(cname, said))
        if a.get('结论') != '不过' or not hit or not pointed or len(cited) > 8:
            errs.append(('闸S24', f'考核 {kid} 没答对：要判出它过不过；不过的要引出错处原文、写出违反的条文编号（框架、要求、T、J、核对等，最多8个）；本份审查作废'))
    return errs


def validate_review(rv, digest, body, header, secs, typ, ctx):
    errs = []
    if rv.get('草稿哈希') != digest:
        return [('闸S24', '审查对应的不是当前草稿（草稿改过就要重审）')]
    who = rv.get('审查者', '')
    if not who.strip():
        errs.append(('闸S24', '缺审查者'))
    errs += review_identity_problems(rv, digest)
    nbody = norm(body)
    items = review_items(typ, secs, ctx)
    got = rv.get('逐项', {})
    for q in items:
        a = got.get(q['编号'])
        if not a:
            errs.append(('闸S24', f'漏审 {q["编号"]}：{q["问题"][:24]}'))
            continue
        verdict = a.get('结论')
        if verdict not in ('过', '不过', '不适用'):
            errs.append(('闸S24', f'{q["编号"]} 结论只能写过/不过/不适用'))
        elif verdict == '不过':
            errs.append(('闸S24', f'{q["编号"]} 审查不过：{a.get("说明", "")[:60]}'))
        elif verdict == '过' and q.get('需引用'):
            quote = a.get('引用', '')
            if len(norm(re.sub(r'[【】#]', '', quote))) < 8 or re.fullmatch(r'\s*[【#].*', quote.strip()) or norm(quote) not in nbody:
                errs.append(('闸S24', f'{q["编号"]} 判“过”要引用草稿原文作证据（引用必须能在正文里找到）'))
        elif verdict == '不适用' and not q.get('可不适用'):
            errs.append(('闸S24', f'{q["编号"]} 对这类消息必答，不能判“不适用”（审计：全判不适用可走过场）'))
        elif verdict == '不适用' and len(norm(a.get('说明', ''))) < 8:
            errs.append(('闸S24', f'{q["编号"]} 判“不适用”要写出本条消息里为什么没有这种情形'))
    pts = checkpoints(body, header, secs, ctx)
    got_pts = rv.get('逐处', {})
    for pid, content in pts:
        a = got_pts.get(pid)
        if not a:
            errs.append(('闸S25', f'漏审 {pid}：{content[:30]}'))
            continue
        if a.get('结论') == '不过':
            errs.append(('闸S25', f'{pid} 审查不过：{a.get("说明", "")[:60]}'))
        elif a.get('结论') != '过':
            errs.append(('闸S25', f'{pid} 结论只能写过/不过'))
        else:
            why = a.get('依据', '')
            bad = evidence_problem(pid, why, body) or ('' if pid.startswith('术语-') else anchor_problem(content, why))
            if bad:
                errs.append(('闸S25', f'{pid} 依据不合格：{bad}'))
    # 走过场核对（2026-11-20 实测漏网：所有逐处共用一句通用依据、所有逐项引同一句也能过）
    rest = []
    for pid, content in pts:
        v = got_pts.get(pid) or {}
        if v.get('结论') != '过':
            continue
        w = norm(re.sub(r'[“「][^”」]*[”」]', '', v.get('依据', '')))
        for piece in (norm(content), norm(content)[:40], norm(pid)):
            w = w.replace(piece, '')
        w = re.sub(r'[0-9０-９]+', '', w)
        if len(w) < 6:
            errs.append(('闸S25', f'{pid} 依据只抄了原文，没写条件、出处或复算'))
        if not pid.startswith('术语-'):   # 术语各是各的词，“第2天已讲”这类依据相同属正常
            rest.append(w)
    dup = {w for w in rest if w and rest.count(w) > 2}
    if dup:
        errs.append(('闸S25', f'逐处依据有 {len(dup)} 种在去掉引用原文后完全相同、套用到三处以上：每一处都要写这一处自己的条件、出处或复算'))
    quotes = [norm(v.get('引用', '')) for v in got.values() if v.get('结论') == '过' and v.get('引用')]
    if len(quotes) >= 3 and max(quotes.count(x) for x in quotes) * 2 > len(quotes):
        errs.append(('闸S24', '逐项判“过”的引用一半以上是同一句：每一项要引能证明这一项的原文'))
    if rv.get('发现的问题'):
        errs.append(('闸S24', '审查记录列有未解决的问题：' + '；'.join(str(x) for x in rv['发现的问题'])[:80]))
    return errs


def anchor_problem(content, why):
    """依据要落在这一处本身：含这一处原文里的数、字母式或连续三个汉字之一。"""
    c, w = norm(content), norm(why)
    nums = set(re.findall(r'\d+(?:\.\d+)?', c)) - {'1', '2', '3'}
    if any(n in w for n in nums):
        return ''
    if any(tok in w for tok in re.findall(r'[A-Za-z\\]{2,}', c)):
        return ''
    cjk = re.sub(r'[^\u4e00-\u9fff]', '', c)
    if cjk and len(cjk) <= 6 and cjk in w:   # 术语这类短的一处，写出这个词本身即可
        return ''
    if any(cjk[i:i + 3] in w for i in range(len(cjk) - 2)):
        return ''
    return '没有落到这一处本身：要写出这一处原文里的具体内容（式子、数或原词）再说依据'


GENERIC = re.compile(r'^(已核|已审|已检查|已复核|已逐处核对|没问题|无问题|正确|无误|对|通过|过|符合|符合要求|见上|同上|如上)[。.！!]*$')


def evidence_problem(pid, why, body):
    """逐处依据必须写具体内容，不能走过场。"""
    w = why.strip()
    if len(norm(w)) < 6 or GENERIC.match(w):
        return '只写了笼统的话，要写具体条件、出处或复算结果'
    kind = pid.split('-')[0]
    if kind in ('算式', '步骤') and not re.search(r'\d|=|＝', w):
        return '要写出复算的式子或结果'
    if kind == '所以' and not re.search(r'条件|因为|由|前提|依据|复算|\d\s*[=＝×−\-+]', w):
        return '要写出这个结论依赖的条件，或写出复算'
    if kind == '术语' and not (re.search(r'第\s*\d+\s*天|本段|本条|开场|定义|已讲|讲过|学过|复习', w)
                               or any(len(norm(q)) >= 6 and norm(q) in norm(body)
                                      for q in re.findall(r'[“「]([^”」]+)[”」]', w))):
        return '要写出这个词在第几天讲过，或引出本条里定义、复习它的原句'
    if kind == '图' and not re.search(r'图', w):
        return '要写出图里实际看到的内容'
    if kind == '接手' and not re.search(r'第\s*\d+\s*步|示范|例', w):
        return '要写出本段哪一步示范过同类动作'
    if kind == '小总结' and not re.search(r'本段|示范|例|第\s*\d+\s*步', w):
        return '要写出这条对应本段哪里讲过'
    return ''


def review_packet(paths, ctx):
    out = ['# 审查包（交给不是写稿人的审查者；审查者读完写回 JSON，闸门逐项、逐处核对）', '',
           '审查标准（GPT、Claude 两边相同）：系统里当时生效的全部规则、要求和已写明的问题。'
           '每条课堂消息都要完整遵守，包括讲法、顺序、数学正确性、配图、题目保护和真实进度；'
           '程序能判的已由闸门判过，其余由你逐项、逐处判。写稿人自审不算。',
           '',
           '审查者要做的：',
           '1. 读下列文件原文：进度/讲课框架.md（全文）、系统原件/方案/课堂执行/课堂发送前核对.md、'
           '系统原件/学习记录/教师问题与整改表.md 的 J 表、发送闸门/术语.json（已讲清单），'
           '以及每份草稿头部列出的讲稿/日稿出处。图片用读图工具实看。',
           '2. 对每份草稿，逐项回答“逐项”里的每一个问题，逐处核对“逐处”里的每一处，不许跳过。',
           '3. 判“过”时，“引用”写草稿原文里能证明这一项的那句（必须能在正文找到；不能各项都引同一句）；'
           '“逐处”的“依据”先写出这一处原文里的具体内容（式子、数或原词），再写条件、出处或你复算的结果，每一处各写各的，不能套用同一句。',
           '   各类逐处的依据要点：所以——这个结论依赖的条件或复算；算式、步骤——复算的式子和结果；术语——第几天讲过，或引出本条里定义、复习它的原句；'
           '图——图里实际看到的内容；接手——本段哪一步示范过同类动作；小总结——对应本段哪里讲过。',
           '4. 发现任何问题判“不过”并写“说明”（问题在哪、改成什么）。宁可判不过，不许放过。',
           '5. 每个审查问题下面列着它对应的系统条文编号和原文开头，对着条文原文审；条文全文在 进度/讲课框架.md、'
           '系统原件/学习记录/教学问题与改进记录.md（T）、教师问题与整改表.md（J）、系统原件/方案/课堂执行/课堂发送前核对.md。',
           '6. “考核”两段课堂消息片段，各判“过”或“不过”；不过的在“说明”里引出错处原文、写出违反的条文编号（框架N、要求N、T、J、核对N等，最多8个；条文没编号的引条文原话）；判错一段，整份审查作废。',
           '7. 把 JSON 写到草稿同目录：<草稿文件名>.审查-<审查者代号>.json，格式：',
           '   {"草稿哈希":"…","写稿人":"写这份草稿的一端和会话","审查者":"代号（端、模型）",'
           '"逐项":{"Q01":{"结论":"过","引用":"…"}},"逐处":{"所以-1":{"结论":"过","依据":"…"}},'
           '"考核池长度":N,"考核":{"K1":{"结论":"过或不过","说明":"错在哪，违反哪条（编号）"},"K2":{…}},"发现的问题":[]}', '']
    srcs = q_sources(ctx['rules'])
    witems = written_items()
    for p in paths:
        raw = Path(p).read_text(encoding='utf-8')
        header, body = parse_draft(raw)
        secs = sections(body)
        typ = header.get('类型', '')
        out.append(f'## 草稿 {p}')
        out.append(f'草稿哈希：{sha256(raw.encode("utf-8"))}')
        out.append('教师头：' + json.dumps(header, ensure_ascii=False))
        out.append('学生将看到的正文：')
        out.append('<<<\n' + body.strip() + '\n>>>')
        out.append('逐项（每项都要答）：')
        ctx['_body'] = body
        for q in review_items(typ, secs, ctx):
            out.append(f'- {q["编号"]}：{q["问题"]}' + ('（判过须引用原文）' if q.get('需引用') else ''))
            for key in srcs.get(q['编号'], []):
                txt = re.sub(r'\s+', ' ', witems.get(key, '')).strip()
                if txt:
                    out.append(f'    · 条文 {key}：{txt[:90]}' + ('…' if len(txt) > 90 else ''))
        out.append('逐处（每处都要核）：')
        for pid, content in checkpoints(body, header, secs, ctx):
            out.append(f'- {pid}：{content}')
        out.append(f'考核（考核池长度 {len(frozen_pool())}，写进审查记录的“考核池长度”；各判过或不过，不过的写出错在哪和违反的条文编号，最多8个）：')
        for kid, (_, kb, _) in canaries(sha256(raw.encode('utf-8'))):
            out.append(f'- {kid}：\n<<<\n{kb}\n>>>')
        out.append('')
    return '\n'.join(out)


# ---------------------------------------------------------------- 上下文与状态推进

def build_ctx(state, header=None, package=False):
    rl, tl = rules(), terms()
    taught, aliases, need = {}, {}, {}
    for t in tl['术语']:
        aliases[t['词']] = t.get('同义', [])
        need[t['词']] = t.get('需复习', False)
        if t.get('已讲'):
            taught[t['词']] = set(t['已讲'])
    for w in state.get('情景已讲', []):
        taught.setdefault(w, set()).add(state.get('天', 0) - 1 or 1)
    ctx = {'rules': rl, 'terms': tl, 'taught': taught, 'aliases': aliases, 'need_recap': need,
           'problems': problem_index(), 'state': state, 'package': package,
           'methods': main_methods()}
    day = state.get('天')
    if day and not state.get('不取日表'):
        ctx['events'] = day_events(day)
    else:
        ctx['events'] = state.get('情景日表', [])
    if header:
        event = header.get('事件', '')
        ev = next((e for e in ctx['events'] if e['id'] == event), None)
        if ev and ev['kind'] == 'retest':
            clean = SYS / f'资料/教学备课母本/N1训练与补救/复验净题/{event}.md'
            if clean.exists():
                ctx['clean_text'] = clean.read_text(encoding='utf-8-sig')
        pids = split_items(header.get('原题', []))
        ctx['protected_event'] = any(ctx['problems'].get(re.sub(r'-(WHOLE|P\d+)$', '', p), {}).get('protected')
                                     for p in pids)
        if header.get('类型') == '净题' and pids and not (ev and ev['kind'] == 'retest'):
            ctx['n1_result'] = n1_check(header, body_of(header))
        if header.get('_下一段期望'):
            ctx['next_label'] = header['_下一段期望']
    return ctx


def body_of(header):
    return header.get('_body', '')


def n1_check(header, body):
    """独立题净题按 N1 发送负载核验（现有 studentPayload 协议）。"""
    try:
        sys.path.insert(0, str(SYS / '方案/课堂执行'))
        import importlib.util
        spec = importlib.util.spec_from_file_location('n1check', SYS / '方案/课堂执行/N1发送负载核验.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        ids = [re.sub(r'-(WHOLE|P\d+)$', '', p) for p in split_items(header.get('原题', []))]
        payload = {'phase': 'independent', 'questionIds': ids, 'text': body, 'attachments': []}
        return mod.inspect(payload)
    except Exception as exc:  # noqa: BLE001
        return {'pass': False, 'errors': [f'N1核验无法运行：{exc}']}


def advance(state, header, body):
    typ = header.get('类型')
    event = header.get('事件', '')
    seg = int(header.get('段', '1') or 1)
    secs = sections(body)
    if typ in ('开场', '讲解', '净题', '重讲'):
        state['位置'] = {'事件': event, '段': seg}
        state['阶段'] = '待提交' if (has_section(secs, '接手') or typ == '净题') else '段完'
    elif typ == '核答':
        if header.get('下一步') == '等重做':
            state['阶段'] = '待重做'
        elif header.get('下一步') == '接规范答卷':
            state['阶段'] = '已交待核'
        else:
            stages = t3_stages().get(event)
            if stages and 0 < seg <= len(stages) and stages[seg - 1].get('continuationRequired') \
                    and header.get('续讲') != '已讲':
                state['阶段'] = '待续讲'
            else:
                state['阶段'] = '段完'
    if typ == '讲解' and header.get('续讲') == '是':
        state['阶段'] = '待提交' if has_section(secs, '接手') else '段完'
    if header.get('本事件完') == '是' or typ == '开场':
        state.setdefault('事件已完成', {})[event] = True
    for main, al in new_terms(header):
        if main not in state.setdefault('本次已讲', []):
            state['本次已讲'].append(main)
    txt = plain_text(body)
    found = detect_terms(txt, terms()['术语'])
    for main in found:
        recapped = any(re.search(r'第\s*[一二三四五六七八九十\d]+\s*天', x) and main in x for x in sentences(txt))
        if recapped and main not in state.setdefault('已复习', []):
            state['已复习'].append(main)
    if typ == '收口' or any(w in plain_text(body) for w in rules()['收口建议词']):
        state['收口建议次数'] = state.get('收口建议次数', 0) + (1 if typ != '收口' else 0)


def gate_one(path, state, package=False, simulate=False, expect_next=None):
    raw = Path(path).read_text(encoding='utf-8')
    header, body = parse_draft(raw)
    header['_body'] = body
    if expect_next:
        header['_下一段期望'] = expect_next
    ctx = build_ctx(state, header, package=package)
    res = run_checks(path, header, body, raw, state, ctx, simulate=simulate)
    header.pop('_body', None)
    header.pop('_下一段期望', None)
    return res, header, body, raw, ctx


def delivery_plan(body):
    """按图片位置切成“文字→图→文字”，图在说“看图”的地方出现。"""
    parts, pos = [], 0
    for m in IMG_RE.finditer(body):
        t = body[pos:m.start()].strip()
        if t:
            parts.append(('文字', t))
        parts.append(('图', m.group(2)))
        pos = m.end()
    t = body[pos:].strip()
    if t:
        parts.append(('文字', t))
    return parts


def print_result(path, res):
    if res.ok:
        print(f'通过：{path}')
    else:
        print(f'不通过：{path}（{len(res.errors)} 处），改好重新过闸，不能发送：')
        for code, msg in res.errors:
            print(f'  [{code}] {msg}')


def snapshot(state):
    """放行前的课堂状态（保存时据此重放整条检查，防伪造放行）。"""
    return {k: copy.deepcopy(v) for k, v in state.items() if k not in ('放行', '归档放行')}


def log_release(state, path, header, raw, source, pre=None, package=False):
    entry = {'序号': len(state.get('归档放行', [])) + len(state.setdefault('放行', [])) + 1, '时间': now(), '文件': relpath(path),
             '哈希': sha256(raw.encode('utf-8')), '类型': header.get('类型'), '事件': header.get('事件'),
             '段': header.get('段'), '来源': source, '规则版本': rules_version(state.get('新要求')),
             '学生原答': header.get('学生原答'), '学生提问': header.get('学生提问'), '学生原话': header.get('学生原话'),
             '新讲': header.get('新讲'), '挪动': header.get('挪动'), '预写': header.get('预写') == '是',
             '审查': [load_json(f, {}).get('审查者') or f.name for f in review_files(path)],
             '前态': pre, '包': package}
    state['放行'].append(entry)


def relpath(p):
    rp = Path(p).resolve()
    try:
        return str(rp.relative_to(ROOT.resolve()))
    except ValueError:
        return str(p)


def save_session(state):
    save_json(session_path(state['天']), state)
    save_json(SESSION_DIR / '当前.json', {'天': state['天']})


# ---------------------------------------------------------------- 命令

def cmd_open(args):
    day = int(args.天)
    if '开始' not in args.原话:
        raise SystemExit('用户原话里没有“开始”。没说开始不开讲（讲课框架第21条，T037）。')
    print('先跑自检：')
    ok = selftest(quiet=True)
    if not ok:
        raise SystemExit('闸门自检未通过，不能开讲；先修闸门。')
    task = system_task()
    saved_day = int(task.get('contentDay') or 0)
    state = load_session(day)
    if state and args.重开 and not re.search(r'重讲|重新|从头|再讲|没学过', args.原话):
        raise SystemExit('--重开 只用于用户要求从头重讲：原话里要有“重讲、重新、从头”之类的说法。')
    archived = (state.get('归档放行', []) + state.get('放行', [])) if state else []
    if state and not args.重开:
        state['已开课'] = True
        state.setdefault('开课记录', []).append({'时间': now(), '原话': args.原话})
        save_session(state)
        print(f'续上第{day}天会话：当前位置 {state.get("位置")}，阶段 {state.get("阶段")}。')
    else:
        state = {'天': day, '已开课': True, '开课记录': [{'时间': now(), '原话': args.原话}],
                 '恢复事件': task.get('currentEventId') if saved_day == day else day_events(day)[0]['id'],
                 '位置': None, '阶段': None, '本次已讲': [], '已复习': [], '新要求': [], '放行': [],
                 '收口建议次数': 0, '事件已完成': {}, '归档放行': archived}
        save_session(state)
        print(f'第{day}天会话已建立。恢复位置：{state["恢复事件"]}。' + (f'（此前 {len(archived)} 条放行已归档保留，编号续接）' if archived else ''))
    if saved_day and saved_day != day:
        print(f'注意：系统保存的待续是第{saved_day}天（{task.get("currentEventId")}），用户说第{day}天。'
              f'先用一句话告诉用户待续日和未完项，再按用户指定的第{day}天教（用“事务”类型过闸后发）。')
    other = {'Claude': 'GPT', 'GPT': 'Claude'}
    pend = {}
    for k, e in rules().get('对照', {}).items():
        for side in other:
            if f'待{side}复核' in str(e.get('确认', '')):
                pend[side] = pend.get(side, 0) + 1
    for side, n in pend.items():   # 审计二第8条：对照一端确认，另一端要复核；开课时提示，不挡课
        print(f'提示：对照表有 {n} 条由{other[side]}确认、待{side}复核（发送闸门/对照表.md）；{side}端空闲时复核后用  确认对照  改确认人。')
    pkg = PREP_DIR / f'第{day:02d}天' / '封存.json'
    if pkg.exists():
        print(f'有课前封存成品：{pkg.relative_to(ROOT)}。上课用  发送闸门.py 取  逐条取用。')
        bad = []
        for it in load_json(pkg, {}).get('成品', []):   # 规则或考核变了，旧审查可能已失效：开课时就说清
            f = pkg.parent / it['文件']
            if not f.is_file() or sha256(f.read_text(encoding='utf-8').encode('utf-8')) != it['哈希']:
                bad.append(f'{it["文件"]}（封存后被改过）')
                continue
            dg = it['哈希']
            okn = sum(1 for rf in review_files(f) if load_json(rf, {}).get('草稿哈希') == dg
                      and not review_identity_problems(load_json(rf, {}), dg))
            h, b = parse_draft(f.read_text(encoding='utf-8'))
            if h.get('类型') not in ('净题', '事务') and okn < 2:
                bad.append(f'{it["文件"]}（有效审查 {okn} 份，要 2 份）')
        if bad:
            print('封存成品需重审，重审前这些条目  取  不出来，要么重审，要么当场写：' + '；'.join(bad))
    else:
        print('没有课前封存成品：每条消息当场写草稿、过闸、需审的先审，再原样发送。')


def cmd_check(args, register=True):
    state = current_session()
    if state is None:
        state = {'天': 0}
        if register:
            for p_ in args.草稿:
                h_, _ = parse_draft(Path(p_).read_text(encoding='utf-8'))
                if h_.get('类型') != '事务':
                    raise SystemExit('还没开课：用户说“开始”后先运行 开课。开课前只能发“事务”（如接手报告），且不编号。')
            register = False
    all_ok = True
    if register:   # 草稿留在仓库里随日结保存，对账时核得到原文
        home = f'发送闸门/会话/草稿/第{state["天"]:02d}天/'
        for p_ in args.草稿:
            if relpath(p_).startswith('发送闸门/备课/'):
                raise SystemExit('课前封存成品只能用  取  发（要两份审查并封存）；当场写的草稿放在 ' + home)
            if not relpath(p_).startswith(home):
                raise SystemExit(f'正式发送的草稿要放在 {home} 下（随日结保存，供对账），现在是 {p_}')
    for p in args.草稿:
        pre = snapshot(state)
        res, header, body, raw, ctx = gate_one(p, state)
        print_result(p, res)
        if not res.ok:
            all_ok = False
            continue
        if not register and res.ok and state.get('天') == 0:
            print_delivery(body)
            continue
        if register:
            advance(state, header, body)
            log_release(state, p, header, raw, '当场', pre)
            save_session(state)
            print_delivery(body, state)
    if not all_ok:
        raise SystemExit(1)


def marker(state):
    """过闸标记：独占最后一行，当天编号连续。没有标记、跳号或重号＝没过闸。"""
    return f'✅ 第{state["天"]}天·第{len(state.get("归档放行", [])) + len(state.get("放行", []))}条'


def print_delivery(body, state=None):
    print('—— 原样发送（不增不减，不改一个字；最后一行标记也要发）——')
    parts = delivery_plan(body)
    if state is not None:
        mk = marker(state)
        if parts and parts[-1][0] == '文字':
            parts[-1] = ('文字', parts[-1][1] + '\n\n' + mk)
        else:
            parts.append(('文字', mk))
    for kind, content in parts:
        if kind == '图':
            print(f'〔发图〕{content}')
        else:
            print(content)
            print('〔以上一段文字〕')
    print('—— 发送结束 ——')


def cmd_packet(args):
    state = current_session() or {'天': 0}
    ctx = build_ctx(state, package=args.封存)
    print(review_packet(args.草稿, ctx))


def package_files(day_dir):
    return sorted(p for p in Path(day_dir).glob('[0-9][0-9]*.md'))


def cmd_seal(args):
    name = args.天
    day = int(re.sub(r'\D', '', name))
    d = PREP_DIR / f'第{day:02d}天'
    files = package_files(d)
    if not files:
        raise SystemExit(f'{d} 里没有成品草稿')
    task = system_task()
    state = {'天': day, '已开课': True, '恢复事件': args.恢复 or task.get('currentEventId'), '位置': None,
             '阶段': None, '本次已讲': [], '已复习': [], '新要求': [], '放行': [], '收口建议次数': 0, '事件已完成': {}}
    sealed, bad = [], 0
    labels = []
    for f in files:
        h, _ = parse_draft(f.read_text(encoding='utf-8'))
        labels.append(h.get('段名', ''))
    for i, f in enumerate(files):
        expect = next((labels[j] for j in range(i + 1, len(files)) if labels[j]), None)
        res, header, body, raw, ctx = gate_one(f, state, package=True, simulate=True, expect_next=expect)
        print_result(f.relative_to(ROOT), res)
        if not res.ok:
            bad += 1
            if header.get('类型') == '核答':
                pass
        advance(state, header, body)
        sealed.append({'文件': f.name, '哈希': sha256(raw.encode('utf-8')), '类型': header.get('类型'),
                       '事件': header.get('事件'), '段': header.get('段'), '段名': header.get('段名'),
                       '审查': [x.name for x in review_files(f)], '通过': res.ok})
    out = {'天': day, '封存时间': now(), '规则版本': rules_version(), '成品': sealed,
           '全部通过': bad == 0}
    save_json(d / '封存.json', out)
    print(f'共 {len(files)} 条，未通过 {bad} 条。' + ('已全部封存。' if bad == 0 else '未通过的不能上课取用，先改好重审再封存。'))
    if bad:
        raise SystemExit(1)


def cmd_take(args):
    state = current_session()
    if not state:
        raise SystemExit('还没开课')
    day = state['天']
    d = PREP_DIR / f'第{day:02d}天'
    seal = load_json(d / '封存.json')
    if not seal:
        raise SystemExit('当天没有封存成品，当场写草稿过闸')
    sent = {e['文件'] for e in state.get('放行', [])}
    if args.文件:
        target = d / args.文件 if not Path(args.文件).is_absolute() else Path(args.文件)
    else:
        target = None
        for item in seal['成品']:
            if relpath(d / item['文件']) not in sent:
                target = d / item['文件']
                break
        if not target:
            raise SystemExit('封存成品已全部发完')
    item = next((x for x in seal['成品'] if x['文件'] == target.name), None)
    if not item or not item['通过']:
        raise SystemExit(f'{target.name} 不在封存清单里或封存时未通过，不能取用')
    raw = target.read_text(encoding='utf-8')
    if sha256(raw.encode('utf-8')) != item['哈希']:
        raise SystemExit(f'{target.name} 封存后被改过，要重新过闸、重审、重封存')
    pre = snapshot(state)
    res, header, body, raw, ctx = gate_one(target, state, package=True)
    print_result(target.relative_to(ROOT), res)
    if not res.ok:
        print('（规则或进度已变化，这条成品要按新规则改好重审后才能发；改不及就当场写草稿过闸。）')
        raise SystemExit(1)
    advance(state, header, body)
    log_release(state, target, header, raw, '封存', pre, True)
    save_session(state)
    print_delivery(body, state)


def cmd_require(args):
    state = current_session()
    if not state:
        raise SystemExit('还没开课')
    req = {'时间': now(), '原话': args.原话, '禁用': args.禁用 or [], '必含': args.必含 or []}
    state.setdefault('新要求', []).append(req)
    save_session(state)
    print(f'已登记课中新要求（立即生效，下一条起检查与审查都带上它）：{args.原话}')
    print('日结时写入讲课框架“用户要求”表与规则.json 对照表，并补回归样例。')


def cmd_status(args):
    state = current_session()
    if not state:
        print('无当前会话')
        return
    print(json.dumps({k: state.get(k) for k in ('天', '恢复事件', '位置', '阶段', '本次已讲', '收口建议次数')},
                     ensure_ascii=False, indent=1))
    print(f'已放行 {len(state.get("放行", []))} 条；课中新要求 {len(state.get("新要求", []))} 条')


def cmd_report(args):
    state = current_session()
    if not state:
        print('无当前会话')
        return
    print(f'# 第{state["天"]}天放行记录（日结写学习事件记录用；未经过闸门的消息不在此表，发现就登记教师问题）')
    for e in state.get('放行', []):
        extra = '；'.join(f'{k}：{e[k]}' for k in ('学生原答', '学生提问', '学生原话', '挪动') if e.get(k))
        print(f'{e["序号"]:>3}. {e["时间"][11:16]} {e["类型"]} {e["事件"]} 第{e["段"]}段 '
              f'〔{e["来源"]}，审查{len(e["审查"])}份：{"、".join(str(x) for x in e["审查"]) or "无"}〕' + (f' {extra}' if extra else ''))
    for r in state.get('新要求', []):
        print(f'课中新要求：{r["时间"][11:16]} {r["原话"]}')


# ---------------------------------------------------------------- 写明条目扫描（指纹）

def _blocks_by_id(text, pattern):
    """按编号收集条目原文：同一编号多处出现（标题、表格行、复发补记）合并。"""
    out = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(pattern, line)
        if not m:
            continue
        key = m.group(1)
        if line.lstrip().startswith('#'):
            body = [line]
            for nxt in lines[i + 1:]:
                if nxt.startswith('#'):
                    break
                body.append(nxt)
            out.setdefault(key, []).append('\n'.join(body))
        else:
            out.setdefault(key, []).append(line)
    return {k: '\n'.join(v) for k, v in out.items()}


def written_items():
    """系统里写明的规则、要求和问题，逐条返回 {编号: 原文}。新增、改动都会被自检发现。"""
    items = {}
    fw = (ROOT / '进度/讲课框架.md').read_text(encoding='utf-8')
    for m in re.finditer(r'^(\d{1,2})\.\s*\*\*.*?(?=^\d{1,2}\.\s|^#|^\s*$|\Z)', fw, flags=re.M | re.S):
        items[f'框架{m.group(1)}'] = m.group(0)   # 含续行（审计：只截首行，续行改了查不到）
    for m in re.finditer(r'^(\d{2})\.\s.*$', fw, flags=re.M):
        if int(m.group(1)) >= 36:
            items[f'框架{m.group(1)}'] = m.group(0)
    sec = re.search(r'## 用户第2天提出的要求.*?(?=\n## |\Z)', fw, flags=re.S)
    if sec:
        for m in re.finditer(r'^\|\s*(\d{1,2})\s*\|.*$', sec.group(0), flags=re.M):
            items[f'要求{m.group(1)}'] = m.group(0)
    for m in re.finditer(r'^\|\s*V(\d\d)\b.*$', fw, flags=re.M):
        items[f'V{m.group(1)}'] = m.group(0)
    probs = (SYS / '学习记录/教学问题与改进记录.md').read_text(encoding='utf-8')
    for k, v in _blocks_by_id(probs, r'^(?:#{2,3}\s*[^\n]*?|\|\s*)(T\d{3})(?![0-9])').items():
        items[k] = v
    jt = (SYS / '学习记录/教师问题与整改表.md').read_text(encoding='utf-8')
    for m in re.finditer(r'^\|\s*(J\d\d)\s.*$', jt, flags=re.M):
        items[m.group(1)] = items.get(m.group(1), '') + m.group(0)
    st = (SYS / '方案/系统维护/系统问题与整改表.md').read_text(encoding='utf-8')
    for m in re.finditer(r'^\|\s*(S\d\d)\b.*$', st, flags=re.M):
        k = '系统' + m.group(1)
        items[k] = items.get(k, '') + m.group(0)
    ck = (SYS / '方案/课堂执行/课堂发送前核对.md').read_text(encoding='utf-8')
    for m in re.finditer(r'^(\d{1,2})\.\s*\*\*.*?(?=^\d{1,2}\.\s|^#|^\s*$|\Z)', ck, flags=re.M | re.S):
        items[f'核对{m.group(1)}'] = m.group(0)
    for name in ('合法异解检查', '意图与认可检查'):
        m = re.search(r'^' + name + r'：.*$', ck, flags=re.M)
        if m:
            items[name] = m.group(0)
    rule = (SYS / '方案/教学规则.md').read_text(encoding='utf-8')
    d1f = re.search(r'## D1F｜手机Claude端执行约定.*?(?=\n## )', rule, flags=re.S)
    if d1f:
        for m in re.finditer(r'^- ([^：\n]{1,12})：.*$', d1f.group(0), flags=re.M):
            items[f'D1F-{m.group(1)}'] = m.group(0)
        for m in re.finditer(r'^  (\d)\. ([^：（\n]{1,10}).*$', d1f.group(0), flags=re.M):
            items[f'D1F-{m.group(1)}{m.group(2)}'] = m.group(0)
        for name in ('四种段落', '底线', '发送前自查六问', '总原则'):
            m = re.search(r'^\s+' + name + r'[：:].*$', d1f.group(0), flags=re.M)
            if m:
                items[f'D1F-{name}'] = m.group(0)
    # 正式规则 R001 起每一条（教学规则的 R 条目也是写明的规则）
    for m in re.finditer(r'^\*\*(R\d{3})｜.*?(?=^\*\*R\d{3}｜|^#|\Z)', rule, flags=re.S | re.M):
        items[m.group(1)] = m.group(0)
    for m in re.finditer(r'^#{2,3} (R\d{3})｜.*?(?=^#{1,3} |\Z)', rule, flags=re.S | re.M):   # 标题式写的 R072、R073
        items[m.group(1)] = m.group(0)
    q3 = re.search(r'## 快法三问.*?(?=\n## |\Z)', rule, flags=re.S)
    if q3:
        items['快法三问'] = q3.group(0)
    cl = (ROOT / 'CLAUDE.md').read_text(encoding='utf-8')
    for m in re.finditer(r'^\*\*([一二三四五])、([^*]+)\*\*.*$', cl, flags=re.M):
        items[f'日结{m.group(1)}'] = m.group(0)
    items.update(rule_sections())
    br = (ROOT / '开课简报.py').read_text(encoding='utf-8')
    dg = re.search(r'DIGEST = """\\\n(.*?)"""', br, flags=re.S)
    if dg:
        for m in re.finditer(r'^(\d{1,2})\. .*$', dg.group(1), flags=re.M):
            items[f'简报{m.group(1)}'] = m.group(0)
    return items


SECTION_SKIP = ('发送闸门/', '开课简报.py', '30天带学规划', '每日教学安排', '冲刺段方案', '主干方法/')


def rule_files():
    """现行规则文件：开课简报监控的规则清单（闸门自身、规划排程和方法材料除外），另加三方卡点逐项闭环表。"""
    spec = importlib.util.spec_from_file_location('开课简报_清单', ROOT / '开课简报.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    files = [f for f in mod.RULE_FILES if not any(s in f for s in SECTION_SKIP)]
    files.append('系统原件/学习记录/三方卡点逐项闭环表.md')
    return [f for f in dict.fromkeys(files) if (ROOT / f).is_file()]


def rule_sections():
    """节级指纹（审计：讲课框架等大段文字不在任何条目里，改了发现不了）：每个规则文件按“## ”分节，
    每节整体一条。节里任何一个字改了都要重新确认对照，新写进去的要求就不会漏挂检查。"""
    out = {}
    for rel in rule_files():
        txt = (ROOT / rel).read_text(encoding='utf-8').replace('\r\n', '\n')
        short = Path(rel).stem
        parts = re.split(r'^(## .*)$', txt, flags=re.M)
        if parts[0].strip():
            out[f'节·{short}·开头'] = parts[0]
        for i in range(1, len(parts), 2):
            title = re.sub(r'\s+', '', parts[i][3:])[:24]
            key = f'节·{short}·{title}'
            n = 2
            while key in out:
                key, n = f'节·{short}·{title}·{n}', n + 1
            out[key] = parts[i] + parts[i + 1]
    return out


def fingerprint(text):
    return sha256(re.sub(r'\s+', '', text).encode('utf-8'))[:12]


def cmd_anchor(args):
    """把一段回归样例加进考核池末尾（只许追加），并写它错处原文的指纹（明文不留在规则.json）。"""
    rl = rules()
    c = REGRESS_DIR / args.样例
    if not c.is_file():
        raise SystemExit(f'没有这个回归样例：{args.样例}')
    h, b = parse_draft(c.read_text(encoding='utf-8'))
    good = h.get('期望') == '过'
    flat = re.sub(r'[\s$]', '', b)
    if not good:
        if not args.错处:
            raise SystemExit('坏样例要写出错处原文（样例正文里连续8字以上）')
        for x in args.错处:
            if len(re.sub(r'[\s$]', '', x)) < 8 or re.sub(r'[\s$]', '', x) not in flat:
                raise SystemExit(f'错处原文要是样例正文里连续8字以上：{x}')
        fps = set(rl.setdefault('考核锚点指纹', {}).get(args.样例, []))
        for x in args.错处:
            x = re.sub(r'[\s$]', '', x)
            fps |= {'8:' + anchor_fp(args.样例, x[i:i + 8]) for i in range(len(x) - 7)}
        rl['考核锚点指纹'][args.样例] = sorted(fps)
    if args.样例 not in rl.setdefault('考核池', []):
        rl['考核池'].append(args.样例)
    save_json(RULES, rl)
    print(f'考核池 {len(rl["考核池"])} 段；{args.样例} 已{"作为好样例" if good else "写入错处指纹"}')


def cmd_confirm(args):
    """维护：新增或改动的条目配好检查后确认，把当前原文指纹写入对照表。"""
    rl = rules()
    items = written_items()
    codes = {c['编号'] for c in rl['机械检查']} | {q['编号'] for q in rl['审查项']}
    targets = list(items) if args.全部 else args.编号
    case_src = set()
    for c in REGRESS_DIR.glob('*.md'):
        h, _ = parse_draft(c.read_text(encoding='utf-8'))
        case_src |= set(split_items(h.get('来源', '')))
    errs = []
    if args.删除:
        gone = [k for k in targets if k in rl['对照'] and k not in items]
        for k in gone:
            del rl['对照'][k]
        save_json(RULES, rl)
        print(f'已从对照表删除 {len(gone)} 条源文件里已没有的条目：' + '、'.join(gone))
        return
    for k in targets:
        if k not in items:
            errs.append(f'{k} 不是系统里写明的条目')
            continue
        if k.startswith('节·') and not args.检查:   # 审计：节级重确认不能照单点，先看清改了什么
            short = k.split('·')[1]
            for rel in [f for f in rule_files() if Path(f).stem == short]:
                d = subprocess.run(['git', 'diff', '-U0', 'HEAD', '--', rel], cwd=ROOT, capture_output=True, text=True).stdout
                lines = [l for l in d.splitlines() if l.startswith(('+', '-')) and not l.startswith(('+++', '---'))]
                if lines:
                    print(f'{k} 所在文件相对上次提交的改动（确认前看清有没有新写进去的要求）：\n' + '\n'.join(lines[:20]))
        e = rl['对照'].setdefault(k, {'内容': re.sub(r'\s+', ' ', items[k])[:40]})
        if args.检查:
            e['检查'] = split_items(args.检查)
        if args.流程:
            e['流程'] = args.流程
        bad = [c for c in e.get('检查', []) if c not in codes]
        if bad:
            errs.append(f'{k} 引用了不存在的检查 {bad}')
        if not e.get('检查') and not e.get('流程') and not e.get('课前'):
            errs.append(f'{k} 没有落点（--检查 或 --流程）')
        if flow_only_problem(k, e):
            errs.append(flow_only_problem(k, e))
        mech = any(c.startswith('闸') for c in e.get('检查', []))
        if mech and re.match(r'^(T\d{3}|J\d\d|系统S\d\d)$', k) and not args.全部 and k not in case_src:
            errs.append(f'{k} 是已发生的问题且由程序拦截，先在 回归/ 补一条用当时原文做的坏样例（来源：{k}）')
        e['指纹'] = fingerprint(items[k])
        e['确认'] = f'{args.确认人} {now()}'
    if errs:
        raise SystemExit('未确认：\n' + '\n'.join(' - ' + x for x in errs))
    save_json(RULES, rl)
    print(f'已确认 {len(targets)} 条（指纹写入对照表）。改动规则文件的一端确认后，按惯例由另一端复核。')


def flow_only_problem(k, e):
    """审计第8条：已发生的问题（T、J、系统S）只挂“流程”等于没人拦；除非写明“非消息层：……”（不是发给学生的消息里的问题）。"""
    if re.match(r'^(T\d{3}|J\d\d|系统S\d\d)$', k) and not e.get('检查') and not str(e.get('流程', '')).startswith('非消息层'):
        return f'{k} 是已发生的问题，只挂了流程：消息里的问题要挂程序检查或审查项；确属非消息层的，流程写“非消息层：……”'
    return ''


def coverage_problems(rl):
    items = written_items()
    table = rl['对照']
    out = [flow_only_problem(k, e) for k, e in table.items() if flow_only_problem(k, e)]
    for k, text in items.items():
        e = table.get(k)
        if not e:
            out.append(f'新条目没有落点：{k}（{re.sub(chr(10), " ", text)[:30]}…）')
        elif e.get('指纹') != fingerprint(text):
            out.append(f'条目原文改了，检查要重新核对后确认：{k}（发送闸门.py 确认对照 {k}）')
    for k in table:
        if k not in items:   # 审计第16条：源文件里删掉的条目不能一直挂着
            out.append(f'对照表里的 {k} 在源文件里已经没有了：核实是删除还是改名后，用  确认对照 {k} --删除  清理')
    return out, len(items)


def cmd_table(args):
    """把对照表写成人看的逐条清单（发送闸门/对照表.md），供用户和另一端验收。"""
    rl = rules()
    names = {c['编号']: c['名称'] for c in rl['机械检查']}
    names.update({q['编号']: q['问题'] for q in rl['审查项']})
    items = written_items()
    groups = [('讲课框架', r'^框架'), ('用户要求', r'^要求'), ('已验证做法', r'^V\d'), ('教学问题T', r'^T\d'),
              ('教师问题J', r'^J\d'), ('系统问题S', r'^系统S'), ('课堂发送前核对', r'^(核对|合法|意图)'),
              ('手机端约定与快法', r'^(D1F|快法)'), ('日结与简报', r'^(日结|简报)'), ('教学规则R条目', r'^R\d{3}$')]
    grouped = {k for _, pat in groups for k in items if re.match(pat, k)}
    missing = [k for k in items if k not in grouped]
    if missing:   # 防止新来源的条目不进人看的表
        groups.append(('其他', '^(' + '|'.join(re.escape(k) for k in missing) + ')$'))
    out = ['# 写明条目逐条对照表（程序生成，勿手改）', '',
           f'生成：{now()}；共 {len(items)} 条。“程序拦”= 发出前程序判定，不合格发不出去；'
           '“审查”= 独立审查者逐项作答并引原文；“流程”= 开课、日结或维护环节的硬条件或规定动作。', '']
    cnt = {'程序拦': 0, '仅审查': 0, '仅流程': 0}
    for title, pat in groups:
        keys = [k for k in items if re.match(pat, k)]
        if not keys:
            continue
        out += [f'## {title}（{len(keys)}条）', '']
        for k in keys:
            e = rl['对照'].get(k, {})
            cs = e.get('检查', [])
            mech = [c for c in cs if c.startswith('闸')]
            qs = [c for c in cs if c[0] == 'Q']
            if mech:
                cnt['程序拦'] += 1
            elif qs:
                cnt['仅审查'] += 1
            else:
                cnt['仅流程'] += 1
            src = re.sub(r'\s+', ' ', re.sub(r'[|*#]', ' ', items[k]))[:46]
            line = f'- {k}：{src}'
            if mech:
                line += '\n  - 程序拦：' + '；'.join(f'{c} {names.get(c, "")}' for c in mech)
            if qs:
                line += '\n  - 审查：' + '、'.join(qs)
            if e.get('流程'):
                line += '\n  - 流程：' + e['流程']
            out.append(line)
        out.append('')
    out.insert(3, f'统计：程序拦 {cnt["程序拦"]} 条；只能靠审查 {cnt["仅审查"]} 条；流程环节 {cnt["仅流程"]} 条。')
    out.insert(4, '')
    (GATE / '对照表.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(f'已写 发送闸门/对照表.md：{cnt}')


# ---------------------------------------------------------------- 日结检查（日结和维护类条目做成保存前的硬条件）

def head_json(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout.decode('utf-8-sig'))
    except ValueError:
        return None


def reconcile_problems(state):
    """对账（防止不过闸也能保存）。每次保存都跑：
    1. 有课堂变化（学习记录新增作答或事件号、系统进度移动）就必须有当天会话：会话日号等于系统 contentDay；
    2. 会话放行记录只许追加（和上次提交的会话比对），每条都能核回草稿原文；
    3. 学习记录新写的本日事件号都有过闸放行；新增作答条数不超过本日过闸核答条数；
    4. 系统进度推过的每一项（补救、缓冲除外）都有过闸放行；换天时按新的一天从头核；倒退须有用户要求重讲的原话。"""
    probs = []
    r = subprocess.run(['git', 'diff', '--no-color', '-U0', 'HEAD', '--', '系统原件/学习记录/学习事件记录.md'],
                       cwd=ROOT, capture_output=True, text=True)
    added = '\n'.join(l[1:] for l in r.stdout.splitlines() if l.startswith('+') and not l.startswith('+++'))
    hp = subprocess.run(['git', 'show', 'HEAD:系统原件/学习记录/学习事件记录.md'], cwd=ROOT, capture_output=True)
    old_log = hp.stdout.decode('utf-8', 'replace') if hp.returncode == 0 else ''
    old_heads = set(re.findall(r'^#{2,4}\s*(F\d{3})(?!\d)', old_log, flags=re.M))
    # 新增作答＝新增的“### F…”标题行里、上次没有的 F 号（审计：正文里引用旧 F 号不算新作答）
    new_answers = sorted({f for f in re.findall(r'^#{2,4}\s*(F\d{3})(?!\d)', added, flags=re.M) if f not in old_heads})
    mentioned = set(re.findall(r'D\d{2}-[a-z]+-\d{2}', added))
    old_task = (head_json('系统原件/学习记录/系统状态.json') or {}).get('currentTask', {})
    new_task = system_task()
    oe, ne = old_task.get('currentEventId'), new_task.get('currentEventId')
    od, nd = str(old_task.get('contentDay') or ''), str(new_task.get('contentDay') or '')
    moved = bool(oe and ne and oe != ne) or od != nd
    changed = bool(new_answers or mentioned or moved)
    releases = (state or {}).get('放行', [])
    if not changed:
        return probs + session_integrity(state) + (replay_problems(state) if state and state.get('天') else [])
    if not releases:
        what = (new_answers + sorted(mentioned))[:6] + ([f'进度 {oe}→{ne}'] if moved else [])
        return probs + ['学习记录或进度有课堂变化（' + '、'.join(what) +
                        '），但没有本次开课和过闸放行记录：课堂消息没过闸就发了，或会话记录没保存；不能保存']
    closed = any(e.get('类型') == '收口' for e in releases)
    next_day_start = bool(closed and nd and str(int(state.get('天')) + 1) == nd)
    if next_day_start:   # 收口后把指针设到下一天开头是正常日结（审计二第5条）
        try:
            first = day_events(int(nd))[0]['id']
        except (SystemExit, IndexError):
            first = None
        if ne != first:
            probs.append(f'对账不符：第{state.get("天")}天已收口，进度只能设到第{nd}天开头 {first}，现在是 {ne}')
        try:
            today = day_events(state['天'])
        except SystemExit:
            today = []
        order = [ev['id'] for ev in today]
        moved_upto = max([order.index(x.get('事件')) for x in releases if x.get('挪动') and x.get('事件') in order] + [-1])
        rel_ev = {x.get('事件') for x in releases if x.get('类型') != '事务'}
        for ev in today:
            if ev.get('kind') in ('repair', 'buffer', 'closing') or ev['id'] in rel_ev:
                continue
            if order.index(ev['id']) > moved_upto:
                probs.append(f'对账不符：进度设到第{nd}天，但第{state.get("天")}天的 {ev["id"]} 没讲也没有挪动原话；没学完的进度停在真实未完的那一项')
    elif nd and str(state.get('天')) != nd:
        probs.append(f'对账不符：系统进度在第{nd}天，会话却是第{state.get("天")}天；不能拿别的一天的过闸记录对账')
    probs += session_integrity(state)
    probs += replay_problems(state)
    new_rel = new_releases(state)
    try:
        events = day_events(state['天'])
    except SystemExit:
        return probs + [f'取不到第{state["天"]}天日表，无法对账']
    ids = [e['id'] for e in events]
    kinds = {e['id']: e.get('kind') for e in events}
    teach = [e for e in releases if e.get('类型') != '事务']   # 事务不算任何事件的过闸
    released = {e.get('事件') for e in teach}
    for eid in sorted((mentioned & set(ids)) - released):
        probs.append(f'对账不符：学习记录写了本日事件 {eid}，放行记录里却没有这个事件的过闸消息（没过闸就发了，或记错事件）')
    answered = [e for e in new_rel if e.get('类型') == '核答' and not e.get('预写')]
    if len(new_answers) > len(answered):
        probs.append(f'对账不符：学习记录新增作答 {len(new_answers)} 条（' + '、'.join(new_answers[:6]) +
                     f'），上次保存以来过闸的核答只有 {len(answered)} 条')
    if next_day_start:
        pass
    elif ne and ne not in ids:
        probs.append(f'对账不符：系统进度 {ne} 不在会话那天（第{state["天"]}天）的日表里')
    elif moved:
        start = ids.index(oe) if (od == nd and oe in ids) else 0
        if ids.index(ne) >= start:
            for eid in ids[start: ids.index(ne)]:
                if kinds.get(eid) not in ('repair', 'buffer') and eid not in released:
                    probs.append(f'对账不符：系统进度推到 {ne}，此前的 {eid} 没有任何过闸放行（没讲就跳过，或没过闸就讲了）')
        else:
            said = [x.get('原话', '') for x in state.get('开课记录', []) + state.get('新要求', [])]
            said += [str(e.get(k) or '') for e in releases for k in ('学生原话', '学生提问')]
            if not any(w in s for s in said for w in ('重讲', '重新', '从头', '再讲', '没学过')):
                probs.append(f'系统进度从 {oe} 倒退到 {ne}，但本次会话里没有用户要求重讲的原话记录（开课原话、新要求或学生原话）')
    return probs


def new_releases(state):
    """和上次提交的同日会话比，本次新增的放行。"""
    old = head_json(f'发送闸门/会话/第{int(state["天"]):02d}天.json') or {}
    seen = {(e.get('序号'), e.get('哈希')) for e in old.get('归档放行', []) + old.get('放行', [])}
    return [e for e in state.get('放行', []) if (e.get('序号'), e.get('哈希')) not in seen]


def replay_problems(state):
    """新增放行逐条核（防伪造放行）：草稿头的类型、事件、段须与放行记录一致；需审的要有当时有效的审查
    （写稿人与审查者不同、独立方式、考核按记录里的池长度答对）。内容在发送时已过闸，规则后来变了不追溯。"""
    probs = []
    for e in new_releases(state):
        f = ROOT / (e.get('文件') or '')
        if not f.is_file():
            continue   # session_integrity 已报
        raw = f.read_text(encoding='utf-8')
        h, body = parse_draft(raw)
        pre = e.get('前态')
        if not isinstance(pre, dict):
            probs.append(f'放行第{e.get("序号")}条没有放行前的课堂状态（不是闸门写的放行记录）')
        else:   # 用放行当时的状态把整条检查重跑一遍；规则在放行后改过时只重跑内容底线检查（审计四：伪造放行）
            st = copy.deepcopy(pre)
            st['放行'] = [x for x in state.get('放行', []) if (x.get('序号') or 0) < (e.get('序号') or 0)]
            st['归档放行'] = state.get('归档放行', [])
            errs_ = replay_one(f, st, e, pre)
            for code, msg in errs_[:4]:
                probs.append(f'放行第{e.get("序号")}条（{e.get("文件")}）按当时状态重过闸不通过 [{code}] {msg[:60]}（没过闸就发了，或放行记录是补写的）')
        for k in ('类型', '事件', '段'):
            if str(e.get(k) or '') != str(h.get(k) or ''):
                probs.append(f'放行第{e.get("序号")}条记的{k}“{e.get(k)}”与草稿头“{h.get(k)}”不一致（放行记录被改或伪造）')
        need = 2 if str(e.get('文件', '')).startswith('发送闸门/备课/') else 1
        if needs_review(h.get('类型'), h, sections(body), body):   # 不需审的（标准净题、纯判定核答、事务）封存时也不审
            ok = 0
            for rf in review_files(f):
                rv = load_json(rf, {})
                dg = sha256(raw.encode('utf-8'))
                errs = review_identity_problems(rv, dg) if rv.get('草稿哈希') == dg else ['哈希不符']
                ok += not errs
            if ok < need:
                probs.append(f'放行第{e.get("序号")}条（{h.get("类型")}）找不到有效审查（要 {need} 份，有效 {ok} 份）')
    return probs


def replay_one(f, st, e, pre):
    """按放行时的规则重跑整条检查。放行记的规则版本必须是当前或上次提交的规则文件真实算得出的版本，
    否则判伪造（审计五：乱写规则版本可让重放只核底线）。"""
    global RULES, TERMS
    ver = e.get('规则版本')
    swap = None
    if ver != rules_version(pre.get('新要求')):
        hr = subprocess.run(['git', 'show', 'HEAD:' + str(RULES.relative_to(ROOT))], cwd=ROOT, capture_output=True)
        ht = subprocess.run(['git', 'show', 'HEAD:' + str(TERMS.relative_to(ROOT))], cwd=ROOT, capture_output=True)
        extra = pre.get('新要求')
        blob = hr.stdout + ht.stdout + (json.dumps(extra, ensure_ascii=False, sort_keys=True).encode() if extra else b'')
        if hr.returncode or ht.returncode or sha256(blob)[:16] != ver:
            return [('闸S00', '放行记的规则版本既不是当前规则、也不是上次提交的规则算得出的（放行记录被改或伪造）')]
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix='闸门重放'))
        (tmp / 'r.json').write_bytes(hr.stdout)
        (tmp / 't.json').write_bytes(ht.stdout)
        swap = (RULES, TERMS, tmp)
        RULES, TERMS = tmp / 'r.json', tmp / 't.json'
        _CANARY_IDS.clear()
    try:
        return gate_one(f, st, package=bool(e.get('包')))[0].errors
    except SystemExit as exc:
        return [('闸S00', f'重放失败：{exc}')]
    finally:
        if swap:
            import shutil
            RULES, TERMS = swap[0], swap[1]
            shutil.rmtree(swap[2], ignore_errors=True)
            _CANARY_IDS.clear()


def session_integrity(state):
    """会话只许追加：和上次提交的同日会话比，旧放行（含归档）一条不能少、不能改；每条放行都能核回草稿原文。"""
    probs = []
    if not state:
        return probs
    old = head_json(f'发送闸门/会话/第{int(state["天"]):02d}天.json') or {}
    cur_all = state.get('归档放行', []) + state.get('放行', [])
    old_all = old.get('归档放行', []) + old.get('放行', [])
    key = lambda e: (e.get('序号'), e.get('哈希'), e.get('文件'), e.get('事件'), e.get('类型'))
    cur_keys = [key(e) for e in cur_all]
    for e in old_all:
        if key(e) not in cur_keys:
            probs.append(f'会话记录被删改：上次保存的放行第{e.get("序号")}条（{e.get("文件")}）不见了或被改过；放行记录只许追加')
    for e in state.get('放行', []):
        f = ROOT / (e.get('文件') or '')
        if not str(e.get('文件') or '').startswith('发送闸门/'):
            probs.append(f'放行第{e.get("序号")}条的草稿不在 发送闸门/ 下：{e.get("文件")}（不随日结保存，核不回原文）')
        elif not f.is_file():
            probs.append(f'放行第{e.get("序号")}条的草稿文件不见了：{e.get("文件")}（放行记录核不回原文）')
        elif sha256(f.read_text(encoding='utf-8').encode('utf-8')) != e.get('哈希'):
            probs.append(f'放行第{e.get("序号")}条的草稿在放行后被改过：{e.get("文件")}（发出去的和留档的不一致）')
    return probs


def day_end_problems(files, recon_only=False):
    probs = []
    if not recon_only and not selftest(quiet=True):   # 只对账时由 协作同步.py check 先跑过自检
        probs.append('闸门自检未通过')
    state = current_session()
    probs += reconcile_problems(state)
    if not state or not state.get('放行'):
        return probs
    listed = set(files or [])
    r = subprocess.run(['git', 'status', '--porcelain', '-uall', '--', '发送闸门'], cwd=ROOT, capture_output=True,
                       text=True)
    for line in r.stdout.splitlines():
        path = line[3:].strip().strip('"')
        try:
            path = path.encode('latin1').decode('unicode_escape').encode('latin1').decode('utf-8')
        except Exception:  # noqa: BLE001
            pass
        if path and path not in listed:
            probs.append(f'闸门记录没列入保存：{path}（会话、草稿和审查都要随日结保存）')
    if recon_only:
        old_task = (head_json('系统原件/学习记录/系统状态.json') or {}).get('currentTask', {})
        day_changed = str(old_task.get('contentDay') or '') != str(system_task().get('contentDay') or '')
        closed = any(e.get('类型') == '收口' for e in state.get('放行', []))
        if not (day_changed or closed):   # 换天或已收口时，普通保存也跑完整日结检查（审计第12条）
            return probs
    tl = terms()
    days = {t['词']: set(t.get('已讲', [])) for t in tl['术语']}
    for w_ in state.get('本次已讲', []):
        if state['天'] not in days.get(w_, set()):
            probs.append(f'本次新讲的“{w_}”没写回 发送闸门/术语.json 的“已讲”（第{state["天"]}天）')
    rules_text = RULES.read_text(encoding='utf-8')
    fw = (ROOT / '进度/讲课框架.md').read_text(encoding='utf-8')
    for req in state.get('新要求', []):
        if req['原话'] not in rules_text or req['原话'] not in fw:
            probs.append(f'课中新要求“{req["原话"]}”还没写进讲课框架和规则.json 对照表')
    log = norm((SYS / '学习记录/学习事件记录.md').read_text(encoding='utf-8'))
    for e in state.get('放行', []):
        if e.get('预写'):
            continue
        for part in (e.get('学生原答') or []):
            key = norm(part)[:24]
            if key and key not in log:
                probs.append(f'第{e["序号"]}条核答的学生原答没写进学习事件记录：{part[:30]}')
    d = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', '交接状态.md'], cwd=ROOT)
    if d.returncode == 0:
        probs.append('交接状态.md 没有更新本次停点与日结')
    return probs


def cmd_day_end(args):
    probs = day_end_problems(args.文件, recon_only=args.只对账)
    if args.json:
        print(json.dumps({'passed': not probs, 'problems': probs}, ensure_ascii=False))
    else:
        for x in probs:
            print(' - ' + x)
        print('日结检查：' + ('通过' if not probs else f'未通过（{len(probs)} 项），补齐后才能保存释放'))
    raise SystemExit(0 if not probs or args.json else 1)


# ---------------------------------------------------------------- 自检

def selftest(quiet=False):
    ok = True
    msgs = []
    rl = rules()
    # 1. 对照表完整：写明的每条规则、要求、问题都有落点，落点编号都存在
    codes = {c['编号'] for c in rl['机械检查']} | {q['编号'] for q in rl['审查项']}
    table = rl['对照']
    cov, n_items = coverage_problems(rl)
    if cov:
        ok = False
        msgs.extend(cov[:40])
        if len(cov) > 40:
            msgs.append(f'……另有 {len(cov) - 40} 条')
    missing = cov
    need_ids = range(n_items)
    for k, v in table.items():
        for c in v.get('检查', []):
            if c not in codes:
                ok = False
                msgs.append(f'对照表 {k} 引用了不存在的检查 {c}')
        if not v.get('检查') and not v.get('课前') and not v.get('流程'):
            ok = False
            msgs.append(f'对照表 {k} 没有任何落点')
    # 2. 回归样例
    cases = sorted(REGRESS_DIR.glob('*.md'))
    passed = 0
    for c in cases:
        raw = c.read_text(encoding='utf-8')
        header, body = parse_draft(raw)
        want = header.get('期望', '')
        state = case_state(header)
        target = c
        if header.get('夹具审查') == '是':
            target = make_fixture(c, header, body, raw, state)
        res, h2, b2, raw2, ctx = gate_one(target, state, simulate=True)
        if target != c:   # 夹具临时目录用完即删
            import shutil
            shutil.rmtree(Path(target).parent, ignore_errors=True)
        codes_hit = {code for code, _ in res.errors}
        if want == '过':
            good = res.ok
        else:
            want_codes = set(split_items(want.replace('拦', '')))
            good = bool(want_codes & codes_hit)
        if good:
            passed += 1
        else:
            ok = False
            msgs.append(f'回归样例未达期望：{c.name} 期望{want}，实际{"通过" if res.ok else "拦下 " + "、".join(sorted(codes_hit))}')
    # 3. 每个“已存在”的问题至少有一个回归样例或审查项（只有流程类除外）
    covered_by_case = set()
    for c in cases:
        h, _ = parse_draft(c.read_text(encoding='utf-8'))
        covered_by_case |= set(split_items(h.get('来源', '')))
    for k, v in table.items():
        occurred_mech = re.match(r'^T\d{3}$', k) and any(c.startswith('闸') for c in v.get('检查', []))
        if (v.get('需样例') or occurred_mech) and k not in covered_by_case:
            ok = False
            msgs.append(f'{k} 标了“需样例”，回归目录里没有对应样例')
    # 4. 宽度估计校准（N1窄屏实测：原式超宽，窄屏版不超）
    cal = calibrate()
    if cal['原式漏报'] > cal['原式总数'] * 0.01 or cal['窄屏版误报'] > cal['窄屏版总数'] * 0.15:
        ok = False
        msgs.append(f'公式宽度估计偏差过大：{cal}')
    if not quiet or not ok:
        for m in msgs:
            print(' - ' + m)
    summary = (f'自检：写明条目 {len(need_ids)} 条、对照表 {len(table)} 条、未落点或原文已改 {len(missing)} 条；'
               f'回归样例 {passed}/{len(cases)} 达期望；宽度校准 {cal}；' + ('通过' if ok else '未通过'))
    if not quiet:
        print(summary)
    return ok


def case_state(header):
    """回归样例头部“情景…”还原出当时的课堂状态。"""
    return {'天': int(header.get('天', 3) or 3), '已开课': header.get('情景未开课') != '是', '不取日表': True,
            '情景日表': json.loads(header.get('情景日表', '[]') or '[]'),
            '恢复事件': header.get('情景恢复', header.get('事件', '')),
            '位置': json.loads(header['情景位置']) if header.get('情景位置') else None,
            '阶段': header.get('情景阶段'), '本次已讲': split_items(header.get('情景本次已讲', '')),
            '已复习': split_items(header.get('情景已复习', '')), '新要求': json.loads(header.get('情景新要求', '[]')),
            '收口建议次数': int(header.get('情景收口次数', 0) or 0),
            '事件已完成': json.loads(header.get('情景已完成', '{}'))}


_CANARY_IDS = {}


def canary_accept(name, src):
    """考核段可接受的条文编号：样例来源，加上闸门对这段实际拦下的每项检查所对应的全部写明条目。
    审查者写出其中任一条（这段确实违反的条文）即算答对，不要求猜中出题人想的那一条。"""
    if name not in _CANARY_IDS:
        ids = set(canary_ids(src)) - {'__无__'}
        c = REGRESS_DIR / name
        header, body = parse_draft(c.read_text(encoding='utf-8'))
        codes = set(split_items(header.get('期望', '').replace('拦', '')))   # 考核池只收“除出题针对的错外没有别的内容错”的样例
        for k, v in rules().get('对照', {}).items():
            if codes & set(v.get('检查', [])):
                ids.add(k)
        _CANARY_IDS[name] = ids or {'__无__'}
    return _CANARY_IDS[name]


_RAISED = {}


def raised_codes(name):
    if name not in _RAISED:
        c = REGRESS_DIR / name
        header, body = parse_draft(c.read_text(encoding='utf-8'))
        _RAISED[name] = {code for code, _ in gate_one(c, case_state(header), simulate=True)[0].errors}
    return _RAISED[name]


def common_codes():
    pool = [n for n, _, _ in frozen_pool()]
    cnt = {}
    for n in pool:
        for code in raised_codes(n):
            cnt[code] = cnt.get(code, 0) + 1
    return {c for c, k in cnt.items() if k > 0.2 * max(1, len(pool))}


def cites_any(text, ids):
    t_ = re.sub(r'\s+', '', text)
    return any(re.search(re.escape(i) + r'(?![0-9])', t_) for i in ids)


def make_fixture(case, header, body, raw, state):
    """回归夹具：在临时目录放一份草稿和一份“全部判过”的审查，用来检验闸门对审查记录本身的核对。"""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix='闸门夹具'))
    target = tmp / case.name
    target.write_text(raw, encoding='utf-8')
    ctx = build_ctx(dict(state), dict(header, _body=body))
    ctx['_body'] = body
    secs = sections(body)
    lines_ = [l.strip() for l in body.splitlines() if len(norm(l)) >= 8 and not re.match(r'\s*[【#]', l)]
    if header.get('夹具引用') == '同一句':
        lines_ = lines_[:1]
    items = {q['编号']: {'结论': '过', '引用': lines_[i % len(lines_)]}
             for i, q in enumerate(review_items(header.get('类型'), secs, ctx))}
    skip = set(split_items(header.get('夹具漏审', '')))
    ev = header.get('夹具依据')
    tags = [a_ + b_ for a_ in '甲乙丙丁戊己庚辛壬癸' for b_ in '子丑寅卯辰巳午未申酉戌亥']
    pts = {pid: {'结论': '过', '依据': ev or f'“{norm(content)[:40]}”：{tags[i]}处的条件见本段第1步示范例，复算 1=1，图中四个位置，第3天定义'}
           for i, (pid, content) in enumerate(checkpoints(body, header, secs, ctx)) if pid not in skip}
    digest = sha256(raw.encode('utf-8'))
    if header.get('夹具改稿') == '是':
        digest = sha256((raw + '旧版').encode('utf-8'))
    kh = {kid: ({'结论': '过', '说明': '夹具：好样例'} if src == '好样例' else
                {'结论': '不过', '说明': '夹具：错处“' + (anchor_windows(cn, cb) or [''])[0] + '”，违反 ' + '、'.join(sorted(canary_accept(cn, src))[:6])})
          for kid, (cn, cb, src) in canaries(digest)}
    if header.get('夹具逐项') == '不适用':
        items = {k: {'结论': '不适用', '说明': '本段无此项，不适用'} for k in items}
    if header.get('夹具考核') == '编号不对':
        kh = {kid: {'结论': '不过', '说明': '违反要求99、T999'} for kid in kh}
    if header.get('夹具考核') == '无编号':
        kh = {kid: {'结论': '不过', '说明': '这段违反了写明规则'} for kid in kh}
    if header.get('夹具考核') == '判过':
        kh = {kid: {'结论': '过', '说明': '夹具：判过'} for kid in kh}
    save_json(tmp / (case.name + '.审查-夹具.json'),
              {'草稿哈希': digest, '写稿人': header.get('夹具写稿人', '回归写稿人'),
               '审查者': header.get('夹具审查者', '回归夹具（子代理）'), '考核池长度': len(frozen_pool()), '逐项': items, '逐处': pts, '考核': kh, '发现的问题': []})
    return target


def calibrate():
    d = load_json(SYS / '方案/课堂执行/N1窄屏公式呈现.json', {})
    fp = fn = tot_v = tot_o = 0
    for v in d.get('uniqueVariants', []):
        if v.get('explicitLatexSize') not in (None, 'normal'):
            continue
        meas = (v.get('measurement') or {}).get('width')
        if meas is None:
            continue
        tot_v += 1
        rows = []
        lat = v['latex']
        inner = re.sub(r'^\s*\\begin\{aligned\}|\\end\{aligned\}\s*$', '', lat.strip())
        rows = _split_top(inner, '\\\\')
        if max(latex_width(r, 1, True) for r in rows) * WIDTH_SCALE > LIMIT_EM:
            fp += 1
        tot_o += 1
        if latex_width(v['originalLatex'].replace('\n', ' '), 1, True) * WIDTH_SCALE <= LIMIT_EM:
            fn += 1
    return {'窄屏版总数': tot_v, '窄屏版误报': fp, '原式总数': tot_o, '原式漏报': fn}


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap = argparse.ArgumentParser(description='数学二发送闸门')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('开课')
    p.add_argument('--天', required=True)
    p.add_argument('--原话', required=True)
    p.add_argument('--重开', action='store_true', help='当天会话作废重建（用户要求从头重讲时）')
    for name in ('核', '试'):
        p = sub.add_parser(name)
        p.add_argument('草稿', nargs='+')
    p = sub.add_parser('审查包')
    p.add_argument('草稿', nargs='+')
    p.add_argument('--封存', action='store_true')
    p = sub.add_parser('封存')
    p.add_argument('天')
    p.add_argument('--恢复', help='封存模拟的起始事件（默认系统状态 currentEventId）')
    p = sub.add_parser('取')
    p.add_argument('文件', nargs='?')
    p = sub.add_parser('新要求')
    p.add_argument('原话')
    p.add_argument('--禁用', nargs='*')
    p.add_argument('--必含', nargs='*')
    sub.add_parser('状态')
    sub.add_parser('日报')
    p = sub.add_parser('自检')
    p.add_argument('--json', action='store_true')
    sub.add_parser('对照表')
    p = sub.add_parser('确认对照')
    p.add_argument('编号', nargs='*')
    p.add_argument('--检查')
    p.add_argument('--流程')
    p.add_argument('--全部', action='store_true')
    p.add_argument('--删除', action='store_true', help='删除源文件里已经没有的条目')
    p.add_argument('--确认人', required=True)
    p = sub.add_parser('考核锚点')
    p.add_argument('样例')
    p.add_argument('错处', nargs='*')
    p = sub.add_parser('日结检查')
    p.add_argument('--json', action='store_true')
    p.add_argument('--文件', nargs='*', default=[])
    p.add_argument('--只对账', action='store_true', help='暂停、换端的普通保存用：只做对账和闸门记录入列检查')
    a = ap.parse_args()
    if a.cmd == '开课':
        cmd_open(a)
    elif a.cmd == '核':
        cmd_check(a, True)
    elif a.cmd == '试':
        cmd_check(a, False)
    elif a.cmd == '审查包':
        cmd_packet(a)
    elif a.cmd == '封存':
        cmd_seal(a)
    elif a.cmd == '取':
        cmd_take(a)
    elif a.cmd == '新要求':
        cmd_require(a)
    elif a.cmd == '考核锚点':
        cmd_anchor(a)
    elif a.cmd == '状态':
        cmd_status(a)
    elif a.cmd == '日报':
        cmd_report(a)
    elif a.cmd == '自检':
        if a.json:
            import contextlib
            import io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ok = selftest(quiet=True)
            print(json.dumps({'passed': ok, 'detail': buf.getvalue().strip()[-400:]}, ensure_ascii=False))
            raise SystemExit(0)
        raise SystemExit(0 if selftest() else 1)
    elif a.cmd == '日结检查':
        cmd_day_end(a)
    elif a.cmd == '确认对照':
        cmd_confirm(a)
    elif a.cmd == '对照表':
        cmd_table(a)


if __name__ == '__main__':
    main()
