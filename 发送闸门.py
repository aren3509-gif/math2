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
  发送闸门.py 新要求 "用户原话" --要求 "整理后的要求" [--禁用 词] [--必含 词]   课中新要求当场生效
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
import os
import re
import shutil
import subprocess
import copy
import sys
import tempfile
import unicodedata
import uuid
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SYS = ROOT / '系统原件'
GATE = ROOT / '发送闸门'
RULES = GATE / '规则.json'
RULE_FILE_BASELINE = GATE / '规则文件指纹.json'
TERMS = GATE / '术语.json'
SESSION_DIR = GATE / '会话'
PREP_DIR = GATE / '备课'
REGRESS_DIR = GATE / '回归'
TZ = dt.timezone(dt.timedelta(hours=8))

TYPES = ('开场', '讲解', '核答', '净题', '重讲', '答疑', '收口', '事务')
TEACHING_TYPES = ('开场', '讲解', '核答', '净题', '重讲', '答疑', '收口')
DAY3_REQUIREMENTS = frozenset((
    'RQ-e86b8de3645b4a23', 'RQ-95e8cf9761f54ab3', 'RQ-ada230e4c2764097',
    'RQ-ea6be69815094a8a', 'RQ-d91e79fbb2364459', 'RQ-b3deeca445d24959',
    'RQ-be7555865a024b8e', 'RQ-3097aa43520e4e00', 'RQ-94eeaa46a7ee4914',
    'RQ-03d5837a8c9f4b3a', 'RQ-3918ca61f54e43eb', 'RQ-2493f6ab6c01413f', 'RQ-13a33976cabd4460',
    'RQ-dd3c64d07b234989',
    'RQ-e982cce5ef894678',
    'RQ-6a73398d9d0248cf',
    'RQ-28e49934e599483f',
    'RQ-896f45d12015402d', 'RQ-7e440d9ef4e84a03',
))
MOBILE_CHAT_REQUIREMENT = 'RQ-94eeaa46a7ee4914'
NATIVE_CHAT_REQUIREMENT = 'RQ-95e8cf9761f54ab3'
READTHROUGH_REQUIREMENT = 'RQ-13a33976cabd4460'
PICTURE_TRACE_REQUIREMENT = 'RQ-dd3c64d07b234989'
WORDING_REQUIREMENT = 'RQ-e982cce5ef894678'
PLAIN_WORDING_REQUIREMENT = 'RQ-6a73398d9d0248cf'
FRESH_REVIEWER_REQUIREMENT = 'RQ-7e440d9ef4e84a03'
REASONING_REQUIREMENT = 'RQ-28e49934e599483f'
# 2026-11-27 用户同意把第3天内容类要求合并为四条原则；机检沿用到接替的新编号。
SCOPE_REQUIREMENT = 'RQ-262c13ee5b7545be'
ORDER_REQUIREMENT = 'RQ-e4fe1834adf840bc'
CONCISE_REQUIREMENT = 'RQ-d4bf0efd8d5c4891'
COLD_READ_REQUIREMENT = 'RQ-507e190d93454fb4'
READTHROUGH_IDS = frozenset((READTHROUGH_REQUIREMENT, ORDER_REQUIREMENT))
PICTURE_TRACE_IDS = frozenset((PICTURE_TRACE_REQUIREMENT, CONCISE_REQUIREMENT))
PLAIN_WORDING_IDS = frozenset((PLAIN_WORDING_REQUIREMENT, SCOPE_REQUIREMENT))
WORDING_IDS = frozenset((WORDING_REQUIREMENT, PLAIN_WORDING_REQUIREMENT, SCOPE_REQUIREMENT, ORDER_REQUIREMENT))
REVIEW_TYPES = ('开场', '讲解', '重讲', '答疑', '收口')   # 一律要审（2026-11-20 审计：答疑、收口会含新讲解）
REVIEW_IF_CONTENT = ('核答',)

# 只兼容本次整改前真实已发的两条，整条证据与固定旧实现同时锁定；新放行不能借旧版本免审。
LEGACY_RELEASES = {'1849556401b91c7c394877e7869a872c38d498514c2ea8faf9a5638a827b5754': '5d4e3c6acd86278a384236416435288ff75de3dc', '636bf919719d79489bc14bf0275e883d41c3e92f1b73298aae14cb4a2a37a951': '5d4e3c6acd86278a384236416435288ff75de3dc'}

# 只对已核实的流程修复复用原课堂审查版本。实际程序和归一后的完整规则文件基线均须同核；
# 正式发送仍核当前程序字节并重跑整日及实发检查。
LIVE_GATE_FIX_SHA256 = '64a6c257df7b1373bdfd1bcfb305c05f1a4d8baea1361e86d82bc8cc6d5bb7e8'
PRE_FIX_GATE_SHA256 = '95fac092b8ed8838b0bcf1703e95285a4f35a135562a65e899587cd106fecc57'
PRE_FIX_BASELINE_SHA256 = '5a89b3620122b7dd1abb632a4951017df81fa1f42d46fbb572e13035be2f25d6'

# 本次只修同段原号重讲的准入。完整程序及还原后的规则基线均匹配时，沿用现有审查版本。
REISSUE_ELIGIBILITY_SHA256 = '8366de8ca0f8d791c3724b45a7dc7576e537b4ecc7c197cee92187f080edf4e5'
ATTEST_GATE_SHA256 = '62b7d5e72c974a5b13d670593d0e0eda00e314cf3e8748f64575f87610bea9ce'
ATTEST_PROGRAM_SHA256 = '003ca4ee8ba1b286b512361929fcd47e0a6cdc33d7ce1a462a885bfea92330e5'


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
MATH_SOURCE_RE = re.compile(r'\\[\\$]|(?P<math>\$|\\(?:[A-Za-z]+|[()\[\],;:! \t]))')
DRIVE_PATH_RE = re.compile(r'(?<![A-Za-z0-9_])[A-Za-z]:\\[^\s<>"|?*:$(){}\[\]，。；、！？]+'
                           r'(?=$|[\s"”）)，。；、！？])')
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


def has_math_source(text):
    """检查取出完整公式后还留在正文中的数学标记。"""
    text = DRIVE_PATH_RE.sub('', text)
    # 转义后的字面美元符号和反斜线属于正文。普通路径中的反斜线也如此。
    return any(m.lastgroup == 'math' for m in MATH_SOURCE_RE.finditer(text))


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


def sections(body, *, strict_labels=False):
    """按“【名称】”或“### 名称”单独成行的标签切节，返回 [(标准名, 原标签, 文本)]。"""
    lines = body.splitlines()
    marks = []
    for i, line in enumerate(lines):
        m = SECTION_LINE.match(line)
        if not m:
            continue
        label = m.group(1).strip()
        for std, names in SECTION_NAMES.items():
            marked = line.lstrip().startswith(('【', '#'))
            if label in names or (not strict_labels or marked) and any(label.startswith(n) for n in names):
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
    a = _as_m(a)
    i, j = _integer(i), _integer(j)
    n, m = a.shape
    if n != m or not (1 <= i <= n and 1 <= j <= m):
        raise ValueError('余子式要求方阵以及从1开始的有效行号和列号')
    if n == 1:
        return Fraction(1)  # 删掉唯一的行列后，零阶行列式为1。
    return det(M([[v for cj, v in enumerate(row) if cj != j - 1] for ri, row in enumerate(a.r) if ri != i - 1]))


def cofactor(a, i, j):
    value = minor(a, i, j)
    return -value if (_integer(i) + _integer(j)) % 2 else value


def adj(a):
    a = _as_m(a)
    n, m = a.shape
    if n != m:
        raise ValueError('伴随矩阵只对方阵')
    return M([[cofactor(a, j + 1, i + 1) for j in range(n)] for i in range(n)])


def E(n):
    n = _integer(n)
    return M([[int(i == j) for j in range(n)] for i in range(n)])


def _rational(value):
    if type(value) not in (int, Fraction):
        raise ValueError('需要精确的有理数')
    return Fraction(value)


def _integer(value):
    value = _rational(value)
    if value.denominator != 1:
        raise ValueError('需要整数')
    return value.numerator


def _unsupported(reason):
    return ValueError(f'未能精确核算：{reason}。请写出与正文等价的可核式，并在独审中核对等价依据')


class _CalcBackendUnavailable(ValueError):
    pass


@lru_cache(maxsize=1)
def _symbolic():
    try:
        import sympy
        import mpmath
    except ImportError as exc:
        raise _CalcBackendUnavailable('符号核算需要安装发送闸门/核算依赖.txt') from exc
    if (sympy.__version__, mpmath.__version__) != ('1.14.0', '1.3.0'):
        raise _CalcBackendUnavailable('符号核算版本不一致，请按发送闸门/核算依赖.txt 安装')
    return sympy


def _symbolic_value(value):
    sp = _symbolic()
    if isinstance(value, sp.Expr):
        return value
    if type(value) in (int, Fraction):
        return sp.Rational(value.numerator, value.denominator)
    raise ValueError('函数和比较要求实数表达式')


def _exact_real(value):
    sp = _symbolic()
    expr = _symbolic_value(value)
    unfinished = (sp.Float, sp.Limit, sp.Derivative, sp.Integral, sp.Sum, sp.AccumBounds)
    if expr.free_symbols or expr.has(*unfinished):
        raise _unsupported('没有得到已确定的精确实数')
    expr = sp.simplify(expr)
    if expr.has(*unfinished) or expr.is_real is not True or expr.is_finite is not True:
        raise ValueError('没有得到有限的精确实数')
    return expr


def _symbolic_function(name):
    def apply(value):
        sp = _symbolic()
        expr = _symbolic_value(value)
        if expr.free_symbols:
            return getattr(sp, name)(expr)
        with sp.evaluate(True):
            return _exact_real(getattr(sp, name)(_exact_real(expr)))
    return apply


def _exact_sqrt(value):
    if type(value) in (int, Fraction):
        value = Fraction(value)
        if value < 0:
            raise ValueError('平方根的实数定义域要求被开方数非负')
        n, d = math.isqrt(value.numerator), math.isqrt(value.denominator)
        if n * n == value.numerator and d * d == value.denominator:
            return Fraction(n, d)
    return _symbolic_function('sqrt')(value)


def _exact_abs(value):
    return abs(value) if type(value) in (int, Fraction) else _symbolic_function('Abs')(value)


def _exact_power(base, exponent):
    if type(base) in (int, Fraction) and type(exponent) in (int, Fraction):
        exponent = Fraction(exponent)
        if exponent.denominator == 1:
            return Fraction(base) ** exponent.numerator
        if exponent.denominator == 2:
            return _exact_sqrt(base) ** exponent.numerator
    sp = _symbolic()
    base, exponent = _symbolic_value(base), _symbolic_value(exponent)
    if base.free_symbols or exponent.free_symbols:
        return sp.Pow(base, exponent)
    with sp.evaluate(True):
        return _exact_real(sp.Pow(_exact_real(base), _exact_real(exponent)))


def _exact_divide(a, b):
    if isinstance(a, M):
        return a / b
    if type(a) in (int, Fraction) and type(b) in (int, Fraction):
        return Fraction(a) / Fraction(b)
    sp = _symbolic()
    a, b = _symbolic_value(a), _symbolic_value(b)
    if a.free_symbols or b.free_symbols:
        return a / b
    with sp.evaluate(True):
        return _exact_real(_exact_real(a) / _exact_real(b))


def _real_expression(f):
    sp = _symbolic()
    x = sp.Dummy('x', real=True)
    # 保留约分前的除数及复合函数的定义域。例如 x/x 在 x=0 不能代入。
    with sp.evaluate(False):
        expr = _symbolic_value(f(x))
    if expr.free_symbols - {x} or expr.has(sp.Float):
        raise _unsupported('需给出只依赖一个实变量的精确函数')
    parts = tuple(dict.fromkeys(p for p in sp.preorder_traversal(expr)
                                if (p.is_Function or p.is_Pow) and x in p.free_symbols))
    return x, expr, parts


def _on_real_domain(parts, x, area):
    sp = _symbolic()
    from sympy.calculus.util import continuous_domain

    for term in parts:
        if area.is_subset(continuous_domain(term, x, area)) is not True:
            return False
        # SymPy 的连续域会接纳负底数的奇分母有理幂，但本入口的 Pow 使用主值。
        if term.is_Pow and term.exp.is_integer is not True and term.base.is_nonnegative is not True:
            missing = sp.solveset(term.base < 0, x, domain=area)
            if missing.is_empty is not True:
                return False
    return True


def _nearby(parts, x, point, side):
    sp = _symbolic()
    # 用完整开区间作定义域证据，区间长度无需预知，式值本身从不采样。
    for i in range(10):
        distance = sp.Rational(1, 16 ** i)
        lo, hi = (point, point + distance) if side == '+' else (point - distance, point)
        if _on_real_domain(parts, x, sp.Interval.open(lo, hi)):
            return
    raise ValueError('未能证实所选方向有完整的实数定义域邻域')


def _at_point(parts, expr, x, point):
    for term in parts:
        _exact_real(term.subs(x, point))
    return _exact_real(expr.subs(x, point))


def _directions(side):
    options = {'双': ('-', '+'), '左': ('-',), '右': ('+',), '-': ('-',), '+': ('+',)}
    if side not in options:
        raise ValueError('方向应为“双”、“左”或“右”，也可用“-”或“+”')
    return options[side]


def _same_sides(values, name):
    if len(values) == 2 and not _exact_compare('Eq', *values):
        raise ValueError(f'左侧和右侧{name}不相同')
    return values[0]


def _one_limit(expr, x, point, side):
    sp = _symbolic()
    return _exact_real(sp.limit(sp.simplify(expr), x, point, dir=side))


def LIM(f, x0, side='双'):
    point = _exact_real(x0)
    x, expr, parts = _real_expression(f)
    values = []
    for d in _directions(side):
        _nearby(parts, x, point, d)
        values.append(_one_limit(expr, x, point, d))
    return _same_sides(values, '极限')


def D(f, x0, side='双', *, second=False):
    sp = _symbolic()
    point = _exact_real(x0)
    x, expr, parts = _real_expression(f)
    value = _at_point(parts, expr, x, point)
    directions = _directions(side)
    for d in directions:
        _nearby(parts, x, point, d)
    first = _same_sides([_one_limit((expr - value) / (x - point), x, point, d) for d in directions], '一阶导数')
    if not second:
        return first
    values = []
    for d in directions:
        h = sp.Dummy('h', positive=True)
        sign = 1 if d == '+' else -1
        branch = sp.simplify(expr.subs(x, point + sign * h))
        # 在点的单侧用实际一阶导数再取差商。未证明可微的绝对值或分段分支不能当光滑函数。
        def signed_abs(term):
            y = term.args[0]
            value = sp.limit(y, h, 0, dir='+')
            return y if value.is_positive is True else -y if value.is_negative is True else term
        branch = branch.replace(lambda term: term.func is sp.Abs, signed_abs)
        if branch.has(sp.Abs, sp.sign, sp.Piecewise, sp.DiracDelta):
            raise _unsupported('尚未证实单侧函数分支在邻域可微')
        derivative = sp.diff(branch, h) * sign
        if derivative.has(sp.sign, sp.DiracDelta, sp.Derivative):
            raise _unsupported('尚未确定单侧一阶导数表达式')
        _nearby((derivative,), h, 0, '+')
        values.append(_one_limit((derivative - first) / (sign * h), h, 0, '+'))
    return _same_sides(values, '二阶导数')


def INT(f, a, b):
    sp = _symbolic()
    a, b = _exact_real(a), _exact_real(b)
    x, expr, parts = _real_expression(f)
    _at_point(parts, expr, x, a)
    if _exact_compare('Eq', a, b):
        return Fraction(0)
    _at_point(parts, expr, x, b)
    lo, hi = (a, b) if _exact_compare('Lt', a, b) else (b, a)
    if not _on_real_domain(parts, x, sp.Interval(lo, hi)):
        raise _unsupported('目前只核函数在整个闭区间实数连续的定积分')
    return _exact_real(sp.integrate(sp.simplify(expr), (x, a, b)))


SAFE_FUNCS = {
    '矩阵': lambda rows: rows if isinstance(rows, M) else M(rows),
    'M': lambda rows: rows if isinstance(rows, M) else M(rows), '行列式': det, 'det': det, '秩': rank, 'rank': rank,
    '逆': inv, 'inv': inv, '转置': T, 'T': T, '伴随': adj, 'adj': adj, '余子式': minor, '代数余子式': cofactor,
    'E': E, '单位阵': E, '最简形': lambda a: rref(a)[0],
    '导数': lambda f, x0, side='双': D(f, x0, side),
    '二阶导数': lambda f, x0, side='双': D(f, x0, side, second=True), '极限': LIM, '积分': INT,
    'sqrt': _exact_sqrt, 'abs': _exact_abs, 'F': Fraction, '分数': Fraction,
    **{name: _symbolic_function(name) for name in ('sin', 'cos', 'tan', 'log', 'exp', 'asin', 'acos', 'atan')},
}
SAFE_FUNCS.update(ln=SAFE_FUNCS['log'], arcsin=SAFE_FUNCS['asin'], arccos=SAFE_FUNCS['acos'], arctan=SAFE_FUNCS['atan'])
SAFE_NODES = (ast.Expression, ast.Compare, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant,
              ast.List, ast.Tuple, ast.Lambda, ast.arguments, ast.arg, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt,
              ast.GtE, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd, ast.MatMult, ast.BoolOp,
              ast.And, ast.Or, ast.keyword)


def _exact_compare(op, a, b):
    if isinstance(a, (M, list)) or isinstance(b, (M, list)):
        if op not in ('Eq', 'NotEq'):
            raise ValueError('矩阵只核相等或不等')
        return (_as_m(a) == _as_m(b)) == (op == 'Eq')
    if type(a) in (int, Fraction) and type(b) in (int, Fraction):
        d = a - b
        return {'Eq': d == 0, 'NotEq': d != 0, 'Lt': d < 0, 'LtE': d <= 0, 'Gt': d > 0, 'GtE': d >= 0}[op]
    d = _exact_real(_symbolic_value(a) - _symbolic_value(b))
    answer = {'Eq': d.is_zero, 'NotEq': d.is_nonzero, 'Lt': d.is_negative, 'LtE': d.is_nonpositive,
              'Gt': d.is_positive, 'GtE': d.is_nonnegative}[op]
    if answer is None:
        raise _unsupported('不能证明所写比较关系')
    return answer


def _exact_chain(ops, values):
    return all(_exact_compare(op, a, b) for op, a, b in zip(ops, values, values[1:]))


def _exact_logic(op, values):
    if any(type(value) is not bool for value in values):
        raise ValueError('逻辑连接词两边都需要已核的比较')
    return (all if op == 'And' else any)(values)


class _Exact(ast.NodeTransformer):
    """按原字面量构造分数，幂运算不回退成浮点数。"""

    def __init__(self, source):
        self.source = source

    def visit_Constant(self, node):
        if type(node.value) in (int, float):
            literal = node if type(node.value) is int else ast.Constant(ast.get_source_segment(self.source, node))
            return ast.copy_location(ast.Call(ast.Name('__fraction', ast.Load()), [literal], []), node)
        return node

    def visit_List(self, node):
        self.generic_visit(node)
        if node.elts and all(isinstance(e, ast.List) for e in node.elts):
            return ast.copy_location(ast.Call(ast.Name('__matrix', ast.Load()), [node], []), node)
        return node

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Pow):
            name = '__power'
        elif isinstance(node.op, ast.Div):
            name = '__divide'
        else:
            return node
        return ast.copy_location(ast.Call(ast.Name(name, ast.Load()), [node.left, node.right], []), node)

    def visit_Compare(self, node):
        self.generic_visit(node)
        ops = ast.Tuple([ast.Constant(type(op).__name__) for op in node.ops], ast.Load())
        values = ast.Tuple([node.left, *node.comparators], ast.Load())
        return ast.copy_location(ast.Call(ast.Name('__compare', ast.Load()), [ops, values], []), node)

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        op = ast.Constant(type(node.op).__name__)
        values = ast.Tuple(node.values, ast.Load())
        return ast.copy_location(ast.Call(ast.Name('__logic', ast.Load()), [op, values], []), node)


def check_calc(lines):
    """核算行：  定义 A = [[2,1],[4,3]]   或   逆(A) == [[F(3,2),F(-1,2)],[-2,1]]"""
    env = {'__builtins__': {}, '__power': _exact_power, '__divide': _exact_divide, '__fraction': Fraction, '__matrix': M,
           '__compare': _exact_chain, '__logic': _exact_logic, **SAFE_FUNCS}
    reserved = (set(SAFE_FUNCS) - {'M', 'T'}) | {'pi', 'e'}  # 允许教师用常见字母命名矩阵。
    errs = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        try:
            m = re.match(r'(?:定义\s+)?([A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff]*)\s*:?=\s*(.+)$', line)
            if m and '==' not in line:
                name, expr = m.group(1), m.group(2)
                if name in reserved or name.startswith('__'):
                    raise ValueError('定义不能覆盖核算函数名')
            else:
                name, expr = None, line
            tree = ast.parse(expr, mode='eval')
            _guard(tree)
            if any(isinstance(n, ast.Name) and n.id in ('pi', 'e') for n in ast.walk(tree)):
                sp = _symbolic()
                env.update(pi=sp.pi, e=sp.E)
            tree = ast.fix_missing_locations(_Exact(expr).visit(tree))
            val = eval(compile(tree, '<核算>', 'eval'), env)
            if name:
                env[name] = _as_m(val)
            elif val is not True:
                errs.append(f'核算不成立：{line}')
        except Exception as exc:  # noqa: BLE001 - 核算失败一律不放行
            errs.append(f'核算无法执行：{line}（{exc}）')
    return errs


def _guard(tree):
    for node in ast.walk(tree):
        if not isinstance(node, SAFE_NODES):
            raise ValueError(f'核算里不允许 {type(node).__name__}')
        if (isinstance(node, ast.Name) and node.id.startswith('__')
                or isinstance(node, ast.arg) and node.arg.startswith('__')):
            raise ValueError('不允许的名字')
        if isinstance(node, ast.Constant) and type(node.value) not in (int, float, str):
            raise ValueError('核算只支持实数、精确有理数字面量及函数所需的文字参数')
        if isinstance(node, ast.Lambda) and any(isinstance(n, (ast.BoolOp, ast.Compare)) for n in ast.walk(node.body)):
            raise _unsupported('数学分段须按实际分支给出可核式，不能用程序条件代替')


# ---------------------------------------------------------------- 规则与术语

def rules():
    return parse_rules(RULES.read_bytes())


@lru_cache(maxsize=4)
def parse_rules(raw):
    """同一次核验只解析一次相同的规则字节。改写规则的入口须先复制。"""
    return json.loads(raw)


def rules_version(extra=None, typ=None):
    return version_digest(RULES.read_bytes(), TERMS.read_bytes(), RULE_FILE_BASELINE.read_bytes(), extra, typ)


@lru_cache(maxsize=4)
def review_baseline_bytes(baseline_bytes):
    gate_source = (ROOT / '发送闸门.py').read_bytes()
    gate_hash = sha256(gate_source).encode()
    # 2026-11-27 第3天流水20—34改以用户确认代替平台比对：只改了闸门与实发核对两份程序，
    # 其余规则字节与交接时相同。仅当两份程序正是本批钉住的内容时，按交接时的程序指纹还原，
    # 使旧放行仍按放行时的规则核回；两份程序以后再改，这一还原自动失效。
    attest_marker = f"ATTEST_GATE_SHA256 = '{ATTEST_GATE_SHA256}'".encode()
    attest_normalized = gate_source.replace(attest_marker, b"ATTEST_GATE_SHA256 = '" + b'0' * 64 + b"'", 1)
    attest_program = sha256((ROOT / '实发核对.py').read_bytes())
    if sha256(attest_normalized) == ATTEST_GATE_SHA256 and attest_program == ATTEST_PROGRAM_SHA256:
        handoff = baseline_bytes.replace(gate_hash, b'2e9a46a1d1fbb6f50c6f1b7fed8b1e4a66a72c218a9684c671035cdfa7d79b3f', 1)
        handoff = handoff.replace(attest_program.encode(),
                                  b'f8eb79fa5fe3e7dc18f22240e2ac758a9dc106d9e52d4dabb5bf14b988d19578', 1)
        if sha256(handoff) == '76d20b9dd094fb91af6834fd3a3ef65566c6b3b418e5251adf84956dafd20b86':
            return handoff

    reissue_marker = f"REISSUE_ELIGIBILITY_SHA256 = '{REISSUE_ELIGIBILITY_SHA256}'".encode()
    reissue_normalized = gate_source.replace(
        reissue_marker, b"REISSUE_ELIGIBILITY_SHA256 = '" + b'0' * 64 + b"'", 1)
    if sha256(reissue_normalized) == REISSUE_ELIGIBILITY_SHA256:
        previous = baseline_bytes.replace(gate_hash, b'd21accfe46bda724c57d9a0a3a3f624c735c2aedae547419d7a2db8ec64f232b', 1)
        if sha256(previous) == '5c68c3385c623ea17e6023a8289e81c629aebdc82180bf1a3542a8fa111ef998':
            return previous
    marker = f"LIVE_GATE_FIX_SHA256 = '{LIVE_GATE_FIX_SHA256}'".encode()
    normalized = gate_source.replace(marker, b"LIVE_GATE_FIX_SHA256 = '" + b'0' * 64 + b"'", 1)
    if sha256(normalized) == LIVE_GATE_FIX_SHA256:
        previous = baseline_bytes.replace(gate_hash, PRE_FIX_GATE_SHA256.encode(), 1)
        # 附件补核仅改历史实发证据和交接解析。先还原该批确切的指纹，再核原审查基线。
        for updated, original in (
                (b'69768e1b3bd6a5550462faedbf3c3c61583fbd3388440ab8ce9283cff732f5b2', PRE_FIX_GATE_SHA256.encode()),
                (b'66a3af80a80c2ce9fb67d64d3eb187d72ce9c2b9c7ba23f1964619f3ede9faaa', PRE_FIX_GATE_SHA256.encode()),
                (b'922d6f6d8f05b14cc9e14205d4b36753cb22ce57bd57c19131e0c726584ab45a', b'7ff1ba664b4225f92c298ba26da1a83c6a642896a787ee24d781990d1b830a0c'),
                (b'13464f9d7f7ffea6ee313e0ca2bd7f21c2fec43515166de2e8d967bb1f7fa7d9', b'b75586c8bfceeb8868ab4d450b6ed73e38ba2271b2e89c0576cab574d8771c23'),
                (b'f8eb79fa5fe3e7dc18f22240e2ac758a9dc106d9e52d4dabb5bf14b988d19578', b'9b1719837e15e9a90f6c6760c1c7ee4b1f33916487ecdb17dbebf8435fa91ab9'),
                (b'9b1719837e15e9a90f6c6760c1c7ee4b1f33916487ecdb17dbebf8435fa91ab9', b'da37084fab46e56be018ec56ed11c131e5143839231ad42ee8d5b2053ecc3d6e'),
                (b'7ff1ba664b4225f92c298ba26da1a83c6a642896a787ee24d781990d1b830a0c', b'8155628826714575479b6a067bca5b4807677fd973ec87abd63319393231da68'),
                (b'4878f556ba2fdfb7410dcc4fdb21050122854b50ae341bcf5da9fbce0a4b7e63', b'247dc56d4705293c0ec072f7700fdfbfd2233700e1f6c3b5fe209ea8488b4780'),
                (b'09e0ab9f1cd6056b18f7cdd931661360cd5ed319cc2b5b4dec536c1ca9bf6269', b'6557514513b96409018a5c1456e9eb06ce93ed0d62c929846e3ea655c0ef37fa'),
                (b'9e5127fad5501ca1abae10e08cbc86339b9e9c067f0ce99538681e86d1f5959a', b'73dfcf92c4d16bb4dbbcbe445961bd7f518751a4ec97ccc30b858c0db05b73ad'),
                (b'e2b31f3cbeac19b9d6dabf37c73c9a3eb3ef89f38eb603088163fcea3a6e82f3', b'6557514513b96409018a5c1456e9eb06ce93ed0d62c929846e3ea655c0ef37fa'),
                (b'b75586c8bfceeb8868ab4d450b6ed73e38ba2271b2e89c0576cab574d8771c23', b'b303509c59f42af4b8806f1a42326b298771e57714d2716ebc490fff99b14ff8'),
                (b'a06667d18679a6b8014e5bd6531f0422db1a242c78632fee5b9df71f5db84ce3', b'67f26fa5fccf740a5a7eea5f22781870b8cf90ba36cb0ff518e980b0fed8dbe6'),
                (b'e28faad558f440fafc455b80dd3875f6ff6d475bfbe44def8e2411c26d1338fe', b'004fb9d786ba976b10236e87fd1f402e77ced993975b4629bd9b10563e056d61'),
                (b'906b45233b3a0ccdda09ae62b1b72d32539811dbc5576428ad2ded0b105075e8', b'b08feef05c975762a1912721edbef712caaa74bcb2582b5edc399606ac657bce'),
                (b'cd4b28168a278a53223e8fbc3ee00dc2b03dda2f38a699215fb3a3f96e3640a3', b'6ecbba0380aace10bd2bc9c24e35df094f0c28401ed4b11191d88dc004f58deb'),
                (b'a74e3785260b7be3bc76b7f6b15b37f41ba9c0399f79253ece7deea2e018106d', b'8b26193f746d6fa05c372dc491c9e131579012d41d52bafbd04d9222a21725c0'),
                (b'b303509c59f42af4b8806f1a42326b298771e57714d2716ebc490fff99b14ff8', b'c0709433f44da3b1b9a71fee36c71e83174cef01089e944b9ea8ff149962dc34'),
        ):
            previous = previous.replace(updated, original, 1)
        # 本批新增的是日结要求反例，不改变旧考核池；文件指纹仍由自检确认。
        case_files = (
            ('发送闸门/回归/坏-RQ-小结未经另条审查.md', '5529d9a2b692e7da4869a14109f65f79e0c1c1d60cb6f21b9e98fb388aee1104'),
            ('发送闸门/回归/坏-RQ-小结缺具体总结.md', 'e293218945c4e626e74aa3fdcdd29b63d0b6371c9f56e04ea0ac32cd8732712c'),
            ('发送闸门/回归/坏-RQ-手机可读核对.md', '4044f96e4b45659d25a07025645655211d842080f6d795c99f80e464ffd2be34'),
            ('发送闸门/回归/坏-RQ-手机行内源码外露.md', 'b7d42c69789859c22fdb5b0d58f0e8139fef5ea06310a4ffee951f34c9ad5e52'),
            ('发送闸门/回归/坏-RQ-接手未核先小结.md', '19d4bb5030dd5d30efe2c8306dbf4e11d198ee34a2629f26a86d888add57db7d'),
            ('发送闸门/回归/坏-RQ-正文不是整页图片.md', '0ad3fd6640c9ea2f6cfdbdcff0ffae51032ca29cab1dd4244ab50ab579aabeee'),
            ('发送闸门/回归/坏-RQ-正文提前发小结.md', 'ec5205664d0aeb8667036588b026085bf468fcf74a287592a610d869e36031bd'),
            ('发送闸门/回归/坏-RQ-讲解缺承上段首.md', 'ca00b0d3b9011a5711dc6c76cd33ddfcacf93dae558de31c5d019b22790e5a8c'),
            ('发送闸门/回归/坏-RQ-重发误编新号.md', '2e6a60321475983f1ce290019312096e88fd839855b7d27422a1bac565152d92'),
        )
        index = json.loads(previous)
        if all(index.get(path) == digest for path, digest in case_files):
            for path, _ in case_files:
                del index[path]
            previous = (json.dumps(index, ensure_ascii=False, indent=1) + '\n').encode()
        if sha256(previous) == PRE_FIX_BASELINE_SHA256:
            return previous
    return baseline_bytes


INTAKE_DISPLAY_PATCH = 'f0e1613b758bdd6b11eb6708cf48245bbac00330f403ee9c23f88eb20a276fac'


@lru_cache(maxsize=4)
def intake_display_teaching_baseline(baseline_bytes):
    """本次接手提示修正没有改变讲解、净题和核答的审查。只识别这一份完整程序及清单。"""
    source = (ROOT / '发送闸门.py').read_bytes()
    marker = f"INTAKE_DISPLAY_PATCH = '{INTAKE_DISPLAY_PATCH}'".encode()
    normalized = source.replace(marker, b"INTAKE_DISPLAY_PATCH = '" + b'0' * 64 + b"'", 1)
    if (sha256(normalized) == INTAKE_DISPLAY_PATCH
            and sha256((ROOT / '协作同步.py').read_bytes()) == '3f65a37883c5f98e3c4cc7e335192b71443187c29918e64c558d977f0ad992d1'
            and b'3f65a37883c5f98e3c4cc7e335192b71443187c29918e64c558d977f0ad992d1' in baseline_bytes):
        previous = baseline_bytes.replace(sha256(source).encode(),
            b'df83869a2d691e047908691f43a0e7a01b1ba36c4396638cae0d56ad27d325ce', 1)
        previous = previous.replace(b'3f65a37883c5f98e3c4cc7e335192b71443187c29918e64c558d977f0ad992d1',
            b'5326229e435fa62078765c5de8e21b5185de6b9bee49dd293b7b68bfd264cb88', 1)
        if sha256(previous) == 'a030faacf6c20ce36851c4f3f54b030eec3721ecbc3337499c39f5797b8834cb':
            return previous
    return baseline_bytes


EXAM31_GATE = 'a7caedf3c33828817e0a0792d6b7cfb3ba3d5ed3b0324cdbcaa7ef9b25d59ff2'


# 仅教师命令和只读提示改变时，恢复 bbb6f916 的清单，继续用原来的考核更正规则逐题判断。
TEACHER_GATE_SHA256 = 'c17df5d94ecd6328ef2242032d6f1efe12b20eba57aa4c5beb099b3cdc17b007'
TEACHER_MODULE_SHA256 = '1b30e6189ea7a1ec9c2a67d8e6a60e0ca9c7bdfcad0e6a51650dc03c4180cce1'
PRE_TEACHER_GATE_SHA256 = 'f175908f24afde5970a8faf5a90565d925668b605ef1977b0eed0d1d442632b5'


EXAM_CITATION_POLICY = '思路引文第1版'
EXAM_CITATION_GATE_SHA256 = '7828959ebe84e3ba588ca22043659614b481b6c10ad37d63f6c462a5dbea1ea0'
PRE_EXAM_CITATION_GATE_SHA256 = '3842700e511ba1cec32b04151be97ab20068ba1eddfe332b37cd93722fc35b1c'
PRE_EXAM_CITATION_BASELINE_SHA256 = 'a2694b38de6b4c632e07fadeb87f2e83dddb918c3b7abe9c929db2d9e8735989'


ANSWER_SLOT_GATE_SHA256 = 'c8fa25cee311fe7ca1ef7c629f26b5dc0b344859113d41212142f11cc64a1c1a'
ORIGINAL_STEM_GATE_SHA256 = 'b6fb8f1e127e0be6372a5e0da09c842bc3b420627dda736c949ebe8034314db7'
ANSWER_SLOT_SOURCE_SHA256 = 'ba34b23324bcc9c02cba35108db50a9ec4361a5d78e47ef98e833ccb0c616ae2'
PRE_ANSWER_SLOT_GATE_SHA256 = 'feb463d1c807e0fe58f8d097d6ae3b5767afefc2a1a8165126a3eb3fefd237ae'
PRE_ANSWER_SLOT_BASELINE_SHA256 = '8444c47c4af6e55ae34185f6285447d3e9ba8bd73c4f717c3a5011b9806397d1'


def original_stem_gate_signed(source):
    for name, digest in (('ANSWER_SLOT_GATE_SHA256', ANSWER_SLOT_GATE_SHA256),
                         ('ORIGINAL_STEM_GATE_SHA256', ORIGINAL_STEM_GATE_SHA256)):
        marker = f"{name} = '{digest}'".encode()
        normalized = source.replace(marker, f"{name} = '".encode() + b'0' * 64 + b"'", 1)
        if sha256(normalized) == digest:
            return True
    return False


def original_stem_previous_baseline(source, baseline):
    # 这两版只改变指定题干记号的定界符对照。待发字节与考核不变。
    if original_stem_gate_signed(source):
        for gate_hash in (sha256(source), ANSWER_SLOT_SOURCE_SHA256):
            previous = baseline.replace(gate_hash.encode(), PRE_ANSWER_SLOT_GATE_SHA256.encode(), 1)
            if sha256(previous) == PRE_ANSWER_SLOT_BASELINE_SHA256:
                return previous
    return baseline


def exam_citation_signed(source):
    marker = f"EXAM_CITATION_GATE_SHA256 = '{EXAM_CITATION_GATE_SHA256}'".encode()
    normalized = source.replace(marker, b"EXAM_CITATION_GATE_SHA256 = '" + b'0' * 64 + b"'", 1)
    return sha256(normalized) == EXAM_CITATION_GATE_SHA256 or original_stem_gate_signed(source)


@lru_cache(maxsize=4)
def current_exam_citation_bundle(source, baseline):
    if not exam_citation_signed(source):
        return None
    gate_hash = sha256(source)
    if original_stem_gate_signed(source):
        baseline = original_stem_previous_baseline(source, baseline)
        gate_hash = PRE_ANSWER_SLOT_GATE_SHA256
    previous = baseline.replace(gate_hash.encode(), PRE_EXAM_CITATION_GATE_SHA256.encode(), 1)
    if previous != baseline and sha256(previous) == PRE_EXAM_CITATION_BASELINE_SHA256:
        return previous
    return None


def current_exam_citation():
    return current_exam_citation_bundle((ROOT / '发送闸门.py').read_bytes(),
                                        RULE_FILE_BASELINE.read_bytes()) is not None


def teacher_previous_baseline(source, baseline_bytes):
    marker = f"TEACHER_GATE_SHA256 = '{TEACHER_GATE_SHA256}'".encode()
    normalized = source.replace(marker, b"TEACHER_GATE_SHA256 = '" + b'0' * 64 + b"'", 1)
    module = ROOT / '工具/主控指令.py'
    gate_hash = sha256(source)
    if sha256(normalized) != TEACHER_GATE_SHA256:
        if not exam_citation_signed(source):
            return None
        baseline_bytes = current_exam_citation_bundle(source, baseline_bytes) or baseline_bytes
        gate_hash = PRE_EXAM_CITATION_GATE_SHA256
    if not module.is_file() or sha256(module.read_bytes()) != TEACHER_MODULE_SHA256:
        return None
    # 已保存的两版清单仍交原考核更正逻辑验证；其余输入必须能逐字节复原本批之前的整份清单。
    previous_hash = 'be8896c3d466d31024305b9d14316e4382252a948a6c157570e5828ac142adb5'
    if sha256(baseline_bytes) in (previous_hash, '50a3975af4924baac76297a9e8fe701389f0e28388813c478d791ef10f566d13'):
        return baseline_bytes
    line = f' "工具/主控指令.py": "{TEACHER_MODULE_SHA256}",\n'.encode()
    following = ' "工具/仓库续接核验.py":'.encode()
    if line + following not in baseline_bytes:
        return None
    previous = baseline_bytes.replace(line + following, following, 1).replace(
        gate_hash.encode(), PRE_TEACHER_GATE_SHA256.encode(), 1)
    return previous if sha256(previous) == previous_hash else None


@lru_cache(maxsize=4)
def exam31_previous_bundle(rules_bytes, baseline_bytes):
    """仅对这次考核更正沿用教学规则版本；考卷是否等价另按抽到的两题核对。"""
    if sha256(rules_bytes) != 'bfa6ca6dd706ba451e4460d9fc5b93822b97f8089cef9c1df029adf7fa5ef234':
        return None
    source = (ROOT / '发送闸门.py').read_bytes()
    marker = f"EXAM31_GATE = '{EXAM31_GATE}'".encode()
    normalized = source.replace(marker, b"EXAM31_GATE = '" + b'0' * 64 + b"'", 1)
    gate_hash = sha256(source)
    if sha256(normalized) != EXAM31_GATE:
        baseline_bytes = teacher_previous_baseline(source, baseline_bytes)
        if baseline_bytes is None:
            return None
        gate_hash = PRE_TEACHER_GATE_SHA256
    original_baseline = baseline_bytes.replace(gate_hash.encode(),
        b'9c3b536afd7ea5fc570085bcb780fdd1d4597c29795ea77105acfab33410fa83', 1)
    if sha256(baseline_bytes) == '50a3975af4924baac76297a9e8fe701389f0e28388813c478d791ef10f566d13':
        original_baseline = original_baseline.replace(
            b'3368f38f1d0f0efdd1c6093a0bd3ec8ca9d3b4fdbf944efc7881422f2b5a8132', b'9c3b536afd7ea5fc570085bcb780fdd1d4597c29795ea77105acfab33410fa83', 1)
    original_baseline = original_baseline.replace(sha256(rules_bytes).encode(),
        b'ea0a169f8b0420a1c550ce15433f8e2ef8871d5741c76695a540d48528dcd5f8', 1)
    if sha256(original_baseline) != 'a839ca8a1f495ade574dd2771de4982ecd41ee3f56ec05a6816d81bb866585eb':
        return None
    previous = json.loads(rules_bytes)
    new = previous['考核池'].pop()
    del previous['考核锚点指纹'][new]
    del previous['考核样例更正']['坏-S14-操作无目的.md']
    original_rules = (json.dumps(previous, ensure_ascii=False, indent=1) + '\n').encode()
    if sha256(original_rules) != 'ea0a169f8b0420a1c550ce15433f8e2ef8871d5741c76695a540d48528dcd5f8':
        return None
    return original_rules, original_baseline


def version_digest(rules_bytes, terms_bytes, baseline_bytes, extra, typ=None):
    baseline_bytes = original_stem_previous_baseline((ROOT / '发送闸门.py').read_bytes(), baseline_bytes)
    previous = exam31_previous_bundle(rules_bytes, baseline_bytes)
    if previous:
        rules_bytes, baseline_bytes = previous
    if typ is not None and extra:
        # 先按与授课相同的规则解析替换和旧项迁移，再对本类型有效的条文取指纹。
        # 旧要求可能无编号，运行时审查清单中的 N 编号也必须一致。
        rl = parse_rules(rules_bytes)
        def visible(requirements):
            result = []
            for i, req in enumerate(active_requirements({'新要求': requirements}, rl), 1):
                if req.get('适用') is not None and typ not in req['适用']:
                    continue
                result.append([req.get('编号', f'N{i:02d}'), req.get('要求', req.get('原话', '')),
                               req.get('禁用', []), req.get('必含', [])])
            return result
        selected = visible(extra)
        extra = [] if selected == visible([]) else {'本类有效条文': selected}
    requirements = json.dumps(extra or [], ensure_ascii=False, sort_keys=True).encode()
    if typ in ('讲解', '净题', '核答'):
        baseline_bytes = intake_display_teaching_baseline(baseline_bytes)
    baseline = review_baseline_bytes(baseline_bytes)
    if sha256(baseline) == PRE_FIX_BASELINE_SHA256:
        if sha256(rules_bytes) == '09e0ab9f1cd6056b18f7cdd931661360cd5ed319cc2b5b4dec536c1ca9bf6269':
            # 同一要求从本课会话写回规则，历史签收仍核当时的登记前缀。
            message_rules = copy.deepcopy(parse_rules(rules_bytes))
            for key in ('节·进度说明·2026-11-23｜第3天续课最新停点', '节·三方卡点逐项闭环表·2026-11-23｜第3天续课取证', '节·讲课框架·课中新增要求的日结落实'):
                del message_rules['对照'][key]
            del message_rules['课堂新增要求']
            rules_bytes = (json.dumps(message_rules, ensure_ascii=False, indent=1) + '\n').encode()
        elif sha256(rules_bytes) == 'e2b31f3cbeac19b9d6dabf37c73c9a3eb3ef89f38eb603088163fcea3a6e82f3':
            message_rules = copy.deepcopy(parse_rules(rules_bytes))
            for key in ('节·进度说明·2026-11-23｜第3天续课最新停点', '节·三方卡点逐项闭环表·2026-11-23｜第3天续课取证'):
                del message_rules['对照'][key]
            rules_bytes = (json.dumps(message_rules, ensure_ascii=False, indent=1) + '\n').encode()
        if sha256(terms_bytes) == '4878f556ba2fdfb7410dcc4fdb21050122854b50ae341bcf5da9fbce0a4b7e63':
            terms_bytes = terms_bytes.replace(', "已讲": [3]'.encode(), b'')
    return sha256(b'\0'.join((rules_bytes, terms_bytes, baseline, requirements)))[:16]


def compatible_version(digest, extra, typ, rule_bytes=None):
    """旧回执绑定了当时所有要求。只接受可核回的前缀，且该类型当时和现在义务完全一致。"""
    if rule_bytes is None:
        rule_bytes = (RULES.read_bytes(), TERMS.read_bytes(), RULE_FILE_BASELINE.read_bytes())
    current = version_digest(*rule_bytes, extra, typ)
    if digest == current:
        return True
    if typ is None:
        return False
    pending = extra or []
    for n in range(len(pending), -1, -1):
        original = pending[:n]
        if version_digest(*rule_bytes, original) == digest:
            return version_digest(*rule_bytes, original, typ) == current
    return False


def receipt_version(path, extra, typ, actor=None):
    current = rules_version(extra, typ)
    recorded = {load_json(f, {}).get('规则版本') for f in review_files(path, actor=actor)}
    if current in recorded:
        return current
    for version in sorted(v for v in recorded if isinstance(v, str)):
        if compatible_version(version, extra, typ):
            return version
    return current


def current_package_base(seal, extra):
    version = seal.get('规则版本')
    if version == rules_version():
        return True
    if not seal.get('成品') or any('规则版本' in item for item in seal['成品']):
        return False
    # 老格式整包只有一个版本。只接受用当前基础文件和真实课中要求前缀能重算的包。
    pending = extra or []
    return any(rules_version(pending[:n]) == version for n in range(len(pending), -1, -1))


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


# 单独的行名分式有分母。检查它是否悬空；真正没有标除数的竖式由下方另一项核。
ROW_FRACTION = re.compile(
    r'\\(?:[dt]?frac)\s*\{\s*(?:[Rr]_\s*(?:\{\d+\}|\d+)|\\text\s*\{第[^{}]+行\})\s*\}'
    r'\s*\{[^{}]+\}')
ROW_STEP_BOUNDARY = re.compile(r'(?m)^(?:【[^】\n]+】|#{1,6} |第[一二三四五六七八九十\d]+步)')
ROW_VALUES = (
    r'\\begin\{(?:[pbBvV]?matrix|array)\}|'
    r'[（(]\s*(?:[+−\-]?[0-9A-Za-z]|\\[a-z]+)[^()（）,，。\n]*[,，][^()（）。\n]+[)）]|'
    r'[+−\-]?\d+\s*[,，、和与]\s*[+−\-]?\d+')
ROW_NAME = r'第\s*[一二三四五六七八九十\d]+\s*行|[Rr]_\s*(?:\{\d+\}|\d+)'
ROW_LINK = r'[^。！？；;\n]{0,28}?(?:[：:]?\s*)(?:' + ROW_VALUES + ')'
ROW_INPUT = re.compile('(?:原行|原来.{0,6}行|' + ROW_NAME + ')' + ROW_LINK)
ROW_RESULT = re.compile('(?:新行|得到|结果|商为|' + ROW_NAME + ')' + ROW_LINK)


def orphan_row_fraction(body):
    if 'frac' not in body:
        return False
    for section in ROW_STEP_BOUNDARY.split(body):
        for formula in MATH_RE.finditer(section):
            token = formula[0]
            border = 1 if token.startswith('$') and not token.startswith('$$') else 2
            expression = token[border:-border]
            fraction = ROW_FRACTION.search(expression)
            if not fraction:
                continue
            # 同一算式里的等号两侧可以直接交代行值，正文须明确把各值联系到原行与新行。
            lhs, rhs = expression[:fraction.start()], expression[fraction.end():]
            source = ROW_INPUT.search(section[:formula.start()]) or re.search(ROW_VALUES, lhs)
            result = ROW_RESULT.search(section[formula.end():]) or re.search(ROW_VALUES, rhs)
            if not source or not result:
                return True
    return False


ROW_OP_RE = re.compile(r'(R_?\{?\d\}?\s*[+\-−]|r_?\{?\d\}?\s*[+\-−]|C_?\{?\d\}?\s*[+\-−]|c_?\{?\d\}?\s*[+\-−]|'
                       r'第[一二三四1-4]行[加减]|第[一二三四1-4]列[加减]|行倍加|列倍加|交换第|R_?\{?\d\}?\s*\\leftrightarrow|'
                       r'[RrCc]_?\{?\d\}?\s*(?:\\div|÷)|整[行列]除以|'
                       r'(?:第[一二三四五六七八九十百\d]+|这|该|整)[行列](?:中|里)?的?每(?:一)?格(?:都)?除以)')
SO_RE = re.compile(r'(所以|因此|故|于是|从而|可得|得到|推出|\\Rightarrow|⇒)')


INTAKE_READ = {'新会话': '已读课前必读', '固定会话换端': '已核简报及变更规则'}
INTAKE_EFFORT = ('低', '中', '高', '极高', '最高', '超高')
MODEL_NAME = r'(?:GPT[- ]?\d+(?:\.\d+)*(?:[- ](?:Astra|Sol|Terra|Luna|Pro|Codex))?|Claude[- ](?:Opus|Sonnet|Haiku)[- ]\d+(?:\.\d+)*)'
INTAKE_FORMAT = re.compile(
    rf'确认码：(?P<码>[0-9a-f]{{8}})\n第(?P<天>\d+)天(?:｜实际日期：(?P<日期>\d{{4}}-\d{{2}}-\d{{2}}))?｜恢复位置：(?P<位置>[^\s｜]+)\n'
    r'(?:本课接续：(?P<接续>[^\n]+)\n)?'
    r'本会话类型：(?P<会话>新会话|固定会话换端)｜读取状态：(?P<读取>已读课前必读|已核简报及变更规则)\n'
    rf'本端主讲模型：(?P<模型>{MODEL_NAME})｜推理强度：(?P<强度>{"|".join(INTAKE_EFFORT)})\n'
    r'需读改动的规则文件：(?P<变更>[^\n]+)\n闸门：自检通过｜课前有效成品：(?P<成品>\d+)条\n'
    r'昨日改进：共(?P<总数>\d+)条，已落实(?P<落实>\d+)条，未落实(?P<未落实>\d+)条',
    re.IGNORECASE)


def intake_progress(state, day, saved_event, events):
    """从本轮放行和真实课堂阶段取得续接动作；归档的旧轮次不抵扣。"""
    active = state if state and state.get('天') == day and state.get('已开课') else {}
    last = next((e for e in reversed(active.get('放行', [])) if e.get('类型') in TEACHING_TYPES), None)
    if not last:
        return active.get('恢复事件') or saved_event, '本轮尚无教学放行，按恢复位置接续。'
    where = active.get('位置') or {}
    event = where.get('事件') or active.get('恢复事件') or saved_event
    seg = where.get('段')
    stage = active.get('阶段')
    prefix = f'上次教学放行第{classroom_number(last)}条（{last["类型"]}）。'
    request = system_task().get('pendingClassroomReissue') or {}
    if outstanding_reissue(active, request):
        return event, prefix + f'当前第{seg}段，等学生明确要求后原号重发第{request["number"]}条，再等学生作答。'
    reissue = pending_mobile_reissue(active)
    if reissue:
        return event, prefix + f'当前第{seg}段，手机显示曾中断。先从第{reissue}条开头原号重发，再等待作答。'
    closing = any(row['id'] == event and row.get('kind') == 'closing' for row in events)
    if last['类型'] == '收口' and (day < 3 or closing and active.get('事件已完成', {}).get(event)):
        return event, prefix + '本轮已收口，先按日结核对停点。'
    summary = active.get('待发小结')
    if summary and stage in ('段完', '待续讲'):
        return event, prefix + f'当前第{seg}段，等学生回复“继续”后单独发小结和段尾。'
    waiting = {'待提交':'等待作答提交', '待重做':'等待重新作答', '已交待核':'实际原答已核，接下来取本段规范答卷', '待续讲':'继续本段讲解',
               '搁置':'已按用户授权搁置未完，按17天应试日表接续'}
    if stage in waiting and seg:
        return event, prefix + f'当前第{seg}段，{waiting[stage]}。'
    if stage == '段完' and seg:
        if closing:
            cards, _ = signal_ranges(day)
            if cards and seg >= len(cards) and not active.get('事件已完成', {}).get(event):
                return event, prefix + '本日辨信号题已核完，按今天实际完成的范围当场收口。'
        if not active.get('事件已完成', {}).get(event):
            return event, prefix + f'下一教学段为本事件第{seg + 1}段。'
        for i, item in enumerate(events):
            if item['id'] == event:
                following = events[i + 1:]
                if not following:
                    return event, prefix + '本日日表已到末项，先核日结。'
                nxt = following[0]
                if nxt.get('kind') in ('repair','buffer'):
                    return nxt['id'], prefix + '下一日表项为补救或机动，先核适用条件。'
                label = '复验净题' if nxt.get('kind') == 'retest' else '教学事件'
                return nxt['id'], prefix + f'下一项为{label}（{nxt["id"]}）。'
    return event, prefix + '当前教学段的后续动作须先核对课堂停点。'


def require_current_intake_progress(current):
    from 开课简报 import context
    _, _, saved, day = context()
    state = current_session()
    events = day_events(day) if day < 31 and state and state.get('天') == day else []
    pos, note = intake_progress(state, day, saved, events)
    if (current.get('天'), current.get('位置'), current.get('接续')) != (day, pos, note):
        raise SystemExit('接手凭据与当前课堂停点不一致，请用 协作同步.py card --actor 本端 刷新简报后重新核稿。')


def intake_file():
    import 协作同步 as sync
    return sync.SESSION_FILE.with_name('math2-intake.json')


def intake_count(day, actor):
    seal = active_seal(PREP_DIR / f'第{int(day):02d}天', actor)
    session = load_session(int(day)) or {}
    if (seal.get('全部通过') is not True or seal.get('审查负责端') != actor
            or not current_package_base(seal, session.get('新要求'))):
        return 0
    directory = PREP_DIR / f'第{int(day):02d}天'
    files = package_files(directory)
    if [path.relative_to(directory).as_posix() for path in files] != [item['文件'] for item in seal['成品']]:
        return 0
    valid = 0
    for path, item in zip(files, seal['成品']):
        raw = path.read_text(encoding='utf-8')
        typ = parse_draft(raw)[0].get('类型')
        version = item.get('规则版本', seal['规则版本'])
        if (not item.get('通过') or sha256(raw.encode()) != item.get('哈希') or typ != item.get('类型')
                or binding_problems(path, item.get('审查绑定'), version, actor)):
            return 0
        if compatible_version(version, session.get('新要求'), typ):
            valid += 1
    return valid


def is_intake(header, body):
    return header.get('类型') == '事务' and (header.get('用途') == '接手报告' or '确认码' in body
                                        or '本会话类型' in body or '本端主讲模型' in body)


def intake_problems(header, body, current=None):
    match = INTAKE_FORMAT.fullmatch(body.strip())
    if not match:
        return ['接手报告须用完整字段并提供本人实际模型与强度；确认码须原样连写。可运行 接手报告模板。']
    v = match.groupdict()
    if (header.get('事件') or header.get('原题') or header.get('段') or
            str(header.get('天')) != v['天'] or INTAKE_READ[v['会话']] != v['读取']):
        return ['接手报告的课次、读取状态或事务头部不符']
    if int(v['总数']) != int(v['落实']) + int(v['未落实']):
        return ['昨日改进的总数与已落实、未落实之和不等']
    if current:
        actor = current.get('端', '')
        if not v['模型'].lower().startswith(actor.lower()):
            return ['本人主讲模型与本次负责端不符']
        expected = {k: str(current.get(k, '')) for k in ('码', '天', '位置', '变更')}
        for k in ('日期', '接续'):
            if k in current:
                expected[k] = current[k]
        expected['成品'] = str(current['成品']) if '成品' in current else str(intake_count(v['天'], actor))
        if any(v[k] != value for k, value in expected.items()):
            return ['确认码、课次、实际日期、恢复位置、本课接续、需读改动或有效成品数与本次接手不符']
    return []


def intake_template(args):
    current = load_json(intake_file())
    if not current:
        raise SystemExit('本检出须先运行 协作同步.py start --actor 本端，取得本次接手简报。')
    require_current_intake_progress(current)
    day = int(current['天'])
    current['日期'] = now()[:10]
    body = (f'确认码：{current["码"]}\n第{day}天｜实际日期：{current["日期"]}｜恢复位置：{current["位置"]}\n'
            f'本课接续：{current["接续"]}\n'
            f'本会话类型：{args.会话类型}｜读取状态：{INTAKE_READ[args.会话类型]}\n'
            f'本端主讲模型：{args.模型}｜推理强度：{args.强度}\n需读改动的规则文件：{current["变更"]}\n'
            f'闸门：自检通过｜课前有效成品：{intake_count(day,current["端"])}条\n'
            f'昨日改进：共{args.昨日共}条，已落实{args.已落实}条，未落实{args.昨日共-args.已落实}条')
    problems = intake_problems({'类型':'事务','天':day},body,current)
    if problems:
        raise SystemExit('；'.join(problems))
    print(f'---\n类型：事务\n用途：接手报告\n天：{day}\n---\n{body}')


def require_intake():
    current = load_json(intake_file())
    if not current:
        raise SystemExit('本检出缺本次接手简报；新检出用 start --actor 本端，已持权且有未存草稿的旧检出用 card --actor 本端，再核接手报告。')
    path = ROOT / current.get('草稿', '')
    if not path.is_file() or sha256(path.read_bytes()) != current.get('草稿哈希'):
        raise SystemExit('本次接手报告尚未核准：先核对应本次简报、本人模型和强度的事务草稿。')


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

    # 只核完整正文。引用、纠错、不同类型或另一教学任务均留给各自的审查。
    body_key = sha256(body.rstrip('\r\n').encode())
    proven = rl.get('已核错稿', {}).get(body_key)
    if proven and typ == proven['类型'] and all(header.get(k) == v for k, v in proven.get('教学头', {}).items()):
        R.add('闸S47', '、'.join(proven['条目']) + '：' + proven['原因'])

    if is_intake(header, body):
        for msg in intake_problems(header, body, ctx.get('接手简报')):
            R.add('闸S46', msg)
        return R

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
    if any(has_math_source(MATH_RE.sub('', part)) for kind, part in delivery_plan(body) if kind == '文字'):
        R.add('闸F17', '正文有裸 TeX 或未配对的公式定界符。请将每个公式写完整，不能跨图')

    # 课中新要求与已写回的跨课次要求共用这条检查路径。
    for req in active_requirements(state, rl):
        name = req.get('编号') or req.get('原话', '')
        if req.get('适用') is not None and typ not in req['适用']:
            continue
        for w in req.get('禁用', []):
            if w and w in body:
                R.add('闸S23', f'违反课堂要求 {name}：出现了“{w}”')
        for w in req.get('必含', []):
            if (req.get('适用') is not None or typ in ('讲解', '重讲', '开场')) and w and w not in body:
                R.add('闸S23', f'违反课堂要求 {name}：缺“{w}”')

    if typ == '事务':
        if spans or '$' in body or any(s not in ('段首', '正文') for s, _, _ in secs):
            R.add('闸S00', '“事务”只用于日号核对、授课权等非教学话；含公式或分节的讲课内容必须按教学类型过闸')
        if any(header.get(k) for k in ('事件', '段', '原题', '段名')):
            R.add('闸S00', '“事务”不写事件、段、原题：它不推进课堂，也不算任何事件的过闸')
        opened = (ctx.get('state') or {}).get('已开课')
        stage = (ctx.get('state') or {}).get('阶段')
        help_requested = header.get('用途') == '重发口令说明'
        help_ok = reissue_help_matches(state, header, body) if help_requested else False
        if help_requested and not help_ok:
            R.add('闸S00', '重发口令说明须对应本段尚未识别的学生原话，只能发送本次原号的固定提示。')
        rest_ = re.sub(r'稍等一下|稍等|收到|好的|请拍照发我|拍好照片发我就行|我在|我看一下你的照片|我看一下照片|我看一下', '', body)
        if not help_ok and stage in ('待提交', '待重做') and (rest_ == body or re.sub(r'[\s，。！!、,.]', '', rest_)):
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
    signal = current_signal_scope(header, ctx.get('events', []))
    modern_scope = ctx.get('全日流程', False)
    if stems and typ in ('讲解', '重讲', '净题', '核答', '答疑'):
        idx = ctx['problems']
        for pid in split_items(stems):
            base = re.sub(r'-(WHOLE|P\d+)$', '', pid)
            p = idx.get(base)
            if not p:
                R.add('闸S03', f'原题 {pid} 在题面索引里找不到')
                continue
            required, siblings = question_scope(p['stem'], pid, not modern_scope or signal == pid)
            must_quote = typ in ('讲解', '重讲', '净题')
            if must_quote and not original_stem_matches(base, required, norm(body)):
                R.add('闸S03', f'{pid} 题干不是完整原文（不删、不缩写、不改写、不换数字）')
            if any(_ckey(other) in _ckey(body) for other in siblings):
                R.add('闸S03', f'{pid} 含本次未释放的其他原问')
            for op in p.get('options', []) if must_quote else ():
                if norm(op['text']) not in norm(body):
                    R.add('闸S03', f'{pid} 选项 {op["label"]} 缺或被改写')
            if must_quote and not re.search(r'20\d\d\s*年', body):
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
    if header.get('用途') == '续发小结' or (not separate_summary(state, typ)
            and typ in ('讲解', '重讲', '核答') and (has_section(secs, '小总结') or typ in ('讲解', '重讲'))):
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
            expected_labels = (expect,) if isinstance(expect, str) else expect
            if expected_labels and nxt and nxt not in expected_labels:
                R.add('闸S09', f'下一段应为“{expected_labels[0]}”（照备课包顺序），现写“{nxt}”')
    paper = section_text(secs, '规范答卷')
    ekind = next((e.get('kind') for e in (ctx.get('events') or []) if e.get('id') == header.get('事件')), '')
    # 复验只核学生交出的那一段、不给中间结果（复验净题原文），规范答卷与主法不强制，由审查判断（审计二第6条）
    if (typ == '核答' and header.get('原题') and header.get('下一步') not in ('等重做','接规范答卷')
            and not paper and ekind != 'retest' and not signal):
        R.add('闸S10', '讲题的核答要给规范答卷（J19）')
    if paper:
        for w in rl['答卷禁用讲解词']:
            if w in paper:
                R.add('闸S10', f'规范答卷里写了讲解性文字“{w}”；答卷按考场标准写')
        fin = header.get('最终答案', '')
        if fin and norm(paper).count(norm(fin)) > 2:
            R.add('闸S10', '规范答卷结论写了不止一次；一条线，结论只写一次')
    if typ == '净题' and header.get('自编') == '是' and not split_items(header.get('原题', [])) \
            and header.get('事件') in (ctx.get('应试事件') or []):
        for message in self_made_clean_problems(body, rl):
            R.add('闸S11', message)
    elif typ == '净题':
        extras = clean_extra(header, body, signal=signal, modern_scope=modern_scope)
        if extras:
            R.add('闸S11', '净题只许标准题面与作答要求，不许夹提示或新增讲法：' + '；'.join(extras[:3]))
        pids = split_items(header.get('原题', []))
        if not pids:
            R.add('闸S11', '净题头部要写“原题：题号”，程序据此核题干完整')
        if signal and norm(SIGNAL_REQUEST) not in norm(body):
            R.add('闸S11', '收口识别题须保留原来的完整交回问句')
        if signal and (part := re.search(r'-P(\d+)$', signal)):
            if _ckey(f'本次只识别第（{int(part[1])}）问。') not in _ckey(body):
                R.add('闸S11', '保留完整旧题的信号识别卡须明确只答指定小问')
        extra = norm(plain_text(body))
        for pid in pids:
            p = ctx['problems'].get(re.sub(r'-(WHOLE|P\d+)$', '', pid))
            if p:
                required, _ = question_scope(p['stem'], pid, not modern_scope or signal == pid)
                if required:
                    extra = extra.replace(norm(plain_text(required)), '')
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
        if header.get('用途') != '续发小结' and not re.search(r'回到[：:]', body.strip().splitlines()[-1] if body.strip() else ''):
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
        elif code == '无':
            # 2026-12-05 隔离演练：函数定义域等第1天基础题型不在主干方法表内，诊断核答无合法主法可填
            if header.get('原题'):
                R.add('闸S29', '带原题的讲题和核答必须写主干方法表里的主法编号，不能写“主法：无”')
            elif len(re.sub(r'\s', '', str(header.get('主法说明', '')))) < 8:
                R.add('闸S29', '“主法：无”只限主干方法表未收的题型：头部须写“主法说明”，说明表里没有哪一类、本稿按什么依据做')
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
        recent = body[max(0, m.start() - 850):m.start()]
        # 旧稿用显示公式、单列引导、图片顺序书写；只匹配紧邻的完整矩阵与“看图”。
        repeated_matrix = re.search(
            r'完整矩阵[^。\n]{0,16}[：:]\s*\\\[(?:(?!\\\]).){1,650}\\\]\s*看图[：:][^\n]{1,85}\s*$', recent, re.S)
        if repeated_matrix or any('$$' in l or '\\begin{' in l for l in prev2):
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
    if orphan_row_fraction(body):
        R.add('闸S41', '行名分式未交代原行或新行；请把原行、除数、结果写清')
    # 整行除法竖式的横线需表示具体除法；横线两边仅写原行和商时看不出除数。
    for diagram in re.finditer(r'\\begin\{array\}\{[clr|]+\}(.*?)\\end\{array\}', body, re.S):
        contents = diagram.group(1)
        before = body[max(0, diagram.start() - 400):diagram.start()]
        if (r'\hline' in contents and re.search(r'(?:每个数都除以|每格除以|各项同除).*?竖式[^。\n]{0,12}[：:]\s*(?:\\\[|\$\$)\s*$', before, re.S)
                and not re.search(r'\\div|÷|除以|除数', contents)):
            R.add('闸S41', '行除法竖式的横线上下只有原行和商；在竖式里标出除数')
            break
    for x in sentences(text):
        if '行' in x and re.search(r'减', x) and re.search(r'加上', x):
            R.add('闸S41', f'减法和加负数混在一句里说：“{x[:30]}”；先写要减去的完整倍数行，整排左侧写减号')
            break
    if re.search(r'累计|连续左乘|连乘起来', text) and not re.search(r'从\s*\$?E\$?\s*开始|从单位矩阵开始', body):
        R.add('闸S42', '要累计操作时，先写从E开始的完整过程，再说明E为什么能省去')
    if typ in ('讲解', '重讲'):
        early = section_text(secs, '思路') + section_text(secs, '段首') + section_text(secs, '接手')
        if EARLY_ANSWER.search(plain_text(early)):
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
            # “用第N天的甲，算乙”只回指甲。后半句若另标课次，由它自己的日期核对。
            attribution = s
            if re.search(r'用\s*$', s[:m.start()]) and re.match(r'\s*的', s[m.end():]):
                attribution = re.split(r'[，,；;]\s*(?=算|计算|求|检验|验证|核对|检查)', s[m.end():], maxsplit=1)[0]
            hit = detect_terms(attribution, tl['术语'])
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
    prog = check_progress(typ, header, secs, day, event, seg, state, ctx)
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

    return R


def needs_review(typ, state=None, *, package=False):
    """有日会话的事务会被编号。它与教学消息共用独审和重放；课前无编号事务按行政字段核。"""
    return typ in TEACHING_TYPES or typ == '事务' and (package or bool((state or {}).get('天')))


CLEAN_TITLE = re.compile(r'^(?:复验|练习|独立完成|题目|净题)?[：:]?\s*\d{4}年(?:数学二|数学（二）|数学\(二\))?第\d+题'
                         r'(?:[（(]第\d+天做过[）)])?[：:]?$')   # 括注只许“第N天做过”（审计五：标题括注夹提示）
CLEAN_HEADS = ('题目与条件', '题目', '作答要求')


def _ckey(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\\[()\[\]]|\$', '', s)
    return re.sub(r'[\s，。、；;：:！!？?“”"（）()·．.,—-]', '', s)


def clean_source(event):
    """取复验净题给学生的作答要求；带练习标题的取标题下方，直接以说明开篇的取原题标题之前。"""
    f = SYS / f'资料/教学备课母本/N1训练与补救/复验净题/{event}.md'
    if not event or not f.is_file():
        return ''
    text = f.read_text(encoding='utf-8-sig')
    sections = re.split(r'^# ([^\n]+)$', text, maxsplit=2, flags=re.M)
    if len(sections) == 1:
        return ''
    opening, first_title, first_section = sections[:3]
    # 三份完整复练以作答要求开篇，首个标题已经是原题。
    return opening if CLEAN_TITLE.fullmatch(first_title) else first_section


def question_scope(stem, pid, full_signal=False):
    """原卷共同题干和指定小问。公式内的括号不能充当小问编号。"""
    match = re.search(r'-P(\d+)$', pid)
    if not match or full_signal:
        return stem, ()
    prose = MATH_RE.sub(lambda m: ' ' * len(m.group(0)), stem)
    markers = list(re.finditer(r'（([ⅠⅡⅢⅣⅤⅥ1-6])）', prose))
    nums = {v: i + 1 for i, v in enumerate('ⅠⅡⅢⅣⅤⅥ')}
    indices = [nums.get(m[1], int(m[1]) if m[1].isascii() else 0) for m in markers]
    target = int(match[1])
    if not markers or indices != list(range(1, len(markers) + 1)) or target not in indices:
        return '', ()
    starts = [m.start() for m in markers] + [len(stem)]
    parts = [stem[a:b] for a, b in zip(starts, starts[1:])]
    siblings = [part[3:].strip() for i, part in enumerate(parts, 1) if i != target]
    return stem[:starts[0]].rstrip() + '\n' + parts[target - 1].strip(), tuple(s for s in siblings if _ckey(s))


def original_stem_matches(base, required, body_text):
    text = norm(required)
    if not text or text in body_text:
        return bool(text)

    # 只允许两道原题指定位置的短记号去定界符。题干仍完整匹配，选项另按原文核对。
    fragments = {
        'M2-2024-Q08': ('则$A=$（ ）。',),
        'M2-2018-Q08': ('设$A,B$为', '记$r(X)$为', '秩，$(X,Y)$表示'),
    }.get(base, ())
    if not fragments:
        return False

    pattern = re.escape(text)
    for fragment in fragments:
        original = norm(fragment)
        delimited = re.escape(original)
        plain = re.escape(original.replace('$', ''))
        pattern = pattern.replace(delimited, f'(?:{delimited}|{plain})', 1)
    return re.search(pattern, body_text) is not None


def current_signal_scope(header, events):
    event = next((e for e in events if e.get('id') == header.get('事件')), {})
    if event.get('kind') != 'closing':
        return None
    n = draft_slot(header)[1]
    text = str(header.get('天', ''))
    if not re.fullmatch(r'[1-9]\d*', text):
        return None
    ranges, _ = signal_ranges(int(text))
    return ranges[n - 1] if 0 < n <= len(ranges) and header.get('原题') == [ranges[n - 1]] else None


def self_made_clean_problems(body, rl):
    """17天调度的自编净题（诊断、独做、迁移）：只许“自编练习”标题行、题面和标准作答要求，不附图、不带提示词。"""
    out = []
    secs = sections(body)
    names = [name for name, _, value in secs if value.strip()]
    if names != ['题目', '作答要求']:
        out.append('自编净题只含【题目与条件】和【作答要求】两节')
    stem = [l.strip() for l in section_text(secs, '题目').splitlines() if l.strip()]
    if not stem or not stem[0].startswith('自编练习'):
        out.append('自编净题第一行写“自编练习。”，说明不是真题')
    allowed = {_ckey(x) for x in rl.get('净题标准要求', [])}
    for line in section_text(secs, '作答要求').splitlines():
        if line.strip() and _ckey(line) not in allowed:
            out.append('作答要求只用标准说法：' + line.strip()[:30])
    if IMG_RE.search(body):
        out.append('自编净题不附图')
    plain = norm(plain_text(body))
    for w in rl['净题禁用词']:
        if norm(w) in plain:
            out.append(f'净题里出现提示性的话“{w}”；交卷前只发题面和作答要求')
    return out


def clean_extra(header, body, *, signal=None, modern_scope=True):
    """净题里多出来的句子：不是中性标题、节名、原题题干与选项、标准作答要求（规则.json“净题标准要求”）
    或复验净题原文说明里的原句。返回这些句子；有就要审。"""
    remaining, figs = [], set()
    question_titles = set()
    probs = problem_index()
    for pid in split_items(header.get('原题', [])):
        p = probs.get(re.sub(r'-(WHOLE|P\d+)$', '', pid))
        if p:
            required, _ = question_scope(p['stem'], pid, not modern_scope or signal == pid)
            remaining.append(_ckey(required))
            remaining.extend(_ckey(op['text']) for op in p.get('options', []))
            identity = re.fullmatch(r'M2-(\d{4})-Q(\d+)(?:-.*)?', pid)
            if identity:
                question_titles.add((identity[1], int(identity[2])))
            figs |= {f.get('sha256') for f in p.get('figures', []) if f.get('sha256')}
    allowed = {_ckey(x) for x in rules().get('净题标准要求', [])}
    if signal:
        allowed.update(_ckey(x) for x in re.split(r'[。？]', SIGNAL_REQUEST) if _ckey(x))
        allowed.add(_ckey(SIGNAL_REQUEST))
        part = re.search(r'-P(\d+)$', signal)
        if part:
            allowed.add(_ckey(f'本次只识别第（{int(part[1])}）问。'))
    src = {_ckey(x) for x in re.split(r'[。；;！!]', clean_source(header.get('事件', ''))) if _ckey(x)}
    extra = []
    for m in IMG_RE.finditer(body):   # 图只许是这道题题面索引里登记的原题图（按 sha256 核，审计五：附别的题的图）
        cand = [ROOT / m.group(2), SYS / m.group(2)]
        f = next((c for c in cand if c.is_file()), None)
        if not f or sha256(f.read_bytes()) not in figs:
            extra.append('图：' + m.group(2))
    in_requirements = False
    for line in body.splitlines():
        l = re.sub(r'^#{1,6}\s*', '', line.strip())
        l = IMG_RE.sub('', l).strip()
        requirements = re.match(r'^(?:【作答要求】[：:]?|作答要求(?:[：:]|$))\s*', l)
        if requirements:
            in_requirements = True
            l = l[requirements.end():]
        hm = re.fullmatch(r'【([^】]{1,10})】[：:]?', l)
        if not l or (hm and hm.group(1) in CLEAN_HEADS):
            continue
        if CLEAN_TITLE.fullmatch(l):
            title = re.search(r'(\d{4})年.*?第(\d+)题', l)
            key = (title[1], int(title[2]))
            if key in question_titles:
                question_titles.remove(key)
                in_requirements = False
            continue
        l = re.sub(r'^[（(]?[A-D][)）.．、]\s*', '', l)
        k = _ckey(l)
        if not k:
            continue
        # 一段原题文字只使用一次；切开剩余两侧，以免跨越已用的选项再拼成提示。
        if not in_requirements:
            part = next((i for i, text in enumerate(remaining) if k in text), None)
            if part is not None:
                before, _, after = remaining[part].partition(k)
                remaining[part:part + 1] = [piece for piece in (before, after) if piece]
                continue
        l = re.sub(r'^(?:\d{1,2}[.、．]|[①-⑳])\s*', '', l)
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


def classroom_number(entry):
    return entry.get('课堂条号', entry['序号'])


def next_classroom_number(entries, header):
    if header.get('重发原条'):
        return int(header['重发原条'])
    # 旧版曾给“重新输出第N条”分配新号。保留原回执，分配后续条号时只计课堂内容。
    lessons = {}
    highest = 0
    for entry in entries:
        number = classroom_number(entry)
        where = (entry.get('事件'), str(entry.get('段')))
        if entry.get('类型') == '重讲' and '课堂条号' not in entry:
            requested = requested_classroom_number(entry)
            if requested and lessons.get(int(requested[1])) == where:
                continue
        if entry.get('类型') in ('讲解', '重讲'):
            lessons[number] = where
        highest = max(highest, number)
    return highest + 1


def requested_classroom_number(header):
    words = ' '.join(header.get('学生原话', []))
    action = r'(?:重发|重新输出|重新讲|重讲|重新发|重排|再发)'
    number = r'第\s*([1-9][0-9]*)\s*条'
    return (re.search(rf'{action}\s*{number}', words)
            or re.search(rf'{number}\s*(?:然后\s*)?{action}', words))


def explicit_reissue_request(header):
    """新发送只接受一句明确指令；已存流水的旧编号仍按当时规则回放。"""
    quotes = header.get('学生原话') or []
    if len(quotes) != 1:
        return None
    words = quotes[0].strip()
    action = r'(?:重发|重新输出|重新讲|重讲|重新发|重排|再发)'
    number = r'第\s*([1-9][0-9]*)\s*条'
    prefix = r'(?:(?:请你|请|你)\s*)?'
    end = r'\s*(?:吧)?[。！!]?'
    return (re.fullmatch(rf'{prefix}{action}\s*{number}{end}', words)
            or re.fullmatch(rf'{prefix}(?:把\s*|改改\s*)?{number}\s*(?:然后\s*)?{action}{end}', words))


def outstanding_reissue(state, request):
    """新版登记以本轮流水为界。只有同位置、同课堂号的实际重发能解除等待。"""
    cutoff = request.get('afterRelease')
    where = state.get('位置') or {}
    if (type(cutoff) is not int or state.get('阶段') not in ('待提交', '待重做')
            or (state.get('天'), where.get('事件'), where.get('段')) !=
               (request.get('day'), request.get('event'), request.get('segment'))):
        return False
    entries = state.get('放行') or []
    if not entries or entries[-1]['序号'] < cutoff:
        return False
    return not any(e['序号'] > cutoff and e.get('类型') == '重讲'
                   and classroom_number(e) == request['number']
                   and (e.get('事件'), str(e.get('段'))) == (where['事件'], str(where['段']))
                   for e in entries)


def reissue_help_matches(state, header, body):
    request = system_task().get('pendingClassroomReissue') or {}
    number = request.get('number')
    quote = header.get('学生原话')
    if (not outstanding_reissue(state, request) or not isinstance(quote, list)
            or len(quote) != 1 or not quote[0].strip()):
        return False
    matched = explicit_reissue_request(header)
    if matched and matched[1] == str(number):
        return False
    if matched:
        expected = f'当前登记的是第{number}条。请确认你要重发的课堂条号。'
    else:
        expected = f'闸门未识别这次重发请求。请确认条号。要重发第{number}条，请说“重新输出第{number}条”。'
    return body.strip() == expected


def pending_mobile_reissue(state):
    if not any(r.get('编号') == MOBILE_CHAT_REQUIREMENT for r in state.get('新要求', [])):
        return None
    pending = system_task().get('pendingClassroomReissue') or {}
    where = state.get('位置') or {}
    if (state.get('天'), where.get('事件'), where.get('段')) != (
            pending.get('day'), pending.get('event'), pending.get('segment')):
        return None
    entries = [e for e in state.get('放行', []) if classroom_number(e) == pending.get('number')
               and (e.get('事件'), str(e.get('段'))) == (where['事件'], str(where['段']))]
    if entries and entries[-1].get('类型') == '讲解':
        return pending['number']
    return None


def saved_course_continuation(state):
    """仅同课次已保存的正式课堂可以采用逐件复核。"""
    if not state or not state.get('已开课') or state.get('天', 0) < 3:
        return False
    saved_task = (head_json('系统原件/学习记录/系统状态.json') or {}).get('currentTask', {})
    if str(saved_task.get('contentDay')) != str(state['天']):
        return False
    prior = saved_session(state)
    # 重开会把原有放行归档，不能借那一轮的放行豁免重新开课。
    releases = state.get('放行', [])
    return any(entry.get('类型') in TEACHING_TYPES for entry in prior.get('放行', [])
               if entry in releases)


def registered_reissue_scope(state):
    """限定在正式放行过、系统明确登记为原号重发的同一段。"""
    if not state or not state.get('已开课'):
        return None
    task = system_task()
    pending = task.get('pendingClassroomReissue') or {}
    saved_task = (head_json('系统原件/学习记录/系统状态.json') or {}).get('currentTask', {})
    if any(task.get(key) != saved_task.get(key)
           for key in ('contentDay', 'currentEventId', 'pendingClassroomReissue')):
        return None
    where = state.get('位置') or {}
    day, event, segment = state.get('天'), where.get('事件'), where.get('段')
    number = pending.get('number')
    if (str(day) != str(task.get('contentDay')) or event != task.get('currentEventId')
            or (day, event, segment) != (pending.get('day'), pending.get('event'), pending.get('segment'))
            or not isinstance(number, int)):
        return None
    prior = saved_session(state)
    if not any(entry.get('类型') == '讲解' and classroom_number(entry) == number
               and (entry.get('事件'), str(entry.get('段'))) == (event, str(segment))
               for entry in session_releases(prior)):
        return None
    waiting = state.get('待发小结') or {}
    if pending_mobile_reissue(state) == number or (
            (waiting.get('事件'), waiting.get('段')) == (event, segment)
            and any(entry.get('类型') == '重讲' and classroom_number(entry) == number
                    and (entry.get('事件'), str(entry.get('段'))) == (event, str(segment))
                    for entry in session_releases(state))):
        return {'事件': event, '段': segment, '原条': number}
    return None


def registered_reissue_draft(state, header):
    scope = registered_reissue_scope(state)
    opened = state.get('开课记录') or []
    if not scope or not opened or opened[-1].get('原号续课') != scope:
        return False
    if header.get('类型') == '事务':
        return (str(header.get('天')) == str(state['天'])
                and not header.get('事件') and not header.get('段'))
    if (str(header.get('天')), header.get('事件'), str(header.get('段'))) != (
            str(state['天']), scope['事件'], str(scope['段'])):
        return False
    request = system_task().get('pendingClassroomReissue') or {}
    if outstanding_reissue(state, request):
        asked = explicit_reissue_request(header)
        return (header.get('类型') == '重讲' and asked is not None
                and header.get('重发原条') == asked[1] == str(scope['原条']))
    if pending_mobile_reissue(state):
        return header.get('类型') == '重讲' and header.get('重发原条') == str(scope['原条'])
    if header.get('类型') == '重讲':
        requested = explicit_reissue_request(header)
        return (state.get('阶段') in ('待提交', '待重做') and requested is not None
                and header.get('重发原条') == requested[1] == str(scope['原条']))
    return (header.get('类型') == '核答' and header.get('预写') != '是'
            or header.get('类型') == '答疑' and (
                header.get('用途') == '续发小结'
                or state.get('阶段') in ('待提交', '待重做') and any(header.get('学生提问', []))))


def live_continuation(state, header):
    """正式送审与正式发送共用同一限定续课准入条件。"""
    allowed = registered_reissue_draft(state, header)
    saved = saved_course_continuation(state)
    if saved and not allowed:
        scope = registered_reissue_scope(state)
        if scope:
            opened = state.get('开课记录') or []
            if not opened or opened[-1].get('原号续课') != scope:
                raise SystemExit('尚无本段的原号续课开课记录；收到用户开课口令后按原话登记。')
            number = str(scope['原条'])
            where = f"第{state['天']}天 {scope['事件']} 第{scope['段']}段"
            same_place = (str(header.get('天')), header.get('事件'), str(header.get('段'))) == (
                str(state['天']), scope['事件'], str(scope['段']))
            if (same_place and header.get('类型') == '重讲' and state.get('阶段') in ('待提交', '待重做')
                    and header.get('重发原条') == number and not explicit_reissue_request(header)):
                raise SystemExit(f'原号续课已登记。再次重发第{number}条须在草稿头“学生原话”中引用'
                                 f'用户指明重发第{number}条的实际请求。')
            if outstanding_reissue(state, system_task().get('pendingClassroomReissue') or {}):
                raise SystemExit(f'先按学生真实请求重发第{number}条，再处理该段作答。')
            raise SystemExit(f'原号续课已登记。草稿与{where}的第{number}条不匹配：当前阶段为'
                             f'{state.get("阶段", "未定")}，请核对稿件类型、位置、原条号及对应的学生请求。')
    return allowed or saved


def reissue_problem(header, state, *, historical=False):
    value = header.get('重发原条')
    requested = requested_classroom_number(header) if historical else explicit_reissue_request(header)
    if not value:
        if requested and header.get('类型') == '重讲' and any(
                r.get('编号') == 'RQ-be7555865a024b8e' for r in active_requirements(state, rules())):
            return '编号重发须填写重发原条，保留学生指定的课堂条号。'
        return ''
    if not historical and header.get('学生原话') and not requested:
        return '原号重发需要一句明确指明条号的重发请求。'
    if header.get('类型') != '重讲' or not re.fullmatch('[1-9][0-9]*', value) or (requested and requested[1] != value):
        return '重发原条必须是本次重讲的原课堂条号，并与学生指定的条号一致。'
    original = next((e for e in state.get('放行', []) if classroom_number(e) == int(value)), None)
    if (not original or original['类型'] not in ('讲解', '重讲') or
            (original['事件'], str(original['段'])) != (header.get('事件'), str(header.get('段')))):
        return '重发原条未对应到本轮已放行的同一事件和段。'
    return ''


def separate_summary(state, typ):
    return typ in ('讲解', '重讲') and any(
        r.get('编号') in ('RQ-d91e79fbb2364459', 'RQ-3097aa43520e4e00') and typ in r['适用']
        for r in active_requirements(state, rules()))


def feedback_before_summary(state):
    return any(r.get('编号') == 'RQ-3097aa43520e4e00'
               for r in active_requirements(state, rules()))


def check_progress(typ, header, secs, day, event, seg, state, ctx):
    out = []
    if not state.get('已开课'):
        out.append(('闸S19', '还没有“开课”（用户明确说“开始”后运行 开课 --原话），不能发教学内容'))
        return out
    modern = ctx.get('全日流程', False)
    reissue = pending_mobile_reissue(state)
    if reissue and typ in TEACHING_TYPES and (typ != '重讲' or header.get('重发原条') != str(reissue)):
        return [('闸S19', f'手机显示中断，须先按原号重发第{reissue}条，再核答或继续。')]
    waiting = state.get('待发小结')
    pending = state.get('阶段')
    feedback_first = bool(waiting) and feedback_before_summary(state)
    if header.get('用途') == '续发小结':
        if feedback_first and pending in ('待提交', '待重做', '已交待核'):
            return [('闸S19', '接手须先收到实际作答并发完核答，才能独发小结和段尾。')]
        if (typ != '答疑' or not waiting or (day, event, seg) !=
                (state.get('天'), waiting['事件'], waiting['段']) or header.get('学生提问') != ['继续']
                or header.get('下一段') != waiting['下一段']
                or [name for name, _, value in secs if value.strip()] != ['小总结', '段尾']):
            return [('闸S19', '小结须对应刚发的正文，收到继续后独发小总结和段尾。')]
    elif waiting and (typ in ('讲解', '净题', '开场') or has_section(secs, '小总结')):
        return [('闸S19', '本段小结尚未收到继续并单独放行，不能提前总结或开始下一段。')]
    if feedback_first and typ == '核答' and (
            header.get('预写') == '是' or header.get('下一步') == '接规范答卷' or has_section(secs, '段尾')):
        return [('闸S19', '本段须先据实单独核答，规范答卷随核答，段尾随小结另发。')]
    if separate_summary(state, typ):
        prompt = ('请把作答发给我。' if feedback_before_summary(state) and has_section(secs, '接手')
                  else '读完请回“继续”。')
        if (not header.get('下一段') or has_section(secs, '小总结') or has_section(secs, '段尾')
                or not section_text(secs, '段首').strip() or not body_of(header).rstrip().endswith(prompt)):
            return [('闸S09', f'正文须有段首和下一段登记，以“{prompt}”结尾。小总结和段尾另行过闸。')]
    if typ == '答疑' or typ == '收口' and (not modern or header.get('本事件完') != '是'):
        return out
    events = ctx.get('events') or []
    ids = [e['id'] for e in events]
    kinds = {e['id']: e['kind'] for e in events}
    if event and ids and event not in ids:
        out.append(('闸S19', f'事件 {event} 不在第{day}天日表里'))
        return out
    ev = next((e for e in events if e['id'] == event), None)
    if modern and str(header.get('天')) != str(state['天']):
        out.append(('闸S19', '消息课次与正在进行的课次不一致'))
        return out
    if modern and not ev:
        out.append(('闸S19', '须写当前有效日表中的事件编号'))
        return out
    if modern and typ == '收口':
        if ev['kind'] != 'closing' or state.get('阶段') in ('待提交','待重做','已交待核','待续讲'):
            return [('闸S19', '先据实处理当前未完事项；临时收口不能标完成整段。')]
        cards, _ = signal_ranges(day)
        if cards and (state.get('位置') != {'事件': event, '段': len(cards)} or state.get('阶段') != '段完'):
            return [('闸S19', '收口前的辨信号、实际作答与核答尚未全部结束。')]
        prior = next((i for i, item in enumerate(events) if item['id'] == event), 0)
        if any(not event_has_finished(item['id'], item['kind'], state)
               for item in events[:prior] if item['kind'] not in RESERVED_KINDS):
            return [('闸S19', '此前还有固定或实际教学动作未完成；中途收口据实写停点。')]
        return out
    if ev and ev.get('rangeIds') and ev.get('kind') in ('question', 'retest', 'bridge') and typ in ('讲解', '重讲', '核答', '净题') \
            and (not header.get('原题') or not set(header.get('原题')) <= set(ev['rangeIds'])
                 or modern and set(header.get('原题')) != set(ev['rangeIds'])):
        out.append(('闸S03', f'{event} 是原题事件，头部“原题”要写日表登记的 {"、".join(ev["rangeIds"])}（据此核题干完整和题目保护）'))
    cur = state.get('位置')
    if typ == '核答':
        if modern:
            prewritten = header.get('预写') == '是'
            if prewritten and (header.get('学生原答') or header.get('下一步') or not ctx.get('package')):
                out.append(('闸S21', '预写答卷须在封存包内，不能预填原答或真实后续决定'))
            if not prewritten and (pending not in ('待提交','待重做') or header.get('下一步') not in (None,'','等重做','接规范答卷')):
                out.append(('闸S19', '当场核答须回应当前真实提交，下一步只可重做、接规范答卷或据实结束'))
            if header.get('下一步') and header.get('本事件完') == '是':
                out.append(('闸S19', '同段尚有重做或答卷待办，不能标本事件完'))
            if not prewritten and header.get('续讲') == '已讲':
                out.append(('闸S22', '必讲续讲只能另发实际讲解，不能在核答头部代填已讲'))
            if not prewritten and ev['kind'] in FIXED_KINDS and not header.get('下一步'):
                required = ('核答', '规范答卷') if feedback_first else ('核答', '规范答卷', '小总结', '段尾')
                if not all(section_text(secs, name).strip() for name in required):
                    out.append(('闸S19', '本段当场核答缺少：' + '、'.join(
                        name for name in required if not section_text(secs, name).strip())))
                else:
                    drafts = prepared_drafts(PREP_DIR / f'第{day:02d}天')
                    terminal = any(draft_slot(prepared) == (event, seg, '答卷') and prepared.get('本事件完') == '是'
                                   for _, prepared, _ in drafts)
                    if (header.get('本事件完') == '是') != terminal:
                        out.append(('闸S19', '当场完整核答的事件结束标记须与对应固定段的结束位置一致。'))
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
        if pending == '搁置':
            return [('闸S19', '本段已按用户授权搁置；先用“应试调度 --动作 恢复”接回，不能用重讲另起')]
        if not cur or cur['事件'] != event or cur['段'] != seg:
            out.append(('闸S19', f'重讲对象应是当前段 {cur}'))
        if modern and ev['kind'] in FIXED_KINDS and header.get('本事件完') == '是':
            out.append(('闸S19', '当场重讲保留实际阶段，不能代替当日固定后续步骤。'))
        if modern and pending in ('待续讲', '已交待核'):
            out.append(('闸S19', '本段已有待发答卷或必讲续讲，先办理当前阶段。'))
        return out
    # 开场、讲解、净题：新的一段
    if pending in ('待提交', '待重做', '已交待核'):
        out.append(('闸S19', f'上一段（{cur["事件"]} 第{cur["段"]}段）的接手还没提交核答，不能发下一段'))
        return out
    if pending == '待续讲':
        if not (typ == '讲解' and header.get('续讲') == '是' and cur and cur['事件'] == event and cur['段'] == seg):
            out.append(('闸S22', f'{cur["事件"]} 第{cur["段"]}段标了必讲续讲，续讲没讲完不能进下一段'))
        return out
    if modern and header.get('续讲') == '是':
        return [('闸S22', '当前没有已核完真实提交的必讲续讲。')]
    if ctx.get('应试事件') and typ in ('讲解', '净题'):
        return out + yingshi_order_problems(state, header, typ, event, seg, ctx)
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
        if modern:
            skipped = [x for x in ids[a + 1:b] if kinds.get(x) not in RESERVED_KINDS
                       and not event_has_finished(x, kinds[x], state)]
        else:
            skipped = [x for x in ids[a + 1:b] if kinds.get(x) not in ('repair', 'buffer')]
        if b <= a:
            out.append(('闸S19', f'{event} 在 {cur["事件"]} 之前，不能倒回去重开'))
        elif skipped and not header.get('挪动'):
            out.append(('闸S19', '跳过了 ' + '、'.join(skipped) + '；挪动要用户同意，头部写“挪动：用户原话”'))
        ended = (event_has_finished(cur['事件'], kinds[cur['事件']], state) if modern
                 else state.get('事件已完成', {}).get(cur['事件']))
        if not ended and not header.get('挪动'):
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
    if any(r.get('编号') in WORDING_IDS and header.get('类型') in r['适用']
           for r in active_requirements(ctx['state'], ctx['rules'])):
        pts.extend(wording_checkpoints(secs))
    return pts


WORDING_POINT_PREFIXES = ('思路句-', '步骤首句-')


def wording_checkpoints(secs):
    """逐句核思路，并在每一步第一次开口处核所做动作怎样接上。"""
    def prose(fragment):
        without_figures = IMG_RE.sub('', fragment)
        text = MATH_RE.sub(lambda m: '\n' if m[0].startswith(('$$', r'\[')) else m[0], without_figures)
        return [line for line in sentences(text) if re.search(r'[\u4e00-\u9fff]', plain_text(line))]

    points = [(f'思路句-{i}', line) for i, line in enumerate(prose(section_text(secs, '思路')), 1)]
    step_parts = re.split(r'^[ \t]*' + STEP_READ_LABEL + r'[^\n]*$', section_text(secs, '步骤'), flags=re.M)
    for i, part in enumerate(step_parts[1:], 1):
        first = prose(part)
        if first:
            points.append((f'步骤首句-{i}', first[0]))
    return points


def process_evidence(answer):
    """流程事实从材料核，依据引用文件和行号；回执不用抄录学生原话。"""
    source = answer.get('依据位置', '')
    if not isinstance(source, str) or ':' not in source:
        return '请写依据位置（库内文件:行号）'
    rel, line = source.rsplit(':', 1)
    path = ROOT / rel
    if (not rel or Path(rel).is_absolute() or '..' in Path(rel).parts or '.git' in Path(rel).parts
            or not path.resolve().is_relative_to(ROOT) or not path.is_file() or not line.isdecimal()):
        return '依据位置须是库内存在的文本文件及正整数行号'
    try:
        count = len(path.read_text(encoding='utf-8-sig').splitlines())
    except (UnicodeError, OSError):
        return '依据文件无法按文本读取'
    if not 1 <= int(line) <= count:
        return '依据行号超出文件范围'
    explanation = answer.get('说明')
    if not isinstance(explanation, str) or len(norm(explanation)) < 10:
        return '须结合该处证据解释适用结果或不适用的原因'
    return ''


def process_change_set():
    """只取实际差分。审查回执本身不参与内容摘要，避免自引用。"""
    paths = set()
    for opts in (['diff', '--no-renames', '--name-only', '-z', 'HEAD'], ['ls-files', '--others', '--exclude-standard', '-z']):
        out = subprocess.check_output(['git', *opts], cwd=ROOT)
        paths.update(p for p in out.decode().split('\0') if p and not p.startswith('发送闸门/会话/流程审查/'))
    return {p: sha256((ROOT / p).read_bytes()) if (ROOT / p).is_file() else None for p in sorted(paths)}


def process_plan(complete, preview_evidence=None):
    changed = process_change_set()
    for name, cached in (preview_evidence or {}).items():
        changed[name] = sha256(cached.read_bytes())
    phases = set()
    monitored = set(monitored_rule_files())
    if any(p.startswith(('系统原件/方案/', '系统原件/资料/教学备课母本/', '进度/方法体系工作/'))
           or p in monitored for p in changed):
        phases.add('维护')
    if any(p.startswith('系统原件/方案/') and '/整理记录/' not in p
           and re.search('排布|规划|每日教学安排|逐日|训练索引|执行事件|任务包', p) for p in changed):
        phases.add('排程')
    if '交接状态.md' in changed:
        phases.add('交接')
    state = current_session()
    if state:
        day_changed = str((head_json('系统原件/学习记录/系统状态.json') or {}).get('currentTask', {}).get('contentDay')) != str(system_task().get('contentDay'))
        closed = any(e.get('类型') == '收口' for e in new_releases(state))
        if (complete or closed or day_changed) and (day_changed or closed or new_releases(state)
                or '系统原件/学习记录/学习事件记录.md' in changed):
            phases.add('日结')
    config = rules()
    qs = [q for q in config['流程审查项'] if q['时机'] in phases]
    prior_rules = head_json('发送闸门/规则.json') or {}
    prior_requirements = prior_rules.get('课堂新增要求', {})
    for key, req in config.get('课堂新增要求', {}).items():
        if req == prior_requirements.get(key):
            continue
        phases.add('原件落实')
        qs.append({'编号': '原件落实·' + key, '时机': '原件落实',
                   '问题': f'按R002核对这项要求对教学规则和已认可规划的影响：{req["要求"]}。'
                         '填写原件核对列表（处理、依据位置、说明）；没有受影响规划时在总说明中交代理由。'})
    for path in sorted(set(RULE_DEPENDENCIES).intersection(changed)):
        qs.append({'编号': '依据变更·' + path, '时机': '条文变更',
                   '问题': '核对这份依据的实际改动、适用日期及受影响的系统条文。查验实现或材料已同步后再放行。'})
        phases.add('条文变更')
    previous = prior_rules.get('对照', {})
    for key, entry in config['对照'].items():
        if key.startswith('节·') and entry.get('指纹') != previous.get(key, {}).get('指纹'):
            qs.append({'编号': key, '时机': '条文变更',
                       '问题': '本节改动以哪一日期的生效依据为准？新增或取代的要求是否已在对应程序、审查题或正式材料落实？请核原节、差分和落实位置。'})
            phases.add('条文变更')
    base = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    plan = {'基线': base, '规则版本': rules_version(), '变更': changed, '环节': sorted(phases), '逐项': qs}
    digest = sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode())
    return plan, digest


def process_receipt(digest):
    return SESSION_DIR / '流程审查' / (digest + '.json')


def process_review_subject(plan):
    # 流程包审的是从基线起的整批差分；中途增删文件或清单项仍属同批。
    return '流程/' + plan['基线'] + ('/日结' if '日结' in plan['环节'] else '/保存')


def process_packet(args):
    require_confirmed_rule_files()
    authority = teaching_authority()
    try:
        automatic_readback_files(authority['端'])
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    plan, digest = process_plan(args.日结)
    print(json.dumps({'审查端': authority['端'], '审查材料': process_review_subject(plan), '任务摘要': digest, '回执文件': relpath(process_receipt(digest)),
                      **plan}, ensure_ascii=False, indent=2))
    if not plan['逐项']:
        print('本次无适用流程审查项。')
        return
    print('逐项给出结论（过、不过、不适用）、依据位置（库内文件:行号）和具体说明。回执留整理后的理由。'
          '考核引文版本填2。同时填写任务摘要、写稿人、审查者、写稿端、审查端、写稿会话、审查会话、考核池长度和考核。'
          '写稿端与审查端均填本端。将包中的审查材料原样写入回执。审查者姓名须附真实独立方式（子代理、独立会话或另一端），另填实际审查者稳定号和审查会话。'
          '本轮未完可续；同批流程材料完成一轮后，改动重审要换人。考核要求与课堂审查相同。')
    print('考核池长度', len(frozen_pool()))
    for kid, (_, body, _) in canaries(digest):
        print(kid, body, sep='\n')


def process_save_problems(files, complete, preview_evidence=None):
    plan, digest = process_plan(complete, preview_evidence)
    if not plan['逐项']:
        return []
    path = process_receipt(digest)
    rv = load_json(path)
    if not isinstance(rv, dict) or relpath(path) not in set(files):
        return [f'本次{"/".join(plan["环节"])}需独立流程审查并把 {relpath(path)} 列入保存；用 流程审查包'
                + (' --日结' if complete else '') + ' 获取与本次差分一致的清单']
    errors = []
    if rv.get('任务摘要') != digest or rv.get('考核池长度') != len(frozen_pool()):
        errors.append('流程回执与当前基线、差分、规则或考核池不符')
    actor = teaching_authority()['端']
    if rv.get('写稿端') != actor or rv.get('审查端') != actor:
        errors.append('流程审查须由本端的独立审查者完成')
    author, reviewer = rv.get('写稿会话'), rv.get('审查会话')
    if not all(isinstance(x,str) and x.strip() for x in (author, reviewer)) or norm(author) == norm(reviewer):
        errors.append('写稿会话和审查会话必须有效且不同')
    if not str(rv.get('审查者','')).strip():
        errors.append('流程审查缺审查者')
    live_citation = not rv.get('仅回归') and current_exam_citation()
    errors.extend(msg for _, msg in review_identity_problems(rv, digest, live_citation=live_citation))
    state = current_session()
    if fresh_review_required(state or {'天': int(system_task().get('contentDay') or 0)}):
        if rv.get('审查材料') != process_review_subject(plan):
            errors.append('流程回执的审查材料与本次流程审查包不符')
        errors.extend(msg for _, msg in reviewer_reuse_problems(path, rv, actor))
    return errors + process_answer_problems(plan['逐项'], rv.get('逐项', {}))


def requirement_source_evidence(answer):
    """核回独立审查所指的教学规则和实际受影响规划；当前回执只绑定本批差分。"""
    rows = answer.get('原件核对')
    if answer.get('结论') != '过' or not isinstance(rows, list) or not rows:
        return '须实际核教学规则和受影响规划，写明是否需要修改'
    teaching_rules = '系统原件/方案/教学规则.md'
    has_rules = False
    for row in rows:
        if not isinstance(row, dict) or process_evidence(row):
            return '原件核对每处须引用真实文件行并写明依据'
        rel, line = row['依据位置'].rsplit(':', 1)
        if (not rel.startswith('系统原件/方案/') or '/整理记录/' in rel or '/会话交接/' in rel
                or '/核验记录/' in rel or not rel.endswith(('.md', '.json'))
                or row.get('处理') not in ('本次更新', '已有条文涵盖')):
            return '须指向教学规则或现行规划，说明本次更新或已有条文涵盖'
        if rel == teaching_rules:
            has_rules = True
        if row['处理'] == '本次更新':
            diff = subprocess.check_output(['git', 'diff', '--unified=0', 'HEAD', '--', rel],
                                           cwd=ROOT, text=True)
            ranges = re.findall(r'^@@ -[0-9,]+ \+(\d+)(?:,(\d+))? @@', diff, re.M)
            if not any(int(start) <= int(line) < int(start) + int(count or 1)
                       for start, count in ranges):
                return '填为本次更新的原件行没有本次实际差分'
    if not has_rules:
        return '缺教学规则原件的落实依据'
    return ''


def process_answer_problems(questions, answers):
    errors = []
    if not isinstance(answers, dict):
        return ['流程逐项须为按编号的回答']
    for q in questions:
        key = q['编号']
        a = answers.get(key)
        if not isinstance(a, dict) or a.get('结论') not in ('过','不适用'):
            errors.append(f'{key} 缺答或审查未通过')
        else:
            problem = process_evidence(a)
            if not problem and q.get('时机') == '原件落实':
                problem = requirement_source_evidence(a)
            if problem:
                errors.append(f'{key}：{problem}')
    return errors


def preparation_handoff(day):
    """下次备课引用上一份已实际保存的交接；旧课从已有日结和整改条目取依据。"""
    handoff = ROOT / '交接状态.md'
    # 封存对应已保存的交接。工作区的暂停日结尚未保存时不能使旧证据失效。
    closed = (head_json('授课权.json') or {}).get('history', [])
    latest = next((entry for entry in reversed(closed)
                   if entry.get('nextPreparationDay') == day and entry.get('handoffSha256')), None)
    if latest:
        return latest['handoffSha256'], f'已保存的交接状态.md（释放时间 {latest["at"]}）'
    day_release = next((entry for entry in reversed(closed)
                        if day in (entry.get('nextPreparationDay'), entry.get('continuingDay'))), None)
    # 这次暂停不产生下一课的备课依据。同一课仍核对暂停前的已封存依据。
    basis = DAY3_DEFERRED_BASE if (
        day == 3 and day_release and day_release.get('continuingDay') == day
        and any(entry.get('continuingDay') == day and entry.get('attachmentEvidenceDeferred') is True
                for entry in closed)
    ) else 'HEAD'
    target = basis + ':' + relpath(handoff)
    saved = subprocess.run(['git', 'show', target], cwd=ROOT, capture_output=True)
    if saved.returncode and (basis != 'HEAD' or day_release):
        raise SystemExit(f'第{day}天缺少已保存的备课交接依据 {target}，请补齐指定提交及文件后重新出包。')
    text = saved.stdout.decode('utf-8-sig') if saved.returncode == 0 else handoff.read_text(encoding='utf-8-sig')
    sections = []
    for block in re.split(r'(?=^## )', text, flags=re.M):
        title = block.splitlines()[0] if block else ''
        match = re.search(r'第(\d+)(?:天|课次)', title)
        if not match or int(match.group(1)) not in (day - 1, day):
            continue
        if (re.search('给GPT的改进指令|补充改进指令|三方复盘', block)
                or ('日结' in title and '未日结' not in title)):
            sections.append(block.strip())
    if sections:
        return sha256('\n'.join(sections).encode()), '交接状态.md 内本课和上次课的日结、三方复盘及改进指令'
    return sha256(b''), '交接状态.md 当前无该课次的已存日结指令'


def review_items(typ, secs, ctx):
    mandatory_sections = {'Q04': ('步骤', '规范答卷', '核答'), 'Q05': ('思路', '步骤', '规范答卷')}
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
        # 无标签片段也派发；有实际步骤或答卷时，保留原先必答约束。
        if any(has_section(secs, name) for name in mandatory_sections.get(q['编号'], ())):
            q = dict(q, 可不适用=False)
        items.append(q)
    day = int(ctx.get('state', {}).get('天') or 0)
    if (ctx.get('package') and day >= 3 and not ctx.get('仅回归') and not ctx.get('已核历史版本')
            and (not ctx.get('state', {}).get('不取日表') or ctx.get('state', {}).get('仅预演材料'))):
        digest, source = ctx.get('备课交接依据') or preparation_handoff(day)
        items.append({'编号': '备课交接·' + digest[:16], '流程依据': True, '可不适用': True,
                      '问题': f'依据{source}核本稿。哪项已记录的改进适用于本材料、在哪一处落实？'
                             '若没有适用事项，写明核过的来源和范围。'})
    report = typ == '事务' and '本会话类型' in ctx.get('_body', '')
    phases = ({'开场'} if typ == '开场' or report else set()) | ({'备课'} if ctx.get('package') else set())
    for q in ctx['rules'].get('流程审查项', []):
        if q['时机'] in phases:
            items.append(dict(q, 可不适用=True, 流程依据=True))
    for i, req in enumerate(active_requirements(ctx['state'], ctx['rules']), 1):
        if req.get('适用') is not None and typ not in req['适用']:
            continue
        content = req.get('要求', req.get('原话', ''))
        req_id = req.get('编号', f'N{i:02d}')
        items.append({'编号': req_id, '问题': f'本段符合这项课堂要求吗？{content}',
                      '需引用': False, '顺读': req_id in READTHROUGH_IDS,
                      '推导': req_id == REASONING_REQUIREMENT})
    return items


STEP_READ_LABEL = r'(?:#{1,6}[ \t]*)?第[一二三四五六七八九十\d]+步(?=[ \t：:]|$)'
HAND_READ_LABEL = r'(?:[①②③④⑤⑥]|\d+[.、．)]|[（(]\d+[）)])'


def readthrough_blocks(body, state):
    """从待发顺序取短文字、公式、图。步骤小标题给后续内容标记所属步骤。"""
    mobile = any(r.get('编号') == MOBILE_CHAT_REQUIREMENT for r in active_requirements(state, rules()))
    blocks = []
    for region, _, section in sections(body, strict_labels=True):
        stage = region
        heading = {'步骤': STEP_READ_LABEL, '接手': HAND_READ_LABEL}.get(region)
        for kind, content in delivery_plan(section):
            if kind == '图':
                blocks.append((stage, kind, content))
                continue
            if mobile:
                content = mobile_chat_text(content)
            split = r'(?m)\n[ \t]*\n' + (r'|\n[ \t]*(?=' + heading + ')' if heading else '')
            if region == '接手':
                split += r'|(?<=[。！？；])[ \t]*(?=' + HAND_READ_LABEL + ')'
            for part in re.split(split, content):
                part = part.strip()
                anchor = re.match(heading, part) if heading else None
                if anchor:
                    stage = anchor[0].lstrip('# \t') if region == '步骤' else '接手' + anchor[0]
                if part:
                    blocks.append((stage, kind, part))
    return blocks


def readthrough_stages(blocks):
    stages = list(dict.fromkeys(stage for stage, _, _ in blocks))
    if any(stage.startswith('接手') and stage != '接手' for stage in stages) and '接手' in stages:
        stages.remove('接手')   # 逐问题作答，不把接手引言当成另一问。
    return [stage for stage in stages if stage in ('段首', '题目', '思路', '步骤')
            or stage.endswith('步') or stage.startswith('接手')]


def reasoning_blocks(blocks):
    """Use the actual presentation order, including formulas and pictures inside each step."""
    regions = ('思路', '步骤', '核答', '规范答卷', '答疑')
    selected = {
        i: (stage, kind, text)
        for i, (stage, kind, text) in enumerate(blocks, 1)
        if (stage in regions or stage.endswith('步'))
        and (kind == '图' or '\n' in text or not re.match(STEP_READ_LABEL, text))
    }
    if selected:
        return selected
    # An unlabelled answer still has to expose its dependency chain.
    return {i: block for i, block in enumerate(blocks, 1) if block[0] == '段首'}


def required_reasoning_relation(stage, kind, text):
    """Mark identifiable construction claims and reversed products independently of the verdict."""
    if kind != '文字':
        return ''
    if re.search(r'(?:伴随|转置|结果|原位表|表[ A-Z]*|[A-Z] 的行列数).{0,22}(?:[两三四二23]行[两三四二23]列|同阶|行列数.{0,8}相同|同样大小)', text):
        return '构造或推论'
    if stage.endswith('步') and re.search(r'(?:反过来算|反向计算|左边换为伴随|伴随乘[ A-Z]+时)', text):
        return '切换'
    return ''


def reasoning_problem(answer, blocks):
    expected = reasoning_blocks(blocks)
    evidence = answer.get('推导依据')
    if not isinstance(evidence, dict) or set(evidence) != {str(i) for i in expected}:
        return '须逐块填写整个步骤的推导依据，不能只核步骤首句'
    seen = set()
    for i, (stage, kind, text) in expected.items():
        row = evidence[str(i)]
        if not isinstance(row, dict):
            return f'图文第{i}块缺少推导依据'
        before = row.get('前据')
        original, quote, bridge = (row.get(key) for key in ('原处', '引用', '说明'))
        if (type(before) is not int or not 1 <= before <= i
                or not all(isinstance(w, str) and w.strip() for w in (original, quote, bridge))):
            return f'图文第{i}块须写可见前据、原处和具体承接，不能引用后文'
        source_stage, earlier_kind, earlier = blocks[before - 1]
        if (not presented_quote(kind, text, original)
                or not presented_quote(earlier_kind, earlier, quote)):
            return f'图文第{i}块的原处或前据在所标图文中找不到'
        relation = row.get('关系')
        if relation not in ('题设或定义', '承接', '构造或推论', '切换'):
            return f'图文第{i}块须判断是题设或定义、承接、构造或推论、还是切换'
        if kind == '图' or relation == '切换':
            values = [row.get(key) for key in ('输入', '动作', '结果')]
            if not all(isinstance(w, str) and len(norm(w)) >= 4 and
                       not GENERIC.fullmatch(w.strip()) for w in values) or len({norm(w) for w in values}) != 3:
                return f'图文第{i}块须分别走通本例的输入、实际动作和结果'
        if relation in ('构造或推论', '切换') and kind == '文字':
            source, claim = norm(quote).rstrip('。！？'), norm(original).rstrip('。！？')
            if earlier_kind == '文字' and (source in claim or claim in source):
                return f'图文第{i}块的构造或推论不能用结论原话自证，须指出构造或已有事实'
            if relation == '切换' and earlier_kind == '图' and source_stage != stage:
                return f'图文第{i}块的方向或对象切换不能借另一步的图充当本地演示'
        # A later sentence in the same paragraph cannot retroactively explain an earlier use.
        if before == i and kind == '文字' and norm(quote) != norm(original):
            current, support, visible = norm(original), norm(quote), norm(text)
            if visible.find(support) > visible.find(current) and support not in current:
                return f'图文第{i}块先用后解释，前据须在原处之前或由同一原句说明'
        if (len(re.findall(r'[A-Za-z0-9\u4e00-\u9fff]', bridge)) < 10 or GENERIC.fullmatch(bridge.strip())
                or norm(bridge) in (norm(quote), norm(original)) or norm(bridge) in seen):
            return f'图文第{i}块须用自己的话核实际对象、动作或由来，不能复抄或套话'
        seen.add(norm(bridge))
    for i, (stage, kind, text) in expected.items():
        required = required_reasoning_relation(stage, kind, text)
        row = evidence[str(i)]
        if required and row.get('关系') != required:
            return f'图文第{i}块须按{required}核实，不得降为一般承接或题设'
        if required == '切换':
            demo = row.get('演示位置')
            if type(demo) is not int or not 1 <= demo <= len(blocks) or abs(demo-i) > 2:
                return f'图文第{i}块须给出就地的实际演示位置'
            demo_stage, demo_kind, demo_text = blocks[demo-1]
            if demo < i and demo_kind == '图' and row.get('关系') == '切换':
                return f'图文第{i}块不能借前面另一方向的图充当本次切换的演示'
            if demo_stage != stage or not (demo_kind == '图' or
                    re.search(r'[0-9].{0,80}[×乘+＝=].{0,80}[0-9]', demo_text)):
                return f'图文第{i}块须由同处实图或本例的具体运算承接方向切换'
    return ''


def presented_quote(kind, text, quote):
    if kind == '图':
        return quote == Path(text).name
    return len(norm(quote)) >= 4 and norm(quote) in norm(text)


def readthrough_problem(answer, blocks):
    """核对引用和可见顺序。原句或图能否说明该环节，由独立审查者作答。"""
    evidence = answer.get('顺读依据')
    stages = readthrough_stages(blocks)
    if not isinstance(evidence, dict) or set(evidence) != set(stages):
        return '须按本稿各环节填写顺读依据，不能只写结论'
    used_sources, used_reasons = {}, set()
    for stage in stages:
        row = evidence[stage]
        if not isinstance(row, dict):
            return f'{stage}缺少可核对的顺读依据'
        at, source = row.get('看到'), row.get('前据')
        first, quote, reason = (row.get(k) for k in ('原处', '引用', '说明'))
        if (type(at) is not int or type(source) is not int or not 1 <= source <= at <= len(blocks)
                or blocks[at - 1][0] != stage):
            return f'{stage}须定位本环节，前据不能来自后文'
        _, at_kind, at_text = blocks[at - 1]
        from_stage, from_kind, from_text = blocks[source - 1]
        if stage == '题目' or stage.startswith('接手') or stage.endswith('步'):
            start = next(i for i, block in enumerate(blocks, 1) if block[0] == stage)
            _, first_kind, first_text = blocks[start - 1]
            if (stage == '题目' or stage.endswith('步') and first_kind == '文字'
                    and '\n' not in first_text and re.match(STEP_READ_LABEL, first_text)):
                start += 1   # 允许定位紧接标题的第一个实际动作。
            if at > start:
                return f'{stage}要核开头首次出现的题目或做法，不能只核后面的结果'
        if stage == '思路' and any(block[0] == '题目' for block in blocks) and from_stage not in ('题目', '思路'):
            return '思路的前据须接到本题或本节已写的理由'
        if not all(isinstance(t, str) and t.strip() for t in (first, quote, reason)):
            return f'{stage}须写原处、引用及实际读懂的对象和关系'
        first, quote, reason = first.strip(), quote.strip(), reason.strip()
        if (at_kind == '图' and first != Path(at_text).name or at_kind == '文字' and not (len(first) >= 4 and first in at_text)
                or from_kind == '文字' and not (len(quote) >= 4 and quote in from_text)):
            return f'{stage}引用找不到，请按所标位置引原文或填写图片文件名'
        if from_kind == '图' and quote != Path(from_text).name:
            return f'{stage}须引用该处实图的文件名，同图依据须在图中看得到'
        if source == at and at_kind == '文字':
            at_pos, quote_pos = at_text.find(first), from_text.find(quote)
            # 同一句里的定义或题设可以当场自足，跨句的解释仍须先出现。
            same_sentence = first in quote and quote_pos <= at_pos and not re.search(r'[。！？.!?\n]', quote[:-1])
            if quote_pos + len(quote) > at_pos and not same_sentence:
                return f'{stage}同一文字块内，依据要出现在首次使用之前或同一句中完整给出'
        if stage.startswith('接手') and (from_stage.startswith('接手') or
                any(name.endswith('步') for name in stages) and not (from_stage.endswith('步') or from_kind == '图')):
            return '接手须引用前面具体示范过的步骤或图'
        if len(re.findall(r'[A-Za-z0-9\u4e00-\u9fff]', reason)) < 8 or reason in (first, quote) or GENERIC.fullmatch(reason):
            return f'{stage}须写首次看到此处实际能读懂的内容'
        quoted = norm(quote)
        if any(q in quoted or quoted in q for q in used_sources.get(source, ())) or norm(reason) in used_reasons:
            return f'{stage}须给出该处独有的前据和说明，不套用其他环节的答案'
        used_sources.setdefault(source, []).append(quoted)
        used_reasons.add(norm(reason))
    return ''


def readthrough_regression():
    body = ('上一段得到两条等式。\n\n这段用相减消元。\n\n用本例看哪个项会抵消。\n\n'
            '【例题】\n给出两式，含有同一项。\n\n【思路】\n同项相减为零。\n\n'
            '【步骤】\n第1步：对齐相同项\n两式的相同项对齐。\n\n'
            '第2步：两式相减\n![相同项抵消](消元.png)\n\n两式相减后只剩未知数。\n\n'
            '【接手】\n① 找到相同项。\n  ② 写出相减后的式子。')
    for day, typ, package in ((3, '重讲', False), (4, '讲解', True)):
        reqs = rules().get('课堂新增要求', {})
        state = {'天': day, '新要求': [dict(req, 编号=key) for key, req in reqs.items()] if day == 3 else []}
        ctx = {'rules': rules(), 'state': state, 'package': package, '仅回归': True, '_body': body}
        if not any(q.get('顺读') for q in review_items(typ, sections(body), ctx)):
            return '顺读要求未同时派发给当堂和后续课次封存讲解'
    blocks = readthrough_blocks(body, state)
    if readthrough_stages(blocks) != ['段首', '题目', '思路', '第1步', '第2步', '接手①', '接手②']:
        return '顺读漏段首、步骤或缩进的接手分问'
    if '接手②' not in readthrough_stages(readthrough_blocks(body.replace('\n  ②', '②'), state)):
        return '顺读漏了同一行的接手分问'

    def block_number(text):
        return next(i for i, (_, _, content) in enumerate(blocks, 1) if text in content)

    rows = {
        '段首': ('这段用相减消元', '上一段得到两条等式', '上一段给出可相减的两条等式，本段通过消去同项求解。'),
        '题目': ('给出两式', '用本例看哪个项会抵消', '这道题展示两式中的共同项为何会在相减时消失。'),
        '思路': ('同项相减', '含有同一项', '题设中的相同项相减得零，所以先定位这两项。'),
        '第1步': ('对齐相同项', '同项相减为零', '要消掉相同项，先把两式的相同项对在一起。'),
        '第2步': ('消元.png', '消元.png', '图中对齐的相同项相减后成为零，其他项照样相减。'),
        '接手①': ('找到相同项', '两式的相同项对齐', '接手的第一问照第一步寻找两条式子的共同项。'),
        '接手②': ('写出相减后的式子', '两式相减后只剩未知数', '接手的第二问照第二步把两式相减并记下所得。'),
    }
    good = {stage: {'看到': block_number(first), '原处': first, '前据': block_number(quote), '引用': quote, '说明': reason}
            for stage, (first, quote, reason) in rows.items()}
    if readthrough_problem({'顺读依据': good}, blocks):
        return '顺读误拦了有前据、同图完整解释且每问都覆盖的稿'
    for bad in ({}, {key: row for key, row in good.items() if key != '接手②'},
                dict(good, 题目=dict(good['题目'], 前据=good['接手②']['看到'])),
                dict(good, 思路=dict(good['思路'], 说明=good['段首']['说明'])),
                dict(good, 第1步=dict(good['第1步'], 引用='本稿中不存在的说法'))):
        if not readthrough_problem({'顺读依据': bad}, blocks):
            return '顺读漏拦缺证、晚证、套用或引用不实的回执'
    unclear = '求逆要让原矩阵乘回单位矩阵。'
    after = '这里先做 B 的伴随，再拿它和 B 相乘。'
    check = sections(f'【思路】\n{unclear}{after}\n\n【步骤】\n第1步：验逆\n把 B 和待验矩阵按两种顺序相乘。')
    exact = '把 B 和待验矩阵按两种顺序相乘。'
    if wording_checkpoints(check) != [('思路句-1', unclear), ('思路句-2', after), ('步骤首句-1', exact)]:
        return '顺读漏掉了首句、思路中的下一句或步骤的实际开头'
    good = {'原句': exact, '读者复述': '用原矩阵 B 和候选矩阵各做一次左侧和右侧的相乘来验逆。'}
    if wording_evidence_problem(good, exact) or any(not wording_evidence_problem(bad, unclear) for bad in (
            {}, {'原句': unclear}, dict(good, 原句=after), {'原句': unclear, '读者复述': unclear})):
        return '逐句顺读未正确区分实证、漏证、后句替代或原句复抄'
    size = 'B 的伴随也有两行两列。'
    example = f'B 有两行两列。\n{size}\n这里的大小指行数和列数。'
    if (meaning_basis_problem({'含义依据': '两行两列'}, size, example)
            or not meaning_basis_problem({'含义依据': '大小指行数和列数'}, size, example)
            or not meaning_basis_problem({}, size, example)):
        return '逐句验义误拦了明写的含义，或漏拦后文补义和缺证'
    return ''


def reasoning_regression():
    bad = REGRESS_DIR / '坏-RQ-尺寸自证和反向乘法缺演示.md'
    _, actual = parse_draft(bad.read_text(encoding='utf-8'))
    old_blocks = readthrough_blocks(actual, {'回归要求版本': False})
    size_i = next(i for i, (_, _, text) in reasoning_blocks(old_blocks).items() if '伴随有两行两列' in text)
    reverse_i = next(i for i, (_, _, text) in reasoning_blocks(old_blocks).items() if text.startswith('伴随乘 B 时'))
    picture = '原第17条-伴随逐格除与两项缩放.png'
    old_blocks.append(('第4步', '图', picture))
    later = len(old_blocks)

    def baseline(blocks):
        return {
            str(i): {'前据': i, '原处': Path(text).name if kind == '图' else text,
                     '引用': Path(text).name if kind == '图' else text,
                     '关系': '承接', '说明': f'回归只初始化图文第{i}块，测试具体失效位点',
                     '输入': '原伴随矩阵', '动作': '所有格同时除二', '结果': '各个乘积项同时减半'}
            for i, (_, kind, text) in reasoning_blocks(blocks).items()
        }

    ev = baseline(old_blocks)
    ev[str(size_i)].update(关系='构造或推论', 引用='伴随有两行两列')
    if '不能用结论原话自证' not in reasoning_problem({'推导依据': ev}, old_blocks):
        return '真实尺寸结论仍可以拿自身作构造依据'
    ev = baseline(old_blocks)
    ev[str(reverse_i)].update(关系='切换', 前据=later, 引用=picture)
    if '不能引用后文' not in reasoning_problem({'推导依据': ev}, old_blocks):
        return '真实反向乘法的切换仍可以借后一步缩放图补证'
    wrong_step = old_blocks[:reverse_i - 1] + [('第2步', '图', picture)] + old_blocks[reverse_i - 1:]
    ev = baseline(wrong_step)
    ev[str(reverse_i + 1)].update(关系='切换', 前据=reverse_i, 引用=picture)
    if '不能借另一步' not in reasoning_problem({'推导依据': ev}, wrong_step):
        return '相邻步骤中无关的提前图片仍可以充当切换证据'
    good = [
        ('题目', '文字', 'B 是两行两列方阵。'),
        ('思路', '文字', 'B 每个格对应一个带符号子式，先填在同一位置。'),
        ('思路', '文字', '伴随把子式表的两行两列对换，结果仍是两行两列。'),
        ('第3步', '文字', '左边换为伴随。用伴随第1行的4、−2，配B第1列的1、1。'),
        ('第3步', '图', '反向乘法逐项取数.png'),
    ]
    ev = baseline(good)
    ev['2']['关系'] = '题设或定义'
    ev['3'].update(关系='构造或推论', 原处='结果仍是两行两列', 前据=2,
                   引用='先填在同一位置', 说明='先留住原矩阵的一格对一格，再互换两个坐标，因此两个方向仍各有两格。')
    ev['4'].update(关系='切换', 原处='配B第1列的1、1', 引用='左边换为伴随',
                   输入='伴随第1行与原B第1列', 动作='对应位置乘后相加', 结果='新乘积左上格等于2',
                   说明='与前面的正向不同，先读取伴随的横行，再读取原矩阵的竖列，乘积左上算成4减2。')
    ev['5'].update(关系='切换', 输入='伴随第1行的4、−2和B第1列的1、1',
                   动作='图在原行、列用框给出两次配对并相加', 结果='乘积左上格4乘1加−2乘1等于2')
    ev['4']['演示位置'] = 5
    if reasoning_problem({'推导依据': ev}, good):
        return '就地说明尺寸构造或在当前图走通方向切换的正例被误拦'
    for at in ('3', '4'):
        wrong = copy.deepcopy(ev)
        wrong[at]['关系'] = '承接'
        if not reasoning_problem({'推导依据': wrong}, good):
            return '推论或方向切换可被误报为普通承接'
    missing = copy.deepcopy(ev)
    missing['4'].pop('演示位置')
    if not reasoning_problem({'推导依据': missing}, good):
        return '反向乘法未核本地演示'
    return ''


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


def frozen_pool(rl=None):
    """考核池：规则.json 的“考核池”清单，只许在末尾追加（补回归样例不会改变已有审查分到的考核）。"""
    config = rules() if rl is None else rl
    return read_canary_pool(tuple(config.get('考核池', [])))


@lru_cache(maxsize=4)
def read_canary_pool(names):
    out = []
    for n in names:
        c = REGRESS_DIR / n
        if c.is_file():
            h, b = parse_draft(c.read_text(encoding='utf-8'))
            out.append((n, b.strip(), h.get('来源', '')))
    return tuple(out)


def canaries(digest, n=None):
    """按冻结池前缀抽题。更正样例自追加的池版本起就位，旧池仍抽到原题。"""
    config = rules()
    pool = frozen_pool(config)
    n = len(pool) if n is None else min(int(n), len(pool))
    pool = pool[:n]
    by_name = {item[0]: item for item in pool}
    replacements = {old: new for old, new in config.get('考核样例更正', {}).items() if new in by_name}
    if replacements:
        pool = [by_name[replacements.get(item[0], item[0])] for item in pool if item[0] not in replacements.values()]
    if len(pool) < 2:
        return []
    i = int(digest[:8], 16) % len(pool)
    j = (i + 1 + int(digest[8:16], 16) % (len(pool) - 1)) % len(pool)
    return [('K1', pool[i]), ('K2', pool[j])]


def current_exam(digest, size, *, historical=False):
    current = len(frozen_pool())
    if type(size) is not int:
        return False
    if size == current:
        return True
    if size != 30 or current != 31 or not exam31_previous_bundle(RULES.read_bytes(), RULE_FILE_BASELINE.read_bytes()):
        return False
    if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
        return False
    return historical or canaries(digest, size) == canaries(digest, current)


def q_sources(rl):
    """审查项 → 它负责的写明条目编号（来自对照表），给审查者对着原文审。"""
    out = {}
    for key, v in rl.get('对照', {}).items():
        for q in v.get('检查', []):
            if q.startswith('Q'):
                out.setdefault(q, []).append(key)
    return out


def review_bindings(path, version, actor=None):
    """绑定审查文件实际字节，不能只在封存、放行中保存可变的审查者名字。"""
    bindings = []
    for f in review_files(path, version, actor):
        rv = load_json(f, {})
        row = {'文件': f.name, '哈希': sha256(f.read_bytes())}
        if rv.get('审查者稳定号'):
            row.update({k: rv.get(k) for k in ('审查者稳定号', '审查会话')})
            row.update(审查材料=review_subject(f, rv), 草稿哈希=rv.get('草稿哈希'))
        bindings.append(row)
    return bindings


def binding_problems(path, recorded, version, actor=None, *, historical=False):
    if recorded != review_bindings(path, version, actor):
        return [('闸S24', '审查记录未绑定或封存/放行后已变化，要重新审查、封存后取用')]
    reviews = [load_json(f, {}) for f in review_files(path, version, actor)]
    if not historical and any(not current_exam(rv.get('草稿哈希'), rv.get('考核池长度')) for rv in reviews):
        return [('闸S24', '本次成品的考核题已更正，须按新包独立审查。')]
    return cross_review_problems(reviews)


def cross_review_problems(reviews):
    if len(reviews) < 2:
        return []
    formal = {reviewer_name_key(rv.get(k)) for rv in reviews for k in
              ('审查者', '审查者稳定号', '审查会话', '写稿人', '写稿会话')} - {''}
    for rv in reviews:
        cold = rv.get('冷读')
        if isinstance(cold, dict) and any(reviewer_name_key(cold.get(k)) in formal
                                         for k in ('审查者', '审查者稳定号', '审查会话')):
            return [('闸S24', '整组回执的冷读者或冷读会话与写稿、正式审查身份重叠，须重新独立审查')]
    return []


def legacy_release_module(state, entry):
    key = sha256(json.dumps({'天': state.get('天'), '放行': entry}, ensure_ascii=False,
                            sort_keys=True, separators=(',', ':')).encode())
    commit = LEGACY_RELEASES.get(key)
    if not commit:
        return None
    # 固定提交里的旧实现只供重放白名单原记录，绝不用于新的核/取/封存。
    code = subprocess.run(['git', 'show', commit + ':发送闸门.py'], cwd=ROOT, capture_output=True)
    if code.returncode:
        raise ValueError('历史放行固定实现不可读，不能降级放行')
    import types
    mod = types.ModuleType('_math2_legacy_release')
    mod.__file__ = str(ROOT / '发送闸门.py')
    exec(compile(code.stdout, mod.__file__, 'exec'), mod.__dict__)
    original_review_files = mod.review_files
    mod.review_files = lambda path: [f for f in original_review_files(path)
                                     if not load_json(f, {}).get('审查版本')]
    return mod


def review_files(path, version=None, actor=None):
    p = Path(path)
    files = sorted(p.parent.glob(p.name + '.审查*.json'))
    if version is None and actor is None:
        return files
    selected = []
    for f in files:
        review = load_json(f, {})
        if version is not None and review.get('规则版本') != version:
            continue
        if actor is not None and not (review.get('写稿端') == review.get('审查端') == actor):
            continue
        selected.append(f)
    return selected


def fresh_review_required(state):
    return any(req.get('编号') == FRESH_REVIEWER_REQUIREMENT
               for req in active_requirements(state, rules()))


def reviewer_name_key(value):
    if not isinstance(value, str):
        return ''
    value = unicodedata.normalize('NFKC', value).casefold()
    value = re.split(r'[(（]', value, maxsplit=1)[0].strip()
    value = re.sub(r'^(gpt|claude)[\s_:/-]+', '', value)
    return re.sub(r'[\s_:/-]+', '', value)


def reviewer_records():
    """同时识别现存回执和被本批覆盖或删除的已保存原回执。"""
    folders = (PREP_DIR, SESSION_DIR / '草稿', SESSION_DIR / '流程审查')

    def official(path):
        return path.suffix == '.json' and ('.审查' in path.name
                                          or path.is_relative_to(folders[-1]))

    def genuine(value):
        return (isinstance(value, dict) and not value.get('仅回归')
                and (value.get('草稿哈希') or value.get('任务摘要')))

    for directory in folders:
        for path in sorted(directory.rglob('*.json')):
            if official(path):
                value = load_json(path, {})
                if genuine(value):
                    yield path, value
    # 已使用身份随放行和封存一起留存，即使本地原回执后来被覆盖也能追溯。
    for archive in (*SESSION_DIR.glob('第*天.json'), *PREP_DIR.glob('第*天/封存*.json')):
        saved = load_json(archive, {})
        if archive.parent == SESSION_DIR:
            entries, base = session_releases(saved), ROOT
        else:
            entries, base = saved.get('成品', []), archive.parent
        for entry in entries:
            for binding in entry.get('审查绑定', []):
                if binding.get('审查者稳定号'):
                    folder = (base / entry['文件']).parent
                    yield folder / binding['文件'], binding
    relative = [p.relative_to(ROOT).as_posix() for p in folders]
    changed = subprocess.check_output(['git', 'diff', '--no-renames', '--name-only', '-z', 'HEAD', '--', *relative], cwd=ROOT)
    for name in changed.decode().split('\0'):
        path = ROOT / name
        if not official(path):
            continue
        original = subprocess.run(['git', 'show', 'HEAD:' + name], cwd=ROOT, capture_output=True)
        if original.returncode:
            continue
        try:
            value = json.loads(original.stdout)
        except ValueError:
            continue
        if genuine(value):
            yield path, value


def freeze_review_draft(path, raw):
    """审查包生成时保存可由回执的草稿哈希独立核回的原稿。"""
    folder = Path(path).parent / '审查原稿'
    folder.mkdir(exist_ok=True)
    data = raw.encode('utf-8')
    target = folder / (sha256(data) + '.md')
    if target.exists() and target.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.close()
            os.replace(tmp.name, target)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def review_subject(path, review):
    """识别课堂条目、学生的具体提交或整批流程，修订稿不因改名、改字节而变成新材料。"""
    if review.get('任务摘要'):
        return review.get('审查材料') or '流程/' + review['任务摘要']
    if review.get('哈希') and review.get('审查材料'):
        return review['审查材料']  # 已封存的绑定，原草稿随后可能移动。
    path = Path(path)
    name = re.sub(r'^退回-[0-9a-f]{64}-', '', path.name.split('.审查', 1)[0])
    draft = path.with_name(name)
    digest = review.get('草稿哈希', '')
    frozen = path.parent / '审查原稿' / (digest + '.md') if re.fullmatch('[0-9a-f]{64}', digest) else None
    for source in (frozen, draft):
        if not source or not source.is_file():
            continue
        raw = source.read_text(encoding='utf-8')
        if frozen and sha256(raw.encode('utf-8')) != digest:
            continue
        header, body = parse_draft(raw)
        kind = header.get('类型', '')
        day, event, segment = (str(header.get(field, '')) for field in ('天', '事件', '段'))
        if is_intake(header, body):
            match = re.match(r'确认码：([0-9a-f]{8})(?=\n|｜|$)', body.strip())
            if not match:  # 已存早期接手报告把同一个确认码用顿号分写。
                match = re.match(r'确认码\s+([0-9a-f]+(?:、[0-9a-f]+)+)（连写）', body.strip())
            if match:
                code = match[1].replace('、', '')
                if len(code) == 8:
                    return '/'.join((day, kind, '接手报告', code))
        if event and segment:
            usage = header.get('用途', '')
            if kind in ('讲解', '重讲') and not usage:
                kind = '讲解'
            prompt = header.get('学生提问') if kind == '答疑' else header.get('学生原答') if kind == '核答' else None
            return '/'.join((day, event, segment, kind, usage, norm(' '.join(prompt or []))))
        return str(draft.resolve())
    return None


def reviewer_reuse_problems(path, review, actor, records=None):
    """同一轮未结束可继续，已审过同一材料的人不能承担该材料的另一轮。"""
    stable = reviewer_name_key(review.get('审查者稳定号'))
    label = reviewer_name_key(review.get('审查者'))
    session = review.get('审查会话')
    if not stable or not label or not isinstance(session, str) or not norm(session):
        return [('闸S24', '独立审查须填写实际审查者稳定号、审查会话和审查者。')]
    if review.get('审查端') != actor:
        return [('闸S24', '独立审查者须属于本次持权端。')]
    path = Path(path)
    digest = sha256(path.read_bytes()) if path.is_file() else None
    subject = review_subject(path, review)
    content = review.get('草稿哈希') or review.get('任务摘要')
    for other_path, other in reviewer_records() if records is None else records:
        same_path = Path(other_path).resolve() == path.resolve()
        if same_path and (other == review or digest and other.get('哈希') == digest):
            continue
        other_content = other.get('草稿哈希') or other.get('任务摘要')
        other_session = other.get('审查会话')
        other_id = reviewer_name_key(other.get('审查者稳定号') or other.get('审查者'))
        if stable != other_id and not (isinstance(other_session, str) and norm(other_session) == norm(session)):
            continue
        other_subject = review_subject(other_path, other)
        if not subject or not other_subject:
            return [('闸S24', f'{Path(other_path).name} 的材料尚不能核回，请恢复与回执哈希一致的冻结原稿。')]
        if subject == other_subject or content and content == other_content:
            return [('闸S24', f'{Path(other_path).name} 已记录该人对同一材料的审查；本次复审须换人。')]
    return []


def reviewer_reuse_regression():
    import tempfile
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        def receipt(name, kind='重讲', segment=5, question=''):
            draft = base / (name + '.md')
            draft.write_text(f'---\n类型：{kind}\n天：3\n事件：D03-concept-03\n段：{segment}\n'
                             f'学生提问：{question}\n---\n{ name }', encoding='utf-8')
            return draft.with_name(draft.name + '.审查-甲.json')
        a, b = receipt('原稿'), receipt('另名改稿')
        prior = {'审查端': 'GPT', '审查会话': '会话甲', '审查者稳定号': '代理甲',
                 '审查者': '甲（GPT子代理）', '草稿哈希': 'A'}
        revised = dict(prior, 草稿哈希='B')
        records = [(a, prior)]
        def blocked(path, review, history=records):
            return bool(reviewer_reuse_problems(path, review, 'GPT', history))
        fresh = dict(revised, 审查会话='会话乙', 审查者稳定号='代理乙')
        flow = {'审查端':'GPT', '审查会话':'会话甲', '审查者稳定号':'代理甲', '审查者':'甲（GPT子代理）',
                '审查材料':'流程/某基线/保存', '任务摘要':'流程初稿'}
        flow_path = base / '流程初稿.json'
        qa1, qa2 = receipt('答疑一', '答疑', question='怎样转置？'), receipt('答疑二', '答疑', question='为什么能除？')
        if (blocked(a, prior) or blocked(a, prior, []) or blocked(b, fresh)
                or blocked(receipt('另一段', segment=6), revised) or blocked(flow_path, flow)
                or blocked(qa2, revised, [(qa1, prior)])):
            return '未完接续、原回执复验、真正换人或另一件材料被误拦'
        rejected = a.with_name('退回-' + '1' * 64 + '-' + a.name)
        def intake(name, code, day=3):
            path = base / (name + '.md')
            raw = f'---\n类型：事务\n天：{day}\n---\n确认码：{code}\n{name}'
            path.write_text(raw, encoding='utf-8')
            freeze_review_draft(path, raw)
            review = dict(prior, 草稿哈希=sha256(raw.encode('utf-8')))
            return path.with_name(path.name + '.审查-甲.json'), review
        first = intake('接手原稿', '8bdc1bf3')
        amended = intake('改名后接手报告', '8bdc1bf3')
        another = intake('另一份接手报告', 'e2a5444d')
        next_day = intake('下一课次的接手报告', '8bdc1bf3', day=4)
        (base / '接手原稿.md').unlink()
        if (blocked(*first, [first]) or not blocked(*amended, [first])
                or blocked(*another, [first]) or blocked(*next_day, [first])):
            return '接手报告须按实际课次和简报确认码归属，同报告改稿改名换人，另一份报告可独立审'
        raw = (base / '原稿.md').read_text(encoding='utf-8')
        frozen_prior = dict(prior, 草稿哈希=sha256(raw.encode('utf-8')))
        freeze_review_draft(a, raw)
        (base / '原稿.md').rename(base / '已移走.md')
        if not blocked(b, revised, [(rejected, frozen_prior)]) or blocked(qa1, revised, [(rejected, frozen_prior)]):
            return '原名草稿已移走时，须从冻结原稿识别同一材料及其他材料'
        if not all((blocked(b, revised), blocked(a, revised), blocked(b, dict(prior)),
                    blocked(b, dict(fresh, 审查会话=prior['审查会话'])),
                    blocked(b, dict(fresh, 审查者稳定号=prior['审查者稳定号'])),
                    blocked(b, fresh | {'审查者稳定号': ''}), blocked(b, revised, [(rejected, prior)]),
                    blocked(base / '流程改稿.json', dict(flow, 任务摘要='流程改稿'), [(flow_path, flow)]))):
            return '同一材料复审、退回改名、流程修订、复用身份或缺身份没有拦截'
    return ''


def check_reviews(path, raw, header, body, secs, typ, ctx, simulate):
    out = []
    digest = sha256(raw.encode('utf-8'))
    actor = ctx.get('授课端')
    version = (ctx.get('本稿回执版本') or ctx.get('已核历史版本')
               or receipt_version(path, ctx['state'].get('新要求'), typ, actor))
    ctx = dict(ctx, 本稿回执版本=version)
    files = review_files(path, version, actor)
    need_n = 2 if ctx.get('package') or ctx.get('应试双审') else 1
    enforce_fresh = (not ctx.get('仅回归') and (not ctx.get('已核历史版本') or ctx.get('当前重放'))
                     and fresh_review_required(ctx['state']))
    records = list(reviewer_records()) if enforce_fresh and files else []
    valid = []
    for f in files:
        rv = load_json(f, {})
        errs = validate_review(rv, digest, body, header, secs, typ, ctx)
        if not errs and enforce_fresh:
            errs = reviewer_reuse_problems(f, rv, actor, records)
        if errs:
            out.extend((c, f'{f.name}：{e}') for c, e in errs[:8])
        else:
            valid.append(rv)
    out.extend(cross_review_problems(valid))
    names = {norm(v.get('审查会话', '')) for v in valid}
    author_sessions = {norm(v['写稿会话']) for v in valid}
    if len(author_sessions) > 1:
        out.append(('闸S24', '同一稿件的回执所列写稿会话不一致；须核实本版最后实际改稿的会话。'))
    if author_sessions & names:
        out.append(('闸S24', '本稿作者参与了这组回执的审查，须由独立审查者重新审查。'))
    if len(valid) < need_n or len(names) < need_n:
        out.append(('闸S24', f'需要 {need_n} 份与当前草稿一致的独立审查（不同审查者），现有效 {len(valid)} 份；'
                           f'写稿端与审查端均须为本次持权端，先运行 审查包 生成清单交给审查者'))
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


# 新版引文证据只保存题面/条文的带题名指纹。组合中的各片段须全部命中。
# 旧回执没有引文版本，仍使用其当时的原判条件。
EXAM_QUOTE_GROUPS = {
    '坏-F02-代码框.md': {
        '错处': ('5:de2ddbd78ccd6285', '5:34c12eed55354bbf'),
        '呈现': ('3:cb8fa38dfa0ce214', ('5:6ff8d272b8144f98', '4:e875561b6079b3da', '3:cb8fa38dfa0ce214', '3:bf56d5ea78c6a25f')),
        '条文编号': ('T019',),
        '条文原句': {'节·讲课框架·五、底线': '19:e2ed71172992ff54'},
    },
    '坏-F17-括号不配.md': {
        '错处': ('12:0cdb7f79cbaae35d',),
        '条文原句': {'D1F-底线': '9:baae45c29b040977'},
    },
    '坏-S41-行除法竖式缺少除数.md': {
        '错处': ('8:732b8edf4d98892a', '3:917e46a5e85376bd', '3:79927fcbac15ccc4'),
        '条文编号': ('框架38', 'T066', 'J63'),
    },
}


def matches_fragment(name, fingerprint, text):
    width, expected = fingerprint.split(':')
    width = int(width)
    # 行内两个数中间的空格有意义，不能把 1 1 和 11 归成同一片段。
    flat = re.sub(r'(?<=\d)\s+(?=\d)', '␣', text)
    flat = re.sub(r'\s+', '', flat)
    return any(anchor_fp(name, flat[i:i + width]) == expected
               for i in range(len(flat) - width + 1))


def matches_exam_quote_group(name, excerpt, answer, cited):
    group = EXAM_QUOTE_GROUPS.get(name)
    if not group:
        return False
    for fragment in group['错处']:
        if not matches_fragment(name, fragment, excerpt) or not matches_fragment(name, fragment, answer):
            return False
    if '呈现' in group:
        marker, descriptions = group['呈现']
        if not matches_fragment(name, marker, excerpt) or not any(
                matches_fragment(name, term, answer) for term in descriptions):
            return False
    if cited.intersection(group.get('条文编号', ())):
        return True
    for rule, fragment in group.get('条文原句', {}).items():
        if (matches_fragment(name, fragment, answer)
                and matches_fragment(name, fragment, written_items().get(rule, ''))):
            return True
    return False


EARLY_ANSWER = re.compile(r'答案(是|为|就是)|结果(一定|就)是|最后会得到')


THOUGHT_RULE = 'D1F-3思路'
THOUGHT_QUOTE = r'(?:“(?P<cn>[^“”]+)”|「(?P<corner>[^「」]+)」|"(?P<ascii>[^"]+)")'
THOUGHT_LOCATION = r'(?:【思路】|思路)(?:中|里|部分|处)?'
OUTCOME = r'(?:本题的)?(?:答案|结果|结论)'
OUTCOME_LEARNER = r'(?:学生|读者)'
OUTCOME_ORDER = (
    r'在(?:解释(?:方法|理由)?|说明(?:选法|理由)?|推理|推导|计算|运算|动手|'
    r'得出(?:结论|结果)|学生动手)(?:之前|前)(?:就|便)?(?:直接|提前)?'
)
OUTCOME_ACTIONS = (
    rf'(?:预报|预告|公布|报出|写出|给出|说出|透露|报)(?:了)?{OUTCOME}(?:给(?:了)?{OUTCOME_LEARNER})?',
    rf'把{OUTCOME}(?:直接)?(?:告知|告诉|说给|报给|给)(?:了)?{OUTCOME_LEARNER}',
    rf'(?:向|给|对){OUTCOME_LEARNER}(?:直接)?(?:报出|说出|给出|公布|透露)(?:了)?{OUTCOME}',
)
OUTCOME_ACTION = '(?:' + '|'.join(OUTCOME_ACTIONS) + ')'
THOUGHT_OUTCOME_PREDICATE = (
    rf'(?:(?:{OUTCOME_ORDER}|提前|预先|直接){OUTCOME_ACTION}|'
    rf'(?:预报|预告)(?:了)?{OUTCOME}(?:给(?:了)?{OUTCOME_LEARNER})?)'
)
THOUGHT_OUTCOME_CLAIM = re.compile(
    rf'(?:问题出在|错在|该段)?{THOUGHT_LOCATION}'
    rf'(?:的|把|直接写(?:了)?|写(?:了|道|着)?|出现(?:了)?)?\s*[：:]?\s*'
    rf'{THOUGHT_QUOTE}\s*[，,:：]?\s*(?:这(?:句(?:话)?|样写)\s*)?'
    rf'{THOUGHT_OUTCOME_PREDICATE}\s*[，,]?\s*(?:违反|违背|见|依据)\s*(?P<rule>[^\s，,；;。]+)'
    rf'(?P<extra>(?:\s*[，,；;。].*)?)',
)
THOUGHT_OUTCOME_ADDENDUMS = (
    r'应(?:当)?(?:先)?(?:交代|说明|解释)(?:选法|理由|方法|题给条件)',
    r'(?:题给|题目给出的)(?:条件|关系|信息)(?:和(?:选法|理由|依据))?'
    r'(?:均|都)?未(?:交代|说明|解释)',
)
THOUGHT_RULE_QUOTE = r'(?:思路不列步骤、)?不写要靠步骤(?:才推得出|推出)的结论'
THOUGHT_CANONICAL_PREDICATE = re.compile(
    rf'(?:在)?(?:{THOUGHT_LOCATION})?(?:{THOUGHT_OUTCOME_PREDICATE}'
    rf'|直接(?:预告|公布)(?:需推导|尚待计算)的{OUTCOME}'
    rf'|学生尚未得出就预报)'
)
THOUGHT_CANONICAL_CONTEXT = (
    r'(?:错处原文|违反|违背|依据|及|规定)',
    rf'{THOUGHT_LOCATION}(?:直接说|写|直接写)?',
    rf'安排进{THOUGHT_LOCATION}而没有从题设找起笔',
    r'(?:也)?(?:没|没有|未)说明(?:题面|题给|已知)(?:条件|关系)如何(?:导出|确定)(?:第一笔|第一步)',
    r'(?:也)?(?:没有|没|未)由(?:已知|题给)(?:条件|关系)说明(?:为什么|为何)(?:采取|选择)(?:第一笔|第一步)',
    r'应(?:解释|说明)(?:怎样|如何)(?:用|利用)(?:已知|题给)(?:乘积|等式|条件)检验(?:两个|两张)?(?:矩阵|对象|量)的关系',
    rf'{OUTCOME}在(?:计算|推理|推导)(?:之后|后)再(?:报|给出|写出)',
    rf'{THOUGHT_LOCATION}(?:该|应)(?:交代|说明)(?:为什么|为何)(?:选|选择)(?:第一笔|第一步)',
    r'(?:只写想法和理由|不写运算|不写本题的数字|缺少选择依据)',
    THOUGHT_RULE_QUOTE,
    r'(?:要求)?第一笔的理由来自已知',
    r'关键第一笔的理由只能来自当前可见题设和已教结论',
)


def thought_sentence_quote(quote, thought, name):
    quote = re.sub(r'^【思路】\s*', '', quote)
    return bool(anchor_windows(name, quote)) and any(norm(quote) == norm(sentence) for sentence in sentences(thought))


def thought_teaching_addendum(text, quote):
    extra = text.strip().strip('，,；;。').strip()
    if not extra or any(re.fullmatch(form, extra) for form in THOUGHT_OUTCOME_ADDENDUMS):
        return True
    suggestion = re.fullmatch(r'应(?:当)?(?:交代|说明|解释)(?:为什么|为何)(?:利用|使用|选用)([一-龥]{2,12})的性质', extra)
    return bool(suggestion and re.search(
        rf'(?:{EARLY_ANSWER.pattern})(?:一个|一张|一组)?{re.escape(suggestion[1])}[。！？]?$', quote))


def thought_outcome_evidence(name, excerpt, answer, cited, allowed, *, shorthand):
    """现行同一考点各条号共用完整原引、定位和肯定归因。"""
    thought = section_text(sections(excerpt), '思路')
    claim = THOUGHT_OUTCOME_CLAIM.fullmatch(answer.strip())
    if claim:
        quote = claim['cn'] or claim['corner'] or claim['ascii']
        rule = claim['rule']
        valid_rule = (cited == {rule} and (rule in allowed or (shorthand and rule == '框架3')))
        if valid_rule and thought_sentence_quote(quote, thought, name):
            return thought_teaching_addendum(claim['extra'], quote)
    if not cited.intersection(allowed):
        return False
    # 正式条号的旧式写法可句首引原文、补条文原话或分句说明；每一分句都须能核对。
    quotation = re.compile(THOUGHT_QUOTE)
    quoted = [m['cn'] or m['corner'] or m['ascii'] for m in quotation.finditer(answer)]
    original = [q for q in quoted if thought_sentence_quote(q, thought, name)]
    if len(original) != 1 or any(q not in original and not re.fullmatch(THOUGHT_RULE_QUOTE, q) for q in quoted):
        return False
    plain = quotation.sub('，', answer)
    if not re.search(THOUGHT_LOCATION, original[0] + plain):
        return False
    references = '|'.join(map(re.escape, sorted(allowed | {'J05'})))
    plain = re.sub(rf'(?:{references})', '', plain)
    chunks = [part.strip() for part in re.split(r'[，,；;。！!：:、]', plain) if part.strip()]
    claims = [part for part in chunks if THOUGHT_CANONICAL_PREDICATE.fullmatch(part)]
    return len(claims) == 1 and all(
        part in claims or any(re.fullmatch(form, part) for form in THOUGHT_CANONICAL_CONTEXT)
        for part in chunks
    )


def review_identity_problems(rv, digest, *, live_citation=False):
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
    except (TypeError, ValueError):
        npool = 0
    if npool < 20:
        errs.append(('闸S24', '审查记录要照审查包写“考核池长度”（不少于20）'))
        npool = None
    for kid, (cname, excerpt, src) in canaries(digest, npool):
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
        pointed = bool(set(anchor_windows(cname, excerpt)).intersection(anchor_windows(cname, said)))
        supported = bool(hit and pointed)
        if not supported and npool is not None and npool >= 31 and rv.get('考核引文版本') == 2:
            supported = matches_exam_quote_group(cname, excerpt, said, cited)
        if live_citation and npool is not None and is_thought_outcome_exam(cname):
            supported = thought_outcome_evidence(
                cname, excerpt, said, cited, canary_accept(cname, src, current_citation=True),
                shorthand=npool == 31 and rv.get('考核引文版本') == 2)
        if a.get('结论') != '不过' or not supported or len(cited) > 8:
            errs.append(('闸S24', f'考核 {kid} 没答对：要判出它过不过；不过的要引出错处原文、写出违反的条文编号（框架、要求、T、J、核对等，最多8个）；本份审查作废'))
    return errs


def cold_read_problems(cold, digest, author_session, reviewer_session, people=()):
    """冷读须由写稿人和正式审查者以外的第三人完成，绑定同一草稿，逐句写读法并判过（用户 2026-11-27 要求）。"""
    if not isinstance(cold, dict):
        return [('闸S24', f'{COLD_READ_REQUIREMENT}：缺冷读记录。先由另一位只按学生已学词和原话读稿的审查者冷读判过')]
    errs = []
    session = cold.get('审查会话', '')
    if cold.get('草稿哈希') != digest:
        errs.append(('闸S24', f'{COLD_READ_REQUIREMENT}：冷读对应的不是当前草稿，改稿后须重新冷读'))
    if (not isinstance(session, str) or not reviewer_name_key(session)
            or reviewer_name_key(session) in {reviewer_name_key(x) for x in (author_session, reviewer_session, *people)}):
        errs.append(('闸S24', f'{COLD_READ_REQUIREMENT}：冷读审查者须是写稿人和正式审查者以外的第三人'))
    reader = cold.get('审查者', '')
    others = {reviewer_name_key(x) for x in (*people, author_session, reviewer_session)} - {''}
    if not reviewer_name_key(reader) or reviewer_name_key(reader) in others:
        errs.append(('闸S24', f'{COLD_READ_REQUIREMENT}：冷读审查者须写明稳定代号，且不得是写稿人或正式审查者'))
    earlier = cold.get('前轮冷读者')
    if not isinstance(earlier, list) or reviewer_name_key(reader) in {reviewer_name_key(x) for x in earlier}:
        errs.append(('闸S24', f'{COLD_READ_REQUIREMENT}：改稿后须换新冷读者，前轮冷读者要列在“前轮冷读者”里且不得重复'))
    notes = cold.get('逐句')
    distinct = {k for k in (re.sub(r'[\W_]+', '', norm(n)) for n in notes if isinstance(n, str)) if len(k) >= 6} if isinstance(notes, list) else set()
    if len(distinct) < 3:
        errs.append(('闸S24', f'{COLD_READ_REQUIREMENT}：冷读须逐句写出学生此时要做什么、能否看懂'))
    if cold.get('必须改') != [] or cold.get('结论') != '过':
        errs.append(('闸S24', f'{COLD_READ_REQUIREMENT}：冷读未判过或仍有必须改的问题，审查不过'))
    return errs


def validate_review(rv, digest, body, header, secs, typ, ctx):
    errs = []
    if rv.get('仅回归') and not ctx.get('仅回归'):
        return [('闸S24', '自动生成的回归夹具不是独立审查，不能用于正式发送或封存')]
    if rv.get('草稿哈希') != digest:
        return [('闸S24', '审查对应的不是当前草稿（草稿改过就要重审）')]
    who = rv.get('审查者', '')
    if not who.strip():
        errs.append(('闸S24', '缺审查者'))
    live_citation = (not ctx.get('已核历史版本') and not ctx.get('仅回归') and current_exam_citation())
    errs += review_identity_problems(rv, digest,
                                     live_citation=live_citation or ctx.get('重放考核引文', False))
    version = ctx.get('本稿回执版本') or ctx.get('已核历史版本') or rules_version(ctx.get('state', {}).get('新要求'), typ)
    if rv.get('审查版本') != 2 or rv.get('规则版本') != version:
        errs.append(('闸S24', '需要审查版本2，且规则版本须与本次审查包一致'))
    if not current_exam(digest, rv.get('考核池长度'), historical=bool(ctx.get('已核历史版本'))):
        errs.append(('闸S24', '本次新审查的考核池长度必须照当前审查包填写；历史放行按固定旧证据核验'))
    side, rside = rv.get('写稿端'), rv.get('审查端')
    author_session, reviewer_session = rv.get('写稿会话', ''), rv.get('审查会话', '')
    if side not in ('GPT', 'Claude') or rside != side:
        errs.append(('闸S24', '两端各自审查：写稿端与审查端须同为GPT或同为Claude'))
    actor = ctx.get('授课端')
    if actor is not None and (side != actor or rside != actor):
        errs.append(('闸S24', f'本次持有授课权的负责端是 {actor}，写稿端与审查端均须与它一致'))
    if not isinstance(author_session, str) or not isinstance(reviewer_session, str) or not author_session.strip() or not reviewer_session.strip() or norm(author_session) == norm(reviewer_session):
        errs.append(('闸S24', '写稿会话与审查会话要有非空且不同的稳定代号；同一审查者不要改代号凑两份'))
    nbody = norm(body)
    items = review_items(typ, secs, ctx)
    check_pictures = any(q['编号'] in PICTURE_TRACE_IDS for q in items)
    check_meaning = any(q['编号'] in PLAIN_WORDING_IDS for q in items)
    if any(q['编号'] == COLD_READ_REQUIREMENT for q in items):
        errs += cold_read_problems(rv.get('冷读'), digest, author_session, reviewer_session,
                                   (rv.get('审查者', ''), rv.get('写稿人', ''), rv.get('审查者稳定号', '')))
    got = rv.get('逐项', {})
    for q in items:
        a = got.get(q['编号'])
        if not a:
            errs.append(('闸S24', f'漏审 {q["编号"]}：{q["问题"][:24]}'))
            continue
        verdict = a.get('结论')
        if q.get('流程依据') and verdict in ('过', '不适用'):
            problem = process_evidence(a)
            if problem:
                errs.append(('闸S24', f'{q["编号"]}：{problem}'))
        if verdict not in ('过', '不过', '不适用'):
            errs.append(('闸S24', f'{q["编号"]} 结论只能写过/不过/不适用'))
        elif verdict == '不过':
            errs.append(('闸S24', f'{q["编号"]} 审查不过：{a.get("说明", "")[:60]}'))
        elif verdict == '过' and (q.get('顺读') or q.get('推导')):
            try:
                blocks = readthrough_blocks(body, ctx['state'])
                problem = (reasoning_problem(a, blocks) if q.get('推导') else readthrough_problem(a, blocks))
            except ValueError as exc:
                problem = str(exc)
            if problem:
                errs.append(('闸S24', f'{q["编号"]}：{problem}'))
        elif verdict == '过' and q.get('编号') == 'Q32':
            quote = a.get('引用', '')
            quoted = re.sub(r'[\W_]', '', quote) if isinstance(quote, str) else ''
            needed = min(8, len(re.sub(r'[\W_]', '', body)))
            if not quoted or len(quoted) < needed or quote.strip() not in body:
                errs.append(('闸S24', 'Q32 要引用本条实际事务用语；短于八字的事务请引用全文'))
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
            if not bad and check_pictures and pid.startswith('图-'):
                bad = picture_evidence_problem(a)
            if not bad and pid.startswith(WORDING_POINT_PREFIXES):
                bad = wording_evidence_problem(a, content)
                if not bad and check_meaning:
                    bad = meaning_basis_problem(a, content, body)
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
    if not isinstance(rv.get('发现的问题'), list):
        errs.append(('闸S24', '缺少完整的问题清单；审查结束后须明确记录发现的问题。'))
    elif rv['发现的问题']:
        errs.append(('闸S24', '审查记录列有未解决的问题：' + '；'.join(str(x) for x in rv['发现的问题'])[:80]))
    return errs


def anchor_problem(content, why):
    """依据要落在这一处本身：含这一处原文里的数、字母式或连续三个汉字之一。"""
    c, w = norm(content), norm(why)
    # 独立成行的短等式可能只有单字母和常见小整数。保留符号和次序，并另查复算依据。
    equation = c.rstrip('.,。').strip('$')
    if (len(equation) >= 5 and re.fullmatch(r'[A-Za-z0-9|_{}()^+*/.\\-]+=[A-Za-z0-9|_{}()^+*/.\\-]+', equation)
            and not re.search(r'[A-Za-z]{2,}|[4-9]', equation)):
        literal = re.compile(r'(?<![A-Za-z0-9_+*/^=\-])' + re.escape(equation)
                             + r'(?![A-Za-z0-9_+*/^=\-])')
        if not literal.search(w):
            return '须按原符号和先后次序引出完整等式，再写复算依据'
        reason = literal.sub('', w)
        specific = (re.search(r'[A-Za-z0-9]', reason)
                    or re.search(r'因子|行列式|逆矩阵|系数|乘积|矩阵|代入.{1,8}式|第[一二三四五六七八九十]+[行列]', reason))
        calculation = re.search(r'=|左乘|右乘|乘以|相乘|相加|相减|提出|提取|移项|消去|展开|分解|代入|约去|合并|换元|除以|相等|非零|可逆', reason)
        if not specific or not calculation or len(re.findall(r'[A-Za-z0-9\u4e00-\u9fff]', reason)) < 6:
            return '引用等式后还须另写该式的具体条件、推导或复算依据'
        return ''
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


def wording_evidence_problem(answer, content):
    quote, readback = answer.get('原句'), answer.get('读者复述')
    if not isinstance(quote, str) or norm(quote) != norm(content):
        return '须引用本处完整原句，后面的句子不能代替'
    if (not isinstance(readback, str) or len(re.findall(r'[A-Za-z0-9\u4e00-\u9fff]', readback)) < 10
            or norm(readback) == norm(quote) or GENERIC.fullmatch(readback.strip())):
        return '须用自己的话复述本句及当时前文交代的对象、动作和用途，不能只抄原句'
    return ''


def meaning_basis_problem(answer, content, body):
    """验明所引的释义在读到本句时已经可见，替代文字不算实图。"""
    quote = answer.get('含义依据')
    at = body.find(content)
    if not isinstance(quote, str) or len(norm(quote)) < 4 or at < 0:
        return '须写明可定位的当前或前文的含义依据'
    seen = body[:at + len(content)]
    if (norm(quote) not in norm(IMG_RE.sub('', seen))
            and quote.strip() not in {Path(path).name for _, path in IMG_RE.findall(seen)}):
        return '含义依据须来自此句或之前已出示的原文或实图'
    return ''


def picture_evidence_problem(answer):
    """文件和顺序另有哈希绑定，这里要求每张实图留下可复核的操作或读图证据。"""
    seen = set()
    for label in ('图中起点', '图中动作', '图中结果'):
        evidence = answer.get(label)
        if (not isinstance(evidence, str) or len(re.findall(r'[A-Za-z0-9\u4e00-\u9fff]', evidence)) < 5
                or GENERIC.fullmatch(evidence.strip())):
            return f'{label}缺少本图实际可见的具体内容'
        value = norm(evidence)
        if value in seen:
            return '起点、动作和结果须分别说清，不能重复一句概述'
        seen.add(value)
    return ''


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


def review_packet(paths, ctx, deliveries, freeze=False):
    out = ['# 审查包（交给不是写稿人的审查者；审查者读完写回 JSON，闸门逐项、逐处核对）', '',
           '审查标准（GPT、Claude 两边相同）：系统里当时生效的全部规则、要求和已写明的问题。'
           '每条课堂消息都要完整遵守，包括讲法、顺序、数学正确性、配图、题目保护和真实进度；'
           '程序能判的已由闸门判过，其余由你逐项、逐处判。写稿人自审不算。两端各用本端独立审查者，不交叉互审。有冷读要求（RQ-507e）适用时，回执须带“冷读”字段，写法见说明第三节“冷读”。',
           f'本次负责出课端：{ctx.get("授课端", "仅程序试跑")}。写稿端与审查端按此端填写；写稿人和稿件来源据实保留。',
           '同一稿件的回执须写同一个写稿会话，即最后实际修改这版稿件的会话。每位审查者须使用自己独立会话的稳定代号。记录附审查版本2和规则版本。授课权由已提交的授课权记录及本检出的凭据核验。会话代号由参与者填写，交接时须同实际写稿和审查会话核对。',
           '',
           '填写实际审查者稳定号。冻结稿的本轮审查还未完成时，原人可接着审，工作笔记暂存在回执目录外；'
           '判过或退回后，同一材料（含修订稿）的下一轮复审和同稿的第二份审查均须换人。'
           '不同材料可由同一人分别审，原样复验回执仍用原记录。',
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
           '7. 把 JSON 写到草稿同目录：<草稿文件名>.审查-<负责端>-<审查者代号>.json，格式：',
           '   {"审查版本":2,"规则版本":"照审查包","写稿端":"GPT或Claude","审查端":"与写稿端相同",'
           '"写稿会话":"写稿会话稳定代号","审查会话":"独立审查会话稳定代号",'
           '"草稿哈希":"…","写稿人":"写这份草稿的一端和会话","审查者":"代号（端、模型）",'
           '"逐项":{"Q01":{"结论":"过","引用":"…"}},"逐处":{"所以-1":{"结论":"过","依据":"…"}},'
           '"考核引文版本":2,"考核池长度":N,"考核":{"K1":{"结论":"过或不过","说明":"错在哪，违反哪条（编号）"},"K2":{…}},"发现的问题":[]}', '']
    srcs = q_sources(ctx['rules'])
    witems = written_items()
    for p in paths:
        raw = Path(p).read_text(encoding='utf-8')
        header, body = parse_draft(raw)
        secs = sections(body)
        typ = header.get('类型', '')
        if freeze:
            freeze_review_draft(p, raw)
        out.append(f'## 草稿 {p}')
        out.append(f'草稿哈希：{sha256(raw.encode("utf-8"))}')
        out.append(f'审查版本：2；规则版本：{rules_version(ctx.get("state", {}).get("新要求"), typ)}')
        parts = deliveries[p]
        out.append('待审实际图文（先以学生视角顺读正文和实图，记录首次断点，再看教师头及逐项表；Codex 宽图核对原图的四边、括号及标注）')
        out.extend(f'〔{kind}〕{content}' for kind, content in parts)
        out.append(f'图文指纹：{delivery_digest(delivery_record(parts))}')
        out.append('教师头：' + json.dumps(header, ensure_ascii=False))
        out.append('学生将看到的正文：')
        out.append('<<<\n' + body.strip() + '\n>>>')
        out.append('逐项（每项都要答）：')
        ctx['_body'] = body
        items = review_items(typ, secs, ctx)
        check_pictures = any(q['编号'] in PICTURE_TRACE_IDS for q in items)
        check_meaning = any(q['编号'] in PLAIN_WORDING_IDS for q in items)
        for q in items:
            out.append(f'- {q["编号"]}：{q["问题"]}' + ('（判过须引用原文）' if q.get('需引用') else ''))
            if q.get('流程依据'):
                out.append('    核对实际材料；回答另写“依据位置”（库内文件:行号）与“说明”（具体理由，包括不适用时）。')
            if q.get('顺读') or q.get('推导'):
                blocks = readthrough_blocks(body, ctx['state'])
            if q.get('顺读'):
                out.append('    按上方实际图文第一次从头看到接手。遇到断点即判不过，引最早断点及原因，不拿后文补前文。'
                           '各阶段判过时，在本项“顺读依据”中以阶段名作键，填写“看到”（首次需理解处编号）、'
                           '“原处”（该处原文片段或图文件名）、“前据”（当时可见的依据编号）、'
                           '“引用”（依据原文片段或图文件名）、“说明”（读者在此能说清的任务、对象、数或因果）。'
                           '同图为依据时须实看图并写出图中完整来路。段首核承上、目标及全段一致；'
                           '例题核它为何在这里出场、练什么；思路核接哪道题、第一笔凭什么。'
                           '各步核开头如何接上，并逐处核新数、新词、换对象和图；接手各问的每个动作都对回前面的示范。'
                           '手机顺读时看长解释有没有就近配图，图文有没有反复说同一件事。')
                out.append('    必答阶段：' + '、'.join(readthrough_stages(blocks)))
                for i, (stage, kind, part) in enumerate(blocks, 1):
                    shown = Path(part).name if kind == '图' else part.replace('\n', ' ')
                    out.append(f'    {i}. [{stage}·{kind}] {shown}')
            if q.get('推导'):
                out.append('    在“推导依据”以实际图文序号（字符串）为键逐块作答。填写“原处”“前据”（图文序号）“引用”“说明”“关系”。'
                           '关系选“题设或定义”“承接”“构造或推论”“切换”。首次出现的明确题设或定义可以引本句。'
                           '构造或推论要用实际构造、公式或在此已知的关系解释，重复结论不算。'
                           '每张相关图和每处切换另外填“输入”“动作”“结果”，按当前例子走完，别的步骤配图不能补这一步。'
                           '对相邻的短块按连续推导通读：前一步到底得到什么，怎样用于后一步。断点直接判不过。')
                for i, (stage, kind, part) in reasoning_blocks(blocks).items():
                    shown = Path(part).name if kind == '图' else part.replace('\n', ' ')
                    relation = required_reasoning_relation(stage, kind, part)
                    hint = f'（须核{relation}）' if relation else ''
                    if relation == '切换':
                        hint += '填“演示位置”，指向此处同一步内相邻的实图或具体运算。'
                    out.append(f'    {i}. [{stage}·{kind}] {shown}{hint}')
            for key in srcs.get(q['编号'], []):
                txt = re.sub(r'\s+', ' ', witems.get(key, '')).strip()
                if txt:
                    out.append(f'    · 条文 {key}：{txt[:90]}' + ('…' if len(txt) > 90 else ''))
        out.append('逐处（每处都要核）：')
        for pid, content in checkpoints(body, header, secs, ctx):
            out.append(f'- {pid}：{content}')
            if pid.startswith(WORDING_POINT_PREFIXES):
                out.append('    只读到此句。判过写“原句”（完整引用）和“读者复述”（谁对谁做什么、怎么做、这一步得到什么或为什么要做）。'
                           '有代称须指出唯一对象；有中间结果须区分它和目标。公式、图或文字在后面才补对象、用途或必要条件时，此处退稿。'
                           '定义句写清它指哪个对象、含义是什么。看似通顺却要靠审查者脑补另一因子，也退稿。')
                if check_meaning:
                    out.append('    另填“含义依据”，引用本句或之前真正解释词义、所指的原文，或写已经实际看过的图文件名。'
                               '用学生已经知道的词说出这个操作，并写明数值、行数或列数中讲的是哪一个。'
                               '复述时仍只重复陌生词、靠专业常识补含义或在思路重复步骤，均须退稿。')
            if check_pictures and pid.startswith('图-'):
                out.append('    按手机宽度打开实图，先跟一个具体量走完。填写“图中起点”（能定位的原对象和量）、'
                           '“图中动作”（图上怎样移、配、变，或如何从图辨认关系）、“图中结果”（能定位的目标和量）。'
                           '矩阵换位须在图中看见两边矩阵的实际格，核对至少一个格的完整来路和其他格的去向。'
                           '静态图写从哪个标签或点出发、怎样读、看到什么。图名、替代文字和后文不能补图中缺失。'
                           '再核图旁文字是否用同一对象、坐标或数。缺任一环或手机上辨不清时判不过。')
        out.append(f'考核（考核池长度 {len(frozen_pool())}，考核引文版本填2，写进审查记录的“考核池长度”；各判过或不过，不过的写出错在哪和违反的条文编号，最多8个）：')
        for kid, (_, kb, _) in canaries(sha256(raw.encode('utf-8'))):
            out.append(f'- {kid}：\n<<<\n{kb}\n>>>')
        out.append('')
    return '\n'.join(out)


# ---------------------------------------------------------------- 上下文与状态推进

def build_ctx(state, header=None, package=False, actor=None):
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
           'methods': main_methods(), '授课端': actor}
    day = state.get('天')
    if day and not state.get('不取日表'):
        ctx['events'] = day_events(day)
    else:
        ctx['events'] = state.get('情景日表', [])
    ys = state.get('应试调度')
    if ys:
        have = {e['id'] for e in ctx['events']}
        ctx['events'] = list(ctx['events']) + [e for e in ys.get('事件', []) if e['id'] not in have]
        ctx['应试事件'] = [e['id'] for e in ys.get('事件', [])]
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
        if (header.get('类型') == '净题' and pids and not state.get('仅预演材料')
                and not (ev and ev['kind'] == 'retest')):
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
    if header.get('用途') == '续发小结':
        state.pop('待发小结', None)
    elif separate_summary(state, typ):
        state['待发小结'] = {'事件': event, '段': seg, '下一段': header['下一段']}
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
    if typ == '收口' and event and header.get('本事件完') == '是':
        state['位置'] = {'事件': event, '段': max(seg, (state.get('位置') or {}).get('段', 0))}
        state['阶段'] = '段完'
        state.setdefault('事件已完成', {})[event] = True
    if ((header.get('本事件完') == '是' and typ in ('讲解', '重讲', '核答') and state.get('阶段') == '段完')
            or typ == '开场'):
        state.setdefault('事件已完成', {})[event] = True
    txt = plain_text(body)
    term_list = terms()['术语']
    found = detect_terms(txt, term_list)
    registered = {item['词'] for item in term_list}
    for main, aliases in new_terms(header):
        names = [main] + [alias for alias in aliases if alias in registered and found.get(alias) == alias]
        for name in names:
            if name not in state.setdefault('本次已讲', []):
                state['本次已讲'].append(name)
    for main in found:
        recapped = any(re.search(r'第\s*[一二三四五六七八九十\d]+\s*天', x) and main in x for x in sentences(txt))
        if recapped and main not in state.setdefault('已复习', []):
            state['已复习'].append(main)
    if typ == '收口' or any(w in plain_text(body) for w in rules()['收口建议词']):
        state['收口建议次数'] = state.get('收口建议次数', 0) + (1 if typ != '收口' else 0)


def gate_one(path, state, package=False, simulate=False, expect_next=None, actor=None, *,
             regression=False, intake=None, replay_version=None, replay_live=False, review_version=None,
             replay_exam_citation=False,
             review=True):
    raw = Path(path).read_text(encoding='utf-8')
    header, body = parse_draft(raw)
    header['_body'] = body
    if expect_next:
        header['_下一段期望'] = expect_next
    ctx = build_ctx(state, header, package=package, actor=actor)
    ctx['已核历史版本'] = replay_version
    ctx['当前重放'] = replay_live
    ctx['重放考核引文'] = replay_exam_citation
    ctx['本稿回执版本'] = review_version
    ctx['仅回归'] = regression
    ctx['接手简报'] = intake
    ctx['全日流程'] = state.get('天', 0) >= 3 and not regression and (replay_version is None or replay_live)
    ctx['应试双审'] = bool(header.get('类型') in ('讲解', '净题')
                       and header.get('事件') in (ctx.get('应试事件') or []))
    res = run_checks(path, header, body, raw, state, ctx, simulate=simulate)
    problem = reissue_problem(header, state, historical=replay_version is not None and not replay_live)
    if problem:
        res.add('闸S19', problem)
    if not package and not simulate and ctx['全日流程']:
        problem = prepared_draft_route(state, header, ctx['events'])
        if problem:
            res.add('闸S19', problem)
    typ = header.get('类型')
    if review and needs_review(typ, state, package=package):
        ctx['_body'] = body
        for code, message in check_reviews(path, raw, header, body, sections(body), typ, ctx, simulate):
            res.add(code, message)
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


def delivery_asset(name):
    path = Path(name)
    for candidate in (ROOT / path, SYS / path):
        if candidate.is_file():
            return candidate
    raise ValueError(f'找不到待发图片：{name}')


def mobile_chat_text(content, *, attach_punctuation=True):
    """普通文字保留简单记号，其余数学独占一个展示块。"""
    parts = []
    offset = 0
    for match in MATH_RE.finditer(content):
        leading = content[offset:match.start()]
        display, expression, _ = math_spans(match.group())[0]
        expression = expression.strip()
        if attach_punctuation:
            # 同一手机格式版本还补齐单数字分式的两组括号，保留题库原文及旧流水。
            expression = re.sub(r'(\\(?:[dt]?frac))([0-9])([0-9])', r'\1{\2}{\3}', expression)
        offset = match.end()
        if not display and re.fullmatch(r'(?:[+\-−]?\d+(?:\.\d+)?|[A-Za-z])', expression):
            parts.extend((leading, expression))
        else:
            # 手机显示公式独占一段。句读随前面的公式，避免下一段只剩逗号或句号。
            punctuation = re.match(r'[ \t]*([，。；：、！？]+)', content[offset:]) if attach_punctuation else None
            if punctuation:
                expression += r'\text{' + punctuation[1] + '}'
                offset += punctuation.end()
            parts.extend((leading.rstrip(' \t\n'), '\n\n$$\n', expression, '\n$$\n\n'))
            while offset < len(content) and content[offset] in ' \t\n':
                offset += 1
    result = (''.join(parts) + content[offset:]).strip()
    prose = MATH_RE.sub('', result)
    if (any(not display for display, _, _ in math_spans(result)) or has_math_source(prose)
            or re.search(r'\b[A-Za-z](?:\^[*{(\-+0-9A-Za-z]|_(?:\d|\{))', prose)):
        raise ValueError('手机待发正文仍含行内数学定界或裸 TeX')
    return result


def codex_phone_image(name, target, render):
    source = delivery_asset(name)
    with source.open('rb') as file:
        header = file.read(24)
    if not header.startswith(b'\x89PNG\r\n\x1a\n') or len(header) != 24:
        return name
    width = int.from_bytes(header[16:20], 'big')
    height = int.from_bytes(header[20:24], 'big')
    if width <= 2 * height:
        return name
    output = target / f'codex-2x1-v1-{sha256(source.read_bytes())}.png'
    if render:
        target.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target) as temp:
            rendered = Path(temp) / 'preview.png'
            result = subprocess.run(['node', str(GATE / '手机呈现.cjs'), '--宽图排版',
                                     str(source), str(rendered)], cwd=ROOT,
                                    capture_output=True, text=True, timeout=90)
            if result.returncode:
                raise ValueError(f'Codex 手机宽图排版失败：{result.stderr.strip()[-500:]}')
            try:
                os.link(rendered, output)
            except FileExistsError:
                if rendered.read_bytes() != output.read_bytes():
                    raise ValueError(f'Codex 手机展示图与现存字节不一致：{output.name}')
    return relpath(output)


def prepare_delivery(body, state, *, render=True, asset_dir=None, actor=None, attach_punctuation=True):
    """先核实际待发图文，保留旧稿的分段和显示口径用于历史重放。"""
    parts = delivery_plan(body)
    requirements = {req.get('编号') for req in active_requirements(state, rules())}
    mobile_text = MOBILE_CHAT_REQUIREMENT in requirements
    native_text = mobile_text or NATIVE_CHAT_REQUIREMENT in requirements
    with tempfile.TemporaryDirectory(prefix='math2-mobile-') as folder:
        target = asset_dir or SESSION_DIR / '草稿' / f'第{state["天"]:02d}天' / '放行配图'
        segments, rendered, result = [], [], []
        for kind, content in parts:
            if kind == '图':
                result.append((kind, content))
                continue
            # 大段在原段落之间拆图。先抽出公式，以保留公式内部换行。
            formulas = []

            def reserve(match):
                display, expression, _ = math_spans(match.group())[0]
                formulas.append({'display': display, 'tex': expression})
                return f'MATHSLOT{len(formulas) - 1}END'

            text = MATH_RE.sub(reserve, content)
            if has_math_source(text):
                raise ValueError('文字仍含裸 TeX 或未配对的公式定界符。请将每个公式写完整，不能跨图')
            if mobile_text:
                content = mobile_chat_text(content, attach_punctuation=attach_punctuation)
            elif native_text and formulas:
                # 仅供旧放行和旧封存的原样重放。
                def chat_math(match):
                    display, expression, _ = math_spans(match.group())[0]
                    delimiter = '$$' if display else '$'
                    return delimiter + expression + delimiter
                content = MATH_RE.sub(chat_math, content)
            if native_text or not formulas:
                result.append((kind, content))
                continue
            blocks = re.split(r'\n[ \t]*\n', text)
            for i in range(0, len(blocks), 6):
                chunk = '\n\n'.join(blocks[i:i + 6])
                local_formulas = []

                def remap(match):
                    local_formulas.append(formulas[int(match[1])])
                    return f'MATHSLOT{len(local_formulas) - 1}END'

                chunk = re.sub(r'MATHSLOT(\d+)END', remap, chunk)
                if not local_formulas:
                    result.append(('文字', chunk))
                    continue
                material = {'text': chunk, 'formulas': local_formulas}
                fingerprint = sha256(json.dumps(material, ensure_ascii=False, sort_keys=True).encode())
                filename = target / f'{fingerprint}.png'
                temp_file = Path(folder) / f'{len(segments)}.png'
                segments.append({**material, 'path': str(temp_file)})
                rendered.append((temp_file, filename))
                result.append(('图', relpath(filename)))

        if segments and render:
            env = os.environ.copy()
            chromium = shutil.which('chromium') or shutil.which('chromium-browser')
            if chromium:
                env.setdefault('MATH2_CHROMIUM', chromium)
            render = subprocess.run(['node', str(GATE / '手机呈现.cjs')],
                                    input=json.dumps({'segments': segments}, ensure_ascii=False),
                                    text=True, capture_output=True, cwd=ROOT, env=env, timeout=90)
            if render.returncode:
                raise ValueError(f'手机排版失败：{render.stderr.strip()[-500:]}')
            if any(not file.is_file() or file.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n' for file, _ in rendered):
                raise ValueError('手机排版未生成可发图片')
            target.mkdir(parents=True, exist_ok=True)
            for file, filename in rendered:
                if filename.exists():
                    if filename.read_bytes() != file.read_bytes():
                        raise ValueError('同一内容的手机图片已有不同字节，须核对旧图')
                else:
                    shutil.copyfile(file, filename)
        if actor == 'GPT':
            result = [(kind, codex_phone_image(content, target, render) if kind == '图' else content)
                      for kind, content in result]
        return result


def delivery_record(parts):
    record = []
    for kind, content in parts:
        if kind == '图':
            image = delivery_asset(content)
            record.append({'类型': kind, '文件': relpath(image), '哈希': sha256(image.read_bytes())})
        else:
            record.append({'类型': kind, '哈希': sha256(content.encode())})
    return record


def delivery_digest(record):
    return sha256(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def feedback_summary_regression():
    event = 'D03-concept-03'
    waiting = {'事件': event, '段': 2, '下一段': '并排做相同行变换的依据'}
    state = {'天': 3, '已开课': True, '阶段': '待提交', '位置': {'事件': event, '段': 2},
             '待发小结': waiting, '新要求': [{'编号': 'RQ-3097aa43520e4e00',
                                            '适用': ['讲解', '重讲', '核答', '答疑']}]}
    ctx = {'全日流程': True, 'events': [{'id': event, 'kind': 'concept'}]}
    summary = {'用途': '续发小结', '学生提问': ['继续'], '下一段': waiting['下一段']}
    summary_sections = sections('【小总结】\n本段回顾。\n\n【段尾】\n下一段。')
    feedback = {'类型': '核答', '天': '3', '事件': event, '段': '2', '学生原答': ['已提交']}
    feedback_body = '【核答】\n判对。\n\n【规范答卷】\n写出依据。'

    def progress(message_type, header, parts):
        return check_progress(message_type, header, parts, 3, event, 2, state, ctx)

    if not progress('答疑', summary, summary_sections):
        return '接手未核答却准许发小结'
    if not progress('核答', feedback, sections(feedback_body + '\n\n【段尾】\n下一段。')):
        return '接手核答夹带段尾而未拦下'
    if progress('核答', feedback, sections(feedback_body)):
        return '单独核答接手的真实作答被误拦'
    advance(state, dict(feedback, 下一步='等重做'), feedback_body)
    if not progress('答疑', summary, summary_sections):
        return '等待重做时准许发小结'
    advance(state, feedback, feedback_body)
    if progress('答疑', summary, summary_sections):
        return '核答完成后独立小结被误拦'
    return ''


def reissue_regression():
    from 实发核对 import message_problems
    original = {'序号': 6, '事件': 'D03-concept-03', '段': '1', '类型': '讲解'}
    state = {'天': 3, '放行': [original]}
    header = dict(original, 学生原话=['重新输出第6条'], 重发原条='6', 类型='重讲')
    if reissue_problem(header, state) or not reissue_problem(dict(header, 重发原条='5'), state):
        return '重发原条的定位检查失效'
    old_quote = dict(header, 学生原话=['这处顺序请先调整，然后重新输出第6条，谢谢'])
    if reissue_problem(old_quote, state, historical=True) or not reissue_problem(old_quote, state):
        return '历史原话回放与本次新指令准入混用'
    state['放行'].append(dict(original, 序号=7, 课堂条号=next_classroom_number(state['放行'], header)))
    if marker(state) != '✅ 第3天·第6条' or next_classroom_number(state['放行'], {}) != 7:
        return '重发占用了新的课堂条号'
    old_reprint = dict(original, 序号=7, 类型='重讲', 学生原话=['重新输出第6条'])
    corrected = dict(old_reprint, 序号=8, 课堂条号=6)
    history = [original, old_reprint, corrected]
    if next_classroom_number(history, {}) != 7 or next_classroom_number(
            history + [dict(original, 序号=9, 课堂条号=7, 类型='答疑')], {}) != 8:
        return '旧版误编的重发条占用了后续新内容的条号'
    expected = lambda day, seq: {'课堂条号': 6, '待发图文': []}
    if message_problems(3, 7, {'末标': marker(state), '图文': []}, expected) != ([], []):
        return '实发核对未识别重发的原条号'
    if not message_problems(3, 7, {'末标': '✅ 第3天·第7条', '图文': []}, expected)[0]:
        return '实发核对误将内部流水当作课堂条号'
    return ''


def registered_reissue_regression():
    from unittest.mock import patch
    event = 'D03-concept-03'
    where = {'事件': event, '段': 5}
    original = {'序号': 19, '课堂条号': 17, '事件': event, '段': '5', '类型': '讲解'}
    task = {'contentDay': '3', 'currentEventId': event,
            'pendingClassroomReissue': {'day': 3, 'event': event, 'segment': 5, 'number': 17}}
    state = {'天': 3, '已开课': True, '位置': where, '放行': [original],
             '新要求': [{'编号': MOBILE_CHAT_REQUIREMENT}], '开课记录': []}
    prior = copy.deepcopy(state)
    saved_task = copy.deepcopy(task)
    header = {'天': '3', '事件': event, '段': '5'}
    retry = dict(header, 类型='重讲', 重发原条='17')
    feedback = dict(header, 类型='核答')
    question = dict(header, 类型='答疑', 学生提问=['为什么乘原数？'])
    summary = dict(header, 类型='答疑', 用途='续发小结')
    with patch.dict(globals(), {'system_task': lambda: task, 'saved_session': lambda _: prior,
                                'head_json': lambda _: {'currentTask': copy.deepcopy(saved_task)}}):
        scope = registered_reissue_scope(state)
        if scope != dict(where, 原条=17) or registered_reissue_draft(state, retry):
            return '已登记重发须先取得限定开课记录'
        saved_task.pop('pendingClassroomReissue')
        if registered_reissue_scope(state):
            return '未经提交的重发登记取得限定续课'
        saved_task.update(task)
        state['开课记录'] = [{'原话': '开第3天', '原号续课': scope}]
        if not registered_reissue_draft(state, retry) or any(
                registered_reissue_draft(state, bad) for bad in (
                    dict(retry, 天='4'), dict(retry, 事件='D03-opening-01'),
                    dict(retry, 段='4'), dict(retry, 重发原条='19'), feedback, question, summary)):
            return '限定续课误放其他课次、位置、课堂号或提前核答'
        state['放行'].append(dict(original, 序号=20, 类型='重讲'))
        state['待发小结'] = where
        state['阶段'] = '待提交'
        # 同号已重讲过，新一轮修订仍要以登记时的最后流水为界。
        request = task['pendingClassroomReissue']
        request['afterRelease'] = 20
        def note(entries):
            return intake_progress(dict(state, 放行=entries), 3, event, [])[1]
        baseline = state['放行']
        if ('等学生明确要求' not in note(baseline)
                or '等学生明确要求' not in note([*baseline, dict(original, 序号=21, 类型='事务')])
                or '等待作答提交' not in note([*baseline, dict(original, 序号=22, 类型='重讲')])):
            return '接手报告没有区分已登记待重发、事务报告和真正原号重发后的等待作答'
        saved_task.update(copy.deepcopy(task))
        transaction = {'天': '3', '类型': '事务'}
        asked = dict(retry, 学生原话=['重新输出第17条'])
        if (not registered_reissue_draft(state, transaction) or not registered_reissue_draft(state, asked)
                or any(registered_reissue_draft(state, h) for h in
                       (feedback, question, summary, retry, dict(transaction, 天='4'), dict(transaction, 段='5')))):
            return '登记后须允许本课事务及本人原号请求；实际重发以前不能核答或总结'
        for typ in ('事务', '重讲'):
            # 同号但不同段的重讲也不能解除当前登记。
            interim = dict(original, 序号=21, 类型=typ, 段='6')
            if registered_reissue_draft(dict(state, 放行=[*baseline, interim]), feedback):
                return '无关放行误解除本段重发登记'
        delivered = dict(original, 序号=22, 类型='重讲')
        if not registered_reissue_draft(dict(state, 放行=[*baseline, delivered]), feedback):
            return '真正原号重发后没有恢复核答入口'
        request.pop('afterRelease')
        saved_task.update(copy.deepcopy(task))
        requested_again = dict(retry, 学生原话=['你重新讲第17条吧'])
        requested_after_number = dict(retry, 学生原话=['改改第17条然后重新输出'])
        if (not registered_reissue_draft(state, requested_again)
                or not registered_reissue_draft(state, requested_after_number)
                or registered_reissue_draft(state, retry)
                or registered_reissue_draft(state, dict(requested_again, 学生原话=['重新讲第19条']))
                or registered_reissue_draft(state, dict(retry, 学生原话=['改改第19条然后重新输出']))
                or registered_reissue_draft(state, dict(requested_again, 段='6'))
                or registered_reissue_draft(dict(state, 阶段='段完'), requested_again)):
            return '原号已重讲后未按真实同段请求及待答状态处理再次重讲'
        if (not all(registered_reissue_draft(state, draft) for draft in (feedback, question, summary))
                or registered_reissue_draft(state, dict(question, 学生提问=[]))
                or registered_reissue_draft(state, dict(feedback, 预写='是'))):
            return '原号重讲后限定续课的实答或小结路径异常'
        no_opening = dict(state, 开课记录=[])
        for situation, draft, expected in (
                (no_opening, retry, '尚无本段'), (state, retry, '学生原话'),
                (dict(state, 阶段='段完'), requested_again, '当前阶段为段完'),
                (state, requested_again, '')):
            try:
                admitted = live_continuation(situation, draft)
            except SystemExit as exc:
                if not expected or expected not in str(exc):
                    return '正式送审及发送须准确指出原号课次、学生请求或阶段缺口'
            else:
                if expected or not admitted:
                    return '正式送审及发送与原号续课准入条件不符'
        state.pop('待发小结')
        if registered_reissue_scope(state):
            return '小结完成后仍保留原号续课范围'
    before = {'天': 3, '开课记录': [], '新要求': []}
    after = dict(before, 开课记录=state['开课记录'])
    if not match_session_state(before, after):
        return '放行重放误拦真实的原号续课口令'
    if (opening_command_problem('重新开始第3天', 3, restart=True)
            or not opening_command_problem('重新开始第3天', 3)
            or not opening_command_problem('从头开始第4天', 3, restart=True)):
        return '明确重开与正常续课口令未正确区分'
    return ''


def saved_course_regression():
    from unittest.mock import patch
    release = {'类型': '讲解', '序号': 1}
    day = {'天': 3, '已开课': True}
    active = dict(day, 放行=[release])
    with patch.dict(globals(), {
            'head_json': lambda _: {'currentTask': {'contentDay': '3'}},
            'saved_session': lambda _: {'放行': [release]}}):
        if (not saved_course_continuation(active)
                or saved_course_continuation(dict(day, 放行=[], 归档放行=[release]))
                or saved_course_continuation(dict(active, 天=4))
                or saved_course_continuation(dict(active, 已开课=False))):
            return '逐件封存未区分同课已存放行、首开、重开和异课'
    plan = {'事件': [{'事件': 'a'}, {'事件': 'b', '模式': '固定', '种类': 'concept'}]}
    drafts = [(Path(str(i)), {'事件': eid, '段': '1', '类型': '讲解', '段名': name}, '')
              for i, (eid, name) in enumerate((('a', '甲'), ('过期', '丙'), ('b', '乙')))]
    if material_next_labels(plan, drafts, 0) != ('乙',):
        return '失效的其他事件固定稿妨碍现行下一稿校验'
    return ''


def mobile_delivery_test():
    # 第3天真题的四阶矩阵曾在手机上显示 TeX 命令。从题面到待发文件走一遍实际路径。
    source = next((PREP_DIR / '第03天').glob('02-D03-retest-01-1-净题.md'), None)
    if not source:
        return '缺第3天手机公式回归题面'
    try:
        _, body = parse_draft(source.read_text(encoding='utf-8'))
        state = {'天': 3}
        with tempfile.TemporaryDirectory(prefix='math2-display-check-') as tmp:
            parts = prepare_delivery(body, state, asset_dir=Path(tmp))
            formula_images = [value for kind, value in parts if kind == '图' and Path(value).parent == Path(tmp)]
            if not formula_images:
                return '第3天复验未生成公式图片'
            if any(kind == '文字' and has_math_source(value) for kind, value in parts):
                return '第3天复验的出站文字含公式源码'
            delivery_record(parts)
            # 核本端发送、回放与原件共存。夹具为 3∶1 不透明 PNG。
            import base64
            wide = Path(tmp) / '宽图.png'
            wide.write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAADwAAAAUCAIAAABeYcl+AAAAOklEQVR4nO3OQQ0AMAwDsWT8OXcc9rip0hmBm2RmsspZN05yfgdemKaYppimmKaYppimmKaYpuxLt71/MwYlCbOZgwAAAABJRU5ErkJggg=='))
            wide_body = f'前文。\n\n![配图]({wide})\n\n后文。'
            fitted = prepare_delivery(wide_body, state, asset_dir=Path(tmp), actor='GPT')
            rendered = delivery_asset(fitted[1][1])
            header = rendered.read_bytes()[:24]
            if (fitted[0] != ('文字', '前文。') or fitted[-1] != ('文字', '后文。')
                    or rendered == wide or int.from_bytes(header[16:20], 'big') != 2 * int.from_bytes(header[20:24], 'big')
                    or sha256(wide.read_bytes()) not in rendered.name
                    or prepare_delivery(wide_body, state, asset_dir=Path(tmp), render=False, actor='GPT') != fitted
                    or prepare_delivery(wide_body, state, asset_dir=Path(tmp), actor='Claude')[1][1] != str(wide)):
                return '手机宽图排版的原图、图序、比例或回放不符'
            picture = f'![题面图]({formula_images[0]})'
            mixed = '\n\n'.join(('先看原图。', picture, r'再看 $x^2$ 和 \(x^2\)。', r'\[x^2\]'))
            together = prepare_delivery(mixed, state, asset_dir=Path(tmp))
            if [kind for kind, _ in together] != ['文字', '图', '图'] or together[1] != ('图', formula_images[0]):
                return '原图与合法行内式、展示式的出站顺序不符'
            delivery_record(together)
            literal = r'集合差符号是 ∖。\#标记、1\. 和 \_ 保留。文件在进度/讲课框架.md、D:\课堂资料\Day3\复验.md。'
            if prepare_delivery(literal, state, asset_dir=Path(tmp)) != [('文字', literal)]:
                return '正常正文转义、文件路径或 Unicode 符号被改动'
            phone_state = dict(state, 新要求=[{'编号': MOBILE_CHAT_REQUIREMENT, '适用': list(TEACHING_TYPES)}])
            screenshot = r'图中剩下的是 $1$，结果为 \(-1\)。这样得到的 $B^*$ 叫 $B$ 的伴随矩阵。'
            display = r'$$\begin{pmatrix}4&-1\\-2&1\end{pmatrix}.$$'
            phone_parts = prepare_delivery('\n\n'.join((screenshot, picture, display)), phone_state)
            if [kind for kind, _ in phone_parts] != ['文字', '图', '文字'] or phone_parts[1] != ('图', formula_images[0]):
                return '手机文字模式改变了正文与原配图顺序'
            if phone_parts[0][1] != '图中剩下的是 1，结果为 -1。这样得到的\n\n$$\nB^*\n$$\n\n叫 B 的伴随矩阵。':
                return '第17条截图中的行内数字、字母或伴随记号转换有误'
            if math_spans(phone_parts[-1][1]) != [(True, '\n' + display[2:-2] + '\n', 0)]:
                return '手机文字模式改变了矩阵展示式原意'
            fractions = r'题面保真：\(\frac12+\tfrac34+\dfrac56+\frac{7}{8}\)。'
            if (r'\frac{1}{2}+\tfrac{3}{4}+\dfrac{5}{6}+\frac{7}{8}' not in mobile_chat_text(fractions)
                    or r'\frac12+\tfrac34+\dfrac56+\frac{7}{8}' not in mobile_chat_text(
                        fractions, attach_punctuation=False)):
                return '手机数字分式的括号与新旧版本不符'
            punctuation_text = r'代入 \(x+y\)，再取 \(d_2\)、\(d_3\)。'
            attached = mobile_chat_text(punctuation_text)
            old = mobile_chat_text(punctuation_text, attach_punctuation=False)
            expected_formulas = [r'x+y\text{，}', r'd_2\text{、}', r'd_3\text{。}']
            if ([expr.strip() for _, expr, _ in math_spans(attached)] != expected_formulas
                    or re.search(r'(?m)^[，。、]', attached) or not re.search(r'(?m)^，再取', old)):
                return '手机公式后的句读位置与新旧输出口径不符'
            if prepare_delivery(literal, phone_state) != [('文字', literal)]:
                return '手机文字模式改动了普通文本或文件路径'
            invalid = Result()
            if check_delivery('这里把 B^* 当成普通文字。', phone_state, invalid) != (None, None) or not invalid.errors:
                return '未拦下正文中外露的伴随上标源码'
            for case, bad in (
                ('裸命令', r'这里写 \sqrt{4}。'),
                ('裸单字符命令', r'这里用了 \;。'),
                ('定界符倒序', r'先写 \]，再写 \[。'),
                ('单边定界符', '这里少了配对的双定界符 $$。'),
                ('跨图行内式', '\n\n'.join(('$x^2', picture, '$'))),
                ('跨图展示式', '\n\n'.join((r'\[x^2', picture, r'\]'))),
                ('跨图双美元展示式', '\n\n'.join(('$$x^2', picture, '$$'))),
            ):
                for delivery_state in (state, phone_state):
                    result = Result()
                    outgoing, record = check_delivery(bad, delivery_state, result)
                    if outgoing is not None or record is not None or not any(code == '闸F18' for code, _ in result.errors):
                        return f'{case}未被实际出站检查拒绝'
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return str(exc)
    return ''


def check_delivery(body, state, result, path=None, actor=None, *, render=True, version=None):
    try:
        # 独审时已有待发图。逐字节核回审查指纹，缺图时才重新渲染。
        try:
            parts = prepare_delivery(body, state, render=render and path is None, actor=actor)
            record = delivery_record(parts)
        except ValueError:
            if not render or path is None:
                raise
            parts = prepare_delivery(body, state, actor=actor)
            record = delivery_record(parts)
        if path:
            digest = delivery_digest(record)
            header, _ = parse_draft(Path(path).read_text(encoding='utf-8'))
            version = version or receipt_version(path, state.get('新要求'), header.get('类型'), actor)
            for f in review_files(path, version, actor):
                if load_json(f, {}).get('图文指纹') != digest:
                    result.add('闸F18', f'{f.name} 未核准本次准备发送的图文，请实看审查包中的图文后重新审查')
        return parts, record
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        result.add('闸F18', f'待发图文检查失败：{exc}')
        return None, None


def delivery_problems(body, state, recorded, actor=None, *, attach_punctuation=True):
    try:
        expected = delivery_record(prepare_delivery(body, state, render=False, actor=actor,
                                                    attach_punctuation=attach_punctuation))
    except (OSError, ValueError) as exc:
        return [f'待发图文核对失败：{exc}']
    return [] if recorded == expected else ['待发图文的顺序、正文或图片字节与放行不一致']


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


def log_release(state, path, header, raw, source, pre=None, package=False, delivery=None, authority=None):
    actor = authority['端'] if authority is not None else None
    version = receipt_version(path, state.get('新要求'), header.get('类型'), actor)
    entry = {'序号': len(state.get('归档放行', [])) + len(state.setdefault('放行', [])) + 1, '时间': now(), '文件': relpath(path),
             '哈希': sha256(raw.encode('utf-8')), '类型': header.get('类型'), '事件': header.get('事件'),
             '段': header.get('段'), '来源': source, '规则版本': version, '版本范围': '消息类型',
             '学生原答': header.get('学生原答'), '学生提问': header.get('学生提问'), '学生原话': header.get('学生原话'),
             '新讲': header.get('新讲'), '挪动': header.get('挪动'), '预写': header.get('预写') == '是',
             '审查': [load_json(f, {}).get('审查者') or f.name for f in review_files(path, version, actor)],
             '前态': pre, '包': package, '审查绑定': review_bindings(path, version, actor)}
    if entry['审查绑定'] and current_exam_citation():
        entry['考核引文口径'] = EXAM_CITATION_POLICY
    if delivery is not None:
        entry['待发图文'] = delivery
        entry['手机句读版本'] = 2
    if authority is not None:
        entry['授课权依据'] = authority
        if actor == 'GPT':
            entry['实发核验'] = '随进度跟踪'
            if os.environ.get('CODEX_THREAD_ID'):
                entry['Codex线程'] = os.environ['CODEX_THREAD_ID']
    number = next_classroom_number(session_releases(state), header)
    if number != entry['序号'] or header.get('重发原条'):
        entry['课堂条号'] = number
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

def teaching_authority(allow_preparation=False, day=None):
    import 协作同步 as sync
    try:
        base = sync.git('rev-parse', 'HEAD')
        lock = sync.lock_at(base)
        actor = lock.get('holder')
        if actor and sync.mine(lock, actor):
            prep_day = lock.get('preparationDay')
            if allow_preparation and day is not None and day >= 3:
                target = sync.preparation_target()
                if target != day:
                    raise SystemExit(f'正式学习停点只允许准备第{target}天。')
            if prep_day is not None and (not allow_preparation or prep_day != day):
                raise SystemExit(f'本检出仅持第{prep_day}天备课权，不能开始或推进课堂，也不能准备别日。')
            return {'端': actor, '提交': base}
    except (RuntimeError, OSError, ValueError) as exc:
        raise SystemExit(f'授课权核验失败：{exc}') from exc
    raise SystemExit('本检出没有当前授课权凭据；先用协作同步.py start --actor 领取。')


RESERVED_KINDS = {'repair', 'buffer', 'review_spare', 'retention_buffer'}
LIVE_KINDS = {'paper', 'paper_teach', 'paper_handoff', 'paper_rebuild', 'error_analysis', 'retest_feedback'}
FIXED_KINDS = {'opening', 'concept', 'question', 'retest', 'bridge', 'closing'}

# ---------------------------------------------------------------- 应试调度（2026-12-05 用户授权）
# 17天应试日表决定这一期的任务先后；原30课次事件保留原身份，按日表跨课次调用。
# 只放开课序：搁置须用户原话，跨课次新讲稿和净题须两份本端独审（同课前封存标准），
# 数学、审查、冷读、答案隔离、保护题和编号检查一律照旧。
YS_PLAN = ROOT / '进度/方法体系工作/首讲试行/17天应试日表.json'
YS_ACTIONS = ('开启', '搁置', '恢复')


YS_TASKS = ROOT / '进度/方法体系工作/首讲试行/真题覆盖审计/日表.json'


def yingshi_event_ids(date):
    """截至该日的17天应试事件：先按逐日教学任务的日期、时间槽和任务顺序（含原问事件），
    再补17天日表“原事件”里同日未列的事件；同一事件取第一次出现的日期。"""
    plan, tasks = load_json(YS_PLAN, {}), load_json(YS_TASKS, {})
    detail = {}
    for day in tasks.get('days', []):
        for slot in day.get('slots', []):
            for task in slot.get('tasks', []):
                detail.setdefault(day['date'], []).extend(task.get('eventIds', []))
    seq = []
    dates = sorted({row['日期'] for row in plan.get('逐日', [])} | set(detail))
    for when in (d for d in dates if str(d) <= str(date)):
        listed = list(detail.get(when, []))
        row = next((r for r in plan.get('逐日', []) if r.get('日期') == when), {})
        listed += [eid for eid in row.get('原事件', []) if eid not in listed]
        seq.extend((eid, when) for eid in listed)
    seen, out = set(), []
    for eid, when in seq:
        if eid not in seen:
            seen.add(eid)
            out.append((eid, when))
    return out


def yingshi_snapshot(date):
    lessons = {e['id']: e['day'] for e in load_json(SYS / '方案/覆盖与容量/逐日执行事件.json',
                                                     {'events': []})['events']}
    out = []
    for eid, when in yingshi_event_ids(date):
        if eid not in lessons:
            raise SystemExit(f'17天日表的 {eid} 不在原事件底账里，停下核对。')
        row = next((e for e in day_events(lessons[eid]) if e['id'] == eid), None)
        if row is None:
            raise SystemExit(f'取不到 {eid} 在原第{lessons[eid]}课次的日表行。')
        out.append(dict(row, 原课次=lessons[eid], 应试日期=when))
    return out


def apply_yingshi_action(state, act):
    """开启、搁置、恢复。现场命令与保存重放共用，返回问题说明，空串表示成立。"""
    kind = act.get('动作')
    if kind not in YS_ACTIONS:
        return '未知的应试调度动作'
    if not isinstance(act.get('原话'), str) or not act['原话'].strip() or not act.get('时间'):
        return '应试调度动作须有用户原话和时间'
    if kind == '开启':
        rows = act.get('事件')
        if str(act.get('日期', '')) != str(act['时间'])[:10]:
            return '应试调度只能按开启当天（北京时间）取事件，不能预开以后的日期'
        if not isinstance(rows, list) or rows != yingshi_snapshot(act['日期']):
            return '应试事件须与17天日表截至开启当日的整张事件表逐行、逐项、按原顺序一致'
        state['应试调度'] = {'日期': act['日期'], '原话': act['原话'], '时间': act['时间'],
                         '事件': copy.deepcopy(rows)}
        return ''
    if not state.get('应试调度'):
        return '先开启应试调度'
    pos = state.get('位置') or {}
    where = (act.get('事件'), act.get('段'))
    if kind == '搁置':
        if state.get('阶段') not in ('待提交', '待重做') or where != (pos.get('事件'), pos.get('段')):
            return '只能搁置当前正在等作答的这一段'
        state.setdefault('搁置', []).append({
            '事件': where[0], '段': where[1], '阶段': state['阶段'], '待发小结': state.get('待发小结'),
            '时间': act['时间'], '原话': act['原话'], '状态': '搁置未完'})
        state['阶段'] = '搁置'
        state.pop('待发小结', None)
        return ''
    entry = next((e for e in state.get('搁置', []) if (e.get('事件'), e.get('段')) == where
                  and e.get('状态') == '搁置未完'), None)
    if entry is None:
        return '没有这一段的搁置记录'
    if state.get('阶段') in ('待提交', '待重做', '已交待核', '待续讲') or state.get('待发小结'):
        return '当前段还没办完，不能恢复搁置段'
    state['位置'] = {'事件': entry['事件'], '段': entry['段']}
    state['阶段'] = entry['阶段']
    if entry.get('待发小结'):
        state['待发小结'] = copy.deepcopy(entry['待发小结'])
    entry.update(状态='已恢复', 恢复时间=act['时间'], 恢复原话=act['原话'])
    return ''


def yingshi_order_problems(state, header, typ, event, seg, ctx):
    """应试调度下新一段（讲解、净题）的课序：按17天日表，原课次顺序不再阻断。"""
    ids = ctx.get('应试事件') or []
    kinds = {e['id']: e.get('kind') for e in ctx.get('events', [])}
    finished = state.get('事件已完成', {})
    if event not in ids:
        return [('闸S19', f'{event} 不在17天日表截至今日的原事件里')]
    if kinds.get(event) == 'paper' or kinds.get(event, '').startswith('paper'):
        return [('闸S19', '整卷只经现行整卷入口发无解答原卷。')]
    out = []
    cur = state.get('位置') or {}
    parked_now = state.get('阶段') == '搁置'
    if cur.get('事件') == event and not parked_now:
        if typ == '讲解' and header.get('续讲') == '是':
            return out
        if seg != cur.get('段', 0) + 1:
            out.append(('闸S19', f'段号应为 {cur.get("段", 0) + 1}（上一段是第{cur.get("段")}段）'))
        return out
    if any(e.get('事件') == event and e.get('状态') == '搁置未完' for e in state.get('搁置', [])):
        return [('闸S19', f'{event} 有搁置未完的段，先用“应试调度 --动作 恢复”接回原段，不另起')]
    if finished.get(event):
        return [('闸S19', f'{event} 本轮已讲完，复习或复验另按复验入口办理')]
    sent = [int(e['段']) for e in state.get('放行', []) if e.get('事件') == event
            and str(e.get('段', '')).isdecimal() and e.get('类型') in ('讲解', '净题', '重讲')]
    expected = max(sent) + 1 if sent else 1
    if seg != expected:
        out.append(('闸S19', f'{event} 应从第{expected}段接着发'))
    if cur.get('事件') and not parked_now and not completed_event(state, cur['事件']) and not header.get('挪动'):
        out.append(('闸S19', f'上一事件 {cur["事件"]} 还没讲完（头部“本事件完”未标），换事件须写“挪动：用户原话”'))
    if kinds.get(event) not in RESERVED_KINDS:
        started = {e.get('事件') for e in state.get('放行', [])}
        parked = {e.get('事件') for e in state.get('搁置', [])}
        skipped = [x for x in ids[:ids.index(event)] if kinds.get(x) not in RESERVED_KINDS
                   and not finished.get(x) and x not in started and x not in parked]
        if skipped and not header.get('挪动'):
            out.append(('闸S19', '跳过了 ' + '、'.join(skipped) + '；挪动要用户同意，头部写“挪动：用户原话”'))
    if kinds.get(event) == 'retest' and typ != '净题':
        out.append(('闸S11', '复验事件第一条只能发净题'))
    if kinds.get(event) in ('question',) and ctx.get('protected_event') and typ != '净题':
        out.append(('闸S11', '保护题首次只能发净题'))
    return out
DAY3_CONCEPTS = PREP_DIR / '第03天/概念段序.json'
S2_MATERIAL = SYS / '资料/教学备课母本/N1训练与补救'
SIGNAL_REQUEST = '看到什么信号？用哪个方法码？第一步写什么？只说不做。'


def signal_ranges(day):
    card = SYS / f'资料/教学备课母本/信号识别卡/第{int(day):02d}天.md'
    if not card.is_file():
        return [], None
    text = card.read_text(encoding='utf-8-sig')
    titles = re.findall(r'^## 题\d+[：:]\s*(M2-\d{4}-Q\d{2})\s*$', text, re.M)
    ranges = re.findall(r'^教师核源[：:]\s*(M2-\d{4}-Q\d{2}-(?:WHOLE|P\d+))\b', text, re.M)
    if titles != [r.rsplit('-', 1)[0] for r in ranges] or len(set(ranges)) != len(ranges):
        raise SystemExit(f'第{day}天信号识别卡的题面与核源顺序不一致，请核原件。')
    return ranges, {'路径': relpath(card), '哈希': sha256(card.read_bytes())}


def preparation_plan(day):
    """从有效日表编译全日固定成品、实际动作与保留窗口。只读，不建立会话。"""
    day = int(day)
    if day < 3:
        raise SystemExit('第1、2天保留既有课堂。全日备课清单从第3天起。')
    events, t3, index = day_events(day), t3_stages(), problem_index()
    if not events or events[0].get('kind') != 'opening' or len({e['id'] for e in events}) != len(events):
        raise SystemExit(f'第{day}天没有可使用的唯一现行日表开场。')
    revisions = load_json(SYS / '资料/教学备课母本/有效备课修订.json', {}).get('ranges', {})
    retests = {r['eventId']: r for r in load_json(S2_MATERIAL / '训练执行索引.json')['retests']}
    concepts = load_json(DAY3_CONCEPTS)['事件'] if day == 3 else []
    concept_ids = {e['id'] for e in events if e['kind'] == 'concept'}
    if day == 3 and (len(concepts) != len(concept_ids) or {row['事件'] for row in concepts} != concept_ids):
        raise SystemExit('第3天概念段序与完整现行日表不符。')
    concepts = {row['事件']: row for row in concepts}
    cards, card_source = signal_ranges(day)
    entries = []
    for event in events:
        eid, kind = event['id'], event['kind']
        source = None
        ranges = list(event.get('rangeIds', []))
        stage_rules = None  # 无专门分段索引时，审核现行讲稿实际连续段。
        clean = kind == 'retest' or any(index.get(r.rsplit('-', 1)[0], {}).get('protected') for r in ranges)
        mode = '固定'
        if kind in RESERVED_KINDS:
            mode = '条件'
        elif kind in LIVE_KINDS:
            mode = '当场'
            if kind == 'paper':
                path = (SYS / event.get('studentPaperPath', '')).resolve()
                if not path.is_relative_to(SYS / '资料/真题原卷') or not path.is_file() or path.suffix.lower() != '.pdf':
                    raise SystemExit(f'{eid} 缺对应无解析原卷。')
                source = {'路径': relpath(path), '哈希': sha256(path.read_bytes())}
        elif kind not in FIXED_KINDS:
            raise SystemExit(f'{eid} 的日表类型尚无发送规则：{kind}')
        elif kind == 'opening':
            stage_rules = [{'首稿': ['开场'], '接手': False, '续讲': False}]
        elif kind == 'closing':
            source = card_source
            stage_rules = [{'首稿': ['净题'], '接手': True, '续讲': False, '原题': [pid]} for pid in cards]
            mode = '收口'
        elif kind == 'retest':
            stage_rules = [{'首稿': ['净题'], '接手': True, '续讲': False}]
            row = retests.get(eid, {})
            if ranges != row.get('rangeIds') or not row.get('cleanDelivery') or not row.get('teacherAnswer'):
                raise SystemExit(f'{eid} 缺正式复验范围、净题或教师核答。')
            source = [source_identity(SYS / row[key]) for key in ('cleanDelivery', 'teacherAnswer')]
        elif eid in t3:
            source = source_identity(SYS / '资料/教学备课母本/分阶段课堂/T3概念分段映射.json')
            stage_rules = [{'首稿': ['讲解'], '接手': True, '续讲': spec.get('continuationRequired') is True,
                            '来源锚': spec['start'].strip()} for spec in t3[eid]]
        elif eid in concepts:
            spec = concepts[eid]
            path = ROOT / spec['母本']
            headings = path.read_text(encoding='utf-8-sig').splitlines()
            if (spec['日表序'] != event['order'] or spec['计划分钟'] != event['minutes'] or not spec['段']
                    or any(s['段'] != n or not s['母本标题'] or any(h not in headings for h in s['母本标题'])
                           for n, s in enumerate(spec['段'], 1))):
                raise SystemExit(f'{eid} 概念段序不能回读到现行母本及日表。')
            source = [source_identity(DAY3_CONCEPTS), source_identity(path)]
            stage_rules = [{'首稿': ['讲解'], '接手': s['接手'], '续讲': False,
                            '段名': s['段名'], '来源锚': s['母本标题']} for s in spec['段']]
        elif len(ranges) == 1 and revisions.get(ranges[0], {}).get('classroomStages'):
            path = SYS / revisions[ranges[0]]['classroomStages']
            spec = load_json(path)
            if spec.get('eventId') != eid or spec.get('rangeId') != ranges[0] or not spec.get('stages'):
                raise SystemExit(f'{eid} 的分阶段原问身份与日表不符。')
            source = {'路径': relpath(path), '哈希': sha256(path.read_bytes())}
            stage_rules = [{'首稿': ['讲解'], '接手': True, '续讲': False, '来源锚': s['teachingHeading']}
                           for s in spec['stages']]
        elif kind in ('question', 'bridge'):
            stage_rules = [{'首稿': ['净题'] if clean else ['净题', '讲解'], '接手': True,
                            '续讲': False, '互斥首稿': not clean}]
        elif kind == 'concept':
            source = source_identity(SYS / f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md')
        entries.append({'事件': eid, '种类': kind, '模式': mode, '原题': ranges, '范围': event.get('scope'),
                        '组名': (concepts.get(eid) or {}).get('组名'), '日表名': event.get('label'),
                        '分钟': event['minutes'], '固定段': stage_rules, '资料': source, '须净题': clean,
                        '启用依据': event.get('activation'), '顺序依赖': event.get('budgetDependsOnEventIds', []),
                        '知前置': event.get('knowledgePrerequisiteEventIds', []),
                        '完整动作': event.get('actions', []), '覆盖条目': event.get('syllabusItems', [])})
    return {'天': day, '事件': entries}


def cmd_prepare_plan(args):
    print(json.dumps(preparation_plan(args.天), ensure_ascii=False, indent=2))


def source_identity(path):
    if not path.is_file() or not path.resolve().is_relative_to(ROOT.resolve()):
        raise SystemExit(f'准备来源不存在或越界：{path.name}')
    return {'路径': relpath(path), '哈希': sha256(path.read_bytes())}


def draft_slot(header):
    seg = str(header.get('段', ''))
    n = int(seg) if re.fullmatch(r'[1-9]\d*', seg) else 0
    if header.get('类型') == '核答':
        return (header.get('事件'), n, '答卷')
    return (header.get('事件'), n, '续讲' if header.get('续讲') == '是' else '首稿')


def validate_day_materials(plan, drafts):
    """只核全日结构，不把课前材料当成学生已经作答。"""
    day = plan['天']
    by_event = {entry['事件']: [] for entry in plan['事件']}
    order = {eid: i for i, eid in enumerate(by_event)}
    seen, errors, last = set(), [], -1
    for _, header, body in drafts:
        sid = draft_slot(header)
        eid, seg, role = sid
        if str(header.get('天')) != str(day) or not seg or eid not in by_event:
            errors.append(f'{eid or "未写事件"}：当天课次、事件或段号不符')
            continue
        identity = (*sid, header.get('类型')) if role == '首稿' else sid
        if identity in seen or order[eid] < last:
            errors.append(f'{eid} 第{seg}段重复或不按日表顺序')
        last = order[eid]
        seen.add(identity)
        by_event[eid].append((sid, header, sections(body)))
        if (header.get('学生原答') or header.get('学生原话') or header.get('学生提问')
                or header.get('挪动') or header.get('下一步')):
            errors.append(f'{eid} 第{seg}段是课前材料，须留待真实作答与决策')
        if (header.get('预写') == '是') != (role == '答卷'):
            errors.append(f'{eid} 第{seg}段预写标记与规范答卷角色不符')
    for entry in plan['事件']:
        eid, mode, rules_ = entry['事件'], entry['模式'], entry['固定段']
        rows = by_event[eid]
        if mode in ('当场', '条件'):
            if rows:
                errors.append(f'{eid} 按真实条件办理，不能预写为学生课堂事实')
            continue
        if rules_ is None:
            covered = [item for sid, h, _ in rows if sid[2] == '首稿' for item in split_items(h.get('覆盖'))]
            if set(covered) != set(entry['覆盖条目']):
                errors.append(f'{eid} 须在各首稿教师头部用“覆盖”声明当前日表的全部考纲条目，交独审核到实物。')
            rules_ = [{'首稿': ['净题'] if entry['须净题'] else
                       (['讲解', '净题'] if entry['种类'] in ('question', 'bridge') else ['讲解']),
                       '接手': None, '续讲': False}
                      for _ in range(max((sid[1] for sid, _, _ in rows if sid[2] == '首稿'), default=1))]
        cursor, has_handoff = 0, False
        for n, policy in enumerate(rules_, 1):
            first_types = policy['首稿'] if policy.get('互斥首稿') else [None]
            roles = [('首稿', typ) for typ in first_types]
            first = rows[cursor] if cursor < len(rows) else None
            present = bool(first and first[0] == (eid, n, '首稿'))
            waiting = present and (first[1].get('类型') == '净题' or has_section(first[2], '接手'))
            expected_handoff = policy.get('接手')
            if waiting or expected_handoff is True:
                roles.append(('答卷', '核答'))
                has_handoff = True
            if policy.get('续讲'):
                roles.append(('续讲', '讲解'))
            for phase, required_type in roles:
                if (cursor >= len(rows) or rows[cursor][0] != (eid, n, phase)
                        or required_type and rows[cursor][1].get('类型') != required_type):
                    errors.append(f'{eid} 第{n}段缺{phase}' + (f'（{required_type}）' if required_type else ''))
                    continue
                _, h, secs = rows[cursor]
                cursor += 1
                allowed = policy['首稿'] if phase == '首稿' else (['核答'] if phase == '答卷' else ['讲解'])
                if h.get('类型') not in allowed:
                    errors.append(f'{eid} 第{n}段{phase}类型与日表不符')
                if phase == '首稿' and expected_handoff is not None:
                    waits = h.get('类型') == '净题' or has_section(secs, '接手')
                    if waits != expected_handoff:
                        errors.append(f'{eid} 第{n}段{h.get("类型")}接手边界与当前分段不符')
                if policy.get('段名') and h.get('段名') != policy['段名']:
                    errors.append(f'{eid} 第{n}段须与现行母本阶段名称一致')
                expected_ranges = policy.get('原题', entry['原题'])
                actual_ranges = split_items(h.get('原题'))
                if expected_ranges and (set(actual_ranges) != set(expected_ranges) or len(actual_ranges) != len(expected_ranges)):
                    errors.append(f'{eid} 第{n}段{phase}须给日表完整现行原问范围')
                if phase == '答卷' and mode != '收口' and not has_section(secs, '规范答卷'):
                    errors.append(f'{eid} 第{n}段预写核答缺规范答卷')
                if phase == '续讲' and has_section(secs, '接手'):
                    errors.append(f'{eid} 第{n}段必讲续讲不得另设未索引接手')
                terminal = mode == '固定' and entry['种类'] != 'opening' and n == len(rules_) and phase == roles[-1][0]
                if (h.get('本事件完') == '是') != terminal and entry['种类'] != 'opening':
                    errors.append(f'{eid} 第{n}段{phase}的事件结束标记须与实际最后一件相符')
        if cursor != len(rows):
            errors.append(f'{eid} 有未获分段许可的稿件')
        if entry['种类'] in ('question', 'concept', 'bridge', 'retest') and not has_handoff:
            errors.append(f'{eid} 未准备真实交回前后的教学材料')
    return errors


def prepared_drafts(directory):
    return [(path, *parse_draft(path.read_text(encoding='utf-8'))) for path in package_files(directory)]


def preparation_fingerprint(plan):
    return sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode())


def preparation_simulation(plan, drafts, requirements):
    events = day_events(plan['天'])
    fixed = {header['事件'] for _, header, _ in drafts}
    return {'天': plan['天'], '已开课': True, '恢复事件': events[0]['id'], '位置': None, '阶段': None,
            '本次已讲': [], '已复习': [], '新要求': requirements, '放行': [], '收口建议次数': 0,
            '事件已完成': {}, '仅预演材料': True, '不取日表': True,
            '情景日表': [e for e in events if e['id'] in fixed]}


def material_next_labels(plan, drafts, i):
    _, h, _ = drafts[i]
    events = {entry['事件']: entry for entry in plan['事件']}
    nxt = next((j for _, j, _ in drafts[i + 1:]
                if draft_slot(j)[2] == '首稿' and draft_slot(j)[:2] != draft_slot(h)[:2] and j.get('段名') and j.get('事件') in events), None)
    if not nxt:
        return ()
    labels = [nxt['段名']]
    if h['事件'] == nxt['事件']:
        return tuple(labels)
    upcoming = events[nxt['事件']]
    pending = list(events)
    between = [events[e] for e in pending[pending.index(h['事件']) + 1:pending.index(nxt['事件'])]]
    if any(e['模式'] == '当场' for e in between):
        return ()  # 当场任务未发生，不能在固定稿里预填下一个恢复位置。
    labels.extend(x for x in (upcoming.get('组名'), upcoming.get('日表名')) if x)
    if upcoming['种类'] == 'question' and len(upcoming['原题']) == 1:
        _, year, number, scope = upcoming['原题'][0].split('-')
        part = int(scope[1:]) if scope.startswith('P') else 0
        roman = 'ⅠⅡⅢⅣⅤⅥ'
        suffix = f'第{roman[part - 1]}问' if 0 < part <= len(roman) else ''
        return (f'{year}年第{int(number[1:])}题{suffix}',)
    if upcoming['种类'] == 'closing' and any(e['种类'] == 'repair' for e in between):
        labels.append('本日补救与收口')
    return tuple(labels)


def verify_prepared_drafts(plan, drafts, requirements, actor, *, freeze=None):
    """顺读每件实物与双审。结构预演只存在内存，决不写入原答、会话或放行。"""
    state = preparation_simulation(plan, drafts, requirements)
    results = []
    for i, (path, header, body) in enumerate(drafts):
        if header.get('预写') == '是':
            state['阶段'] = '已交待核'  # 只检视已封存的教师答卷；不模拟任何学生答案。
        previous = (state.get('位置') or {}).get('事件')
        if previous and previous != header.get('事件'):
            prior = next(row for row in plan['事件'] if row['事件'] == previous)
            if prior['模式'] == '收口':
                state['事件已完成'][previous] = True  # 独立实际收口只在课堂运行。
        expect = material_next_labels(plan, drafts, i)
        prefix, version = freeze[i] if freeze and freeze[i] is not None else (requirements, None)
        state['新要求'] = prefix
        result, _, _, raw, _ = gate_one(path, state, package=True, simulate=True, expect_next=expect,
                                       actor=actor, review_version=version)
        if result.ok:
            check_delivery(body, state, result, path, actor, render=version is None, version=version)
        results.append((result, raw))
        # 即使前件失败也报告后件的实物问题，绝不把预演状态发布。
        # 同一接手的互斥首稿分别从同一前态受审；不能把净题发送和讲授串行。
        alternative_follows = (i + 1 < len(drafts) and draft_slot(header)[2] == '首稿'
                               and draft_slot(drafts[i + 1][1]) == draft_slot(header))
        if not alternative_follows:
            advance(state, header, body)
            # 实际小结由课堂另审另发；封存预演只核固定稿，不模拟学生回复。
            if separate_summary(state, header['类型']):
                state.pop('待发小结', None)
    return results


def matching_preparation_seal(directory, plan, requirements, actor):
    seal = active_seal(directory, actor)
    items = seal.get('成品')
    if (not isinstance(items, list) or not items or any(not isinstance(item, dict) for item in items)
            or seal.get('天') != plan['天'] or seal.get('全部通过') is not True
            or seal.get('备课交接') != preparation_handoff(plan['天'])[0]
            or seal.get('备课清单') != preparation_fingerprint(plan) or not current_package_base(seal, requirements)):
        return {}
    return seal


def preparation_seal_prefixes(items, requirements):
    """每份封存只能绑定本课已登记要求的真实前缀。旧整日封存须能找到一个共同前缀。"""
    rule_bytes = (RULES.read_bytes(), TERMS.read_bytes(), RULE_FILE_BASELINE.read_bytes())
    requirements = requirements or []
    prefixes = {version_digest(*rule_bytes, requirements[:n]): requirements[:n]
                for n in range(len(requirements), -1, -1)}
    old = [item for item in items if '封存要求版本' not in item]
    old_prefix = next((prefix for prefix in prefixes.values()
                       if all(compatible_version(item.get('规则版本'), prefix, item.get('类型'), rule_bytes)
                              for item in old)), None) if old else None
    result = []
    for item in items:
        stamp = item.get('封存要求版本')
        prefix = (prefixes.get(stamp) if isinstance(stamp, str) else None) if '封存要求版本' in item else old_prefix
        version = item.get('规则版本')
        if (prefix is None or item.get('类型') not in TYPES or not isinstance(version, str)
                or not compatible_version(version, prefix, item['类型'], rule_bytes)):
            raise ValueError('封存要求快照无法核回本课的真实要求前缀。')
        result.append((prefix, version))
    return result


def matches_sealed_draft(directory, draft, item, version, actor):
    path, header, _ = draft
    return (item.get('通过') is True and item.get('文件') == path.relative_to(directory).as_posix()
            and all(item.get(k) == header.get(k) for k in ('类型','事件','段','段名'))
            and item.get('哈希') == sha256(path.read_text(encoding='utf-8').encode())
            and item.get('审查') == [f.name for f in review_files(path, version, actor)]
            and not binding_problems(path, item.get('审查绑定'), version, actor))


def require_day_preparation(day, requirements, actor, continuing=False):
    directory = PREP_DIR / f'第{int(day):02d}天'
    plan, drafts = preparation_plan(day), prepared_drafts(directory)
    issues = validate_day_materials(plan, drafts)
    if issues:
        raise SystemExit('当日固定教学材料未备齐：\n' + '\n'.join(issues))
    seal = matching_preparation_seal(directory, plan, requirements, actor)
    items = seal.get('成品', [])
    if not seal or [p.relative_to(directory).as_posix() for p, _, _ in drafts] != [it.get('文件') for it in items]:
        raise SystemExit('当日须按现行整日清单备齐、本端双审并封存；未能开课或继续取用。')
    try:
        frozen = preparation_seal_prefixes(items, requirements)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    for draft, item, (_, version) in zip(drafts, items, frozen):
        path, header, _ = draft
        if not matches_sealed_draft(directory, draft, item, version, actor):
            raise SystemExit(f'{path.name} 的实物或双审绑定已变，须重新封存。')
        if not continuing and (not compatible_version(version, requirements, header['类型'])
                               or receipt_version(path, requirements, header['类型'], actor) != version):
            raise SystemExit(f'{path.name} 须按本类型当前要求双审并重新封存。')
    results = verify_prepared_drafts(plan, drafts, requirements, actor, freeze=frozen)
    bad = [p.name for (p, _, _), (result, _) in zip(drafts, results) if not result.ok]
    if bad:
        for (path, _, _), (result, _) in zip(drafts, results):
            if not result.ok:
                print_result(path.relative_to(ROOT), result)
        raise SystemExit('当日课前复核未通过。')
    return directory, seal, drafts


def prepared_draft_route(state, header, events):
    """固定正课走取。教师分支保留当场核，不按文件名或历史轮次消费课件。"""
    day, typ, event = state.get('天', 0), header.get('类型'), header.get('事件')
    if day < 3 or typ == '事务':
        return ''
    if str(header.get('天')) != str(day):
        return f'当前第{day}天，草稿课次不一致。'
    if header.get('预写') == '是':
        return '课前预写规范答卷只能按提交后的正确阶段取用。'
    entry = next((e for e in events if e['id'] == event), None)
    ys = state.get('应试调度') or {}
    if (entry and typ in ('净题', '讲解') and not entry['kind'].startswith('paper')
            and event in [e['id'] for e in ys.get('事件', [])]):
        return ''   # 17天调度的当场稿：两份本端独审另由 应试双审 强制
    if entry and entry['kind'] in FIXED_KINDS and typ in ('开场','净题','讲解'):
        return f'第{day}天课前成品须用“取”逐件出课，不能从会话草稿改类型或段号跳过。'
    if entry and entry['kind'] == 'paper' and typ in ('开场', '净题', '讲解', '核答', '重讲'):
        return '整卷只经现行整卷入口发无解答原卷；其实际提交和反馈须录唯一占用账。'
    if entry and entry['kind'] in RESERVED_KINDS and typ in ('净题', '讲解'):
        if not reserved_work_due(event):
            return '条件性补救或训练须先核实际占槽。缓冲和休整本身不发教学材料。'
    return ''


def event_has_finished(eid, kind, state):
    if kind != 'paper' and state.get('事件已完成', {}).get(eid) is True:
        return True
    if kind not in LIVE_KINDS or state.get('仅预演材料'):
        return False
    journal = load_json(S2_MATERIAL / 'S2实际占用账.json', {})
    if kind.startswith('paper'):
        import phone_runtime as runtime
        with runtime.loader():
            s2 = runtime.module(runtime.TOOLS['s2'], 'gate_daily_paper_proof')
            if s2.paper_record_complete(journal, eid):
                return True
        if kind == 'paper':
            return False  # 独立整卷只以正式整卷记录为准。
    return any(row.get('eventId') == eid and row.get('actualDay') == state['天']
               and row.get('completedWholeRange') is True and row.get('feedbackCompleted') is True
               and row.get('evidenceRef') and row.get('feedbackEvidenceRef')
               for row in journal.get('actualCompletions', []))


def reserved_work_due(eid):
    journal = load_json(S2_MATERIAL / 'S2实际占用账.json', {})
    return any(row.get('resourceId') == eid and row.get('status') in ('reserved', 'in_progress')
               for row in journal.get('claims', []))


def actual_feedback(state, action, *, prepared=None):
    """阶段标志和真实原答绑定到同段的已放行文件。"""
    pos = state.get('位置') or {}
    for entry in reversed(state.get('放行', [])):
        if entry.get('类型') in ('事务', '答疑', '收口'):
            continue
        stated_segment = str(entry.get('段', ''))
        if (entry.get('类型') != '核答' or entry.get('事件') != pos.get('事件')
                or not stated_segment.isdecimal() or int(stated_segment) != pos.get('段') or not entry.get('文件')):
            return False
        path = (ROOT / entry['文件']).resolve()
        if not path.is_relative_to(ROOT.resolve()) or not path.is_file():
            return False
        raw = path.read_text(encoding='utf-8')
        if sha256(raw.encode()) != entry.get('哈希'):
            return False
        header, _ = parse_draft(raw)
        return (header.get('下一步', '') == action and
                (prepared is None or (header.get('预写') == '是') == prepared) and
                (header.get('预写') == '是' or bool(header.get('学生原答'))
                 and header['学生原答'] == entry.get('学生原答')))
    return False


def prepared_question_type(entry, user_choice=''):
    """沿用T1与原题站卡的实际先教、独立及前置判断。"""
    if not entry['原题']:
        return '讲解'
    import phone_runtime as runtime
    with runtime.loader():
        t1 = runtime.module(runtime.TOOLS['t1'], 'gate_daily_question_route')
        try:
            cards = [t1.prepare(entry['事件'], pid) for pid in entry['原题']]
        except (OSError, ValueError, KeyError) as exc:
            raise SystemExit(f'{entry["事件"]} 的现行讲练来源无法核实：{exc}') from exc
    routes = {card['teachingRoute'] for card in cards}
    if not all(card['mayDeliverFormalLesson'] for card in cards) or 'paper_day_wait' in routes:
        raise SystemExit('本原问未到真实可发位置，先核必要前置、整卷提交或时间窗口。')
    if routes & {'protected_wait', 'protected_review'}:
        return '净题'
    assisted = {'assistedAsWritten', 'teachMissingPrerequisites'}
    if 'first_teaching' in routes or any((card.get('originalActionRouteTeacherGuide') or {}).get('executionMode') in assisted
                                         for card in cards):
        return '讲解'
    return '讲解' if user_choice and re.search(r'先.{0,6}(讲|教|示范)|讲.{0,4}一遍', user_choice) else '净题'


def check_retest_activation(event):
    """与现行占用账复用同一资格。既有局部首教只在当前历史确有相应证据时复验。"""
    import phone_runtime as runtime
    with runtime.loader():
        s2 = runtime.module(runtime.TOOLS['s2'], 'gate_daily_retest')
        journal = s2.read(s2.JOURNAL)
        eid = event['事件']
        if eid in s2.RF7_RETESTS:
            rf7 = runtime.module(runtime.TOOLS['rf7'], 'gate_daily_full_retest')
            try:
                rf7.take(eid, event['天'], journal, s2)
            except (ValueError, KeyError, AssertionError) as exc:
                raise SystemExit(f'{eid} 完整复练未启用：{exc}') from exc
            return
        if all(s2.complete(journal, source) for source in event['顺序依赖']):
            return
    if eid == 'D03-retest-01' and historical_work('D02-question-02', 'F023'):
        return
    raise SystemExit(f'{eid} 尚未按真实的已教原问和完整前置启用，先处理最早断点。')


def historical_work(eid, evidence):
    rows = load_json(SYS / '学习记录/系统状态.json', {}).get('formalEvidence', [])
    for row in rows:
        if row.get('id') == evidence and row.get('event') == eid and row.get('result') and row.get('path'):
            path = (SYS / row['path']).resolve()
            if path.is_relative_to(SYS.resolve()) and path.is_file():
                pattern = r'(?<![A-Za-z0-9])' + re.escape(evidence) + r'(?![A-Za-z0-9])'
                return bool(re.search(pattern, path.read_text(encoding='utf-8-sig')))
    return False


def check_signal_activation(day, pid):
    old_intro = {'M2-2017-Q01-WHOLE': ('D01-question-02','F004'),
                 'M2-2023-Q22-P01': ('D01-question-01','F007')}
    if day == 3 and pid in old_intro and historical_work(*old_intro[pid]):
        return
    import phone_runtime as runtime
    with runtime.loader():
        s2 = runtime.module(runtime.TOOLS['s2'], 'gate_signal_prior_work')
        journal = s2.read(s2.JOURNAL)
        training = load_json(S2_MATERIAL / '训练执行索引.json')
        for group in training['types']:
            for row in group['sequence']:
                if row['rangeId'] == pid and any(s2.occurred_complete(journal, row['eventId'], earlier)
                                                for earlier in range(1, day)):
                    return
    raise SystemExit(f'{pid} 识别卡须核到实际做过的本原问；只排过课不能激活。')


def next_prepared_material(plan, drafts, state, *, user_choice=''):
    """唯一按真实阶段可取的材料。返回草稿三元组，或给出须先办理的实况。"""
    phase = state.get('阶段')
    if state.get('待发小结') and not (
            feedback_before_summary(state) and phase in ('待提交', '待重做')):
        raise SystemExit('当前正文已发，须收到继续并单独核发本段小结和段尾。')
    current = state.get('位置') or {}
    if phase in ('待提交','待重做'):
        raise SystemExit('当前接手或净题仍待真实提交，请先等用户并针对原答当场核答。')
    if phase == '搁置':
        raise SystemExit('当前段已按用户授权搁置：按17天日表用 核 发两份独审的当场稿，或先“应试调度 --动作 恢复”。')
    by_slot = {}
    for path, header, body in drafts:
        by_slot.setdefault(draft_slot(header), []).append((path, header, body))
    if phase in ('已交待核','待续讲'):
        role = '答卷' if phase == '已交待核' else '续讲'
        if not actual_feedback(state, '接规范答卷' if role == '答卷' else '',
                               prepared=False if role == '答卷' else None):
            raise SystemExit('该阶段尚无已过闸的真实提交核答，请先核对原答及当前放行。')
        item = by_slot.get((current.get('事件'), current.get('段'), role))
        if not item:
            raise SystemExit('本段尚缺对应教师材料或需要按真实作答当场处理。')
        return item[0]
    entries = plan['事件']
    start = current.get('事件') or state.get('恢复事件') or entries[0]['事件']
    start_index = next((i for i, row in enumerate(entries) if row['事件'] == start), None)
    if start_index is None:
        raise SystemExit('真实停点不在当日日表，请核接续与欠账。')
    for row in entries[start_index:]:
        eid = row['事件']
        if event_has_finished(eid, row['种类'], state):
            continue
        if row['模式'] == '条件':
            if reserved_work_due(eid):
                raise SystemExit(f'{eid} 已有真实占槽仍未处理完；按实际补救、重建或返回办理。')
            continue
        if row['模式'] == '当场':
            raise SystemExit(f'{eid} 先按真实凭据办理{row["种类"]}，不能直接取得后面的成品。')
        n = current['段'] + 1 if current.get('事件') == eid else 1
        choices = by_slot.get((eid, n, '首稿'), [])
        if choices:
            if row['种类'] == 'retest':
                check_retest_activation(dict(row, 天=plan['天']))
            elif row['模式'] == '收口':
                check_signal_activation(plan['天'], row['固定段'][n - 1]['原题'][0])
            if len(choices) > 1:
                typ = prepared_question_type(row, user_choice)
                return next(item for item in choices if item[1]['类型'] == typ)
            return choices[0]
        if row['模式'] == '收口':
            raise SystemExit(f'{eid} 须根据今天实况当场核发收口，不能代填原答或完成范围。')
        raise SystemExit(f'{eid} 还没完成，请先核本段、补救或如实收口。')
    raise SystemExit('当天没有可取的成品。下一课次须由用户明确开始。')

def opening_command_problem(quote, day, *, restart=False):
    if restart:
        phrase = r'(?:重新|从头)\s*开始(?:\s*第\s*([0-9]+)\s*天|今天的课)?'
    else:
        phrase = r'(?:(?:开始|开)\s*第\s*([0-9]+)\s*天|开始(?:今天的课)?)'
    command = re.fullmatch(rf'(?:请\s*)?{phrase}(?:吧)?[。！!\s]*', quote.strip())
    if not command:
        return ('重开须收到明确的从头开始口令，例如“重新开始第3天”。' if restart
                else '须收到用户明确开课口令，例如“开始”或“开第3天”。')
    if command[1] and int(command[1]) != day:
        return '用户明示的课次与 --天 不一致。'
    return ''


def cmd_open(args):
    authority = teaching_authority()
    day = int(args.天)
    problem = opening_command_problem(args.原话, day, restart=args.重开)
    if problem:
        raise SystemExit(problem)
    print('先跑自检：')
    ok = selftest(quiet=True)
    if not ok:
        raise SystemExit('闸门自检未通过，不能开讲；先修闸门。')
    task = system_task()
    saved_day = int(task.get('contentDay') or 0)
    state = load_session(day)
    requirements = (state or {}).get('新要求', [])
    preflight = day >= 3
    scope = registered_reissue_scope(state) if preflight and state and state.get('天') == day and not args.重开 else None
    continuing = bool(preflight and state and state.get('天') == day and not args.重开
                      and saved_course_continuation(state))
    if scope or continuing:
        problems = session_integrity(state)
        if problems:
            raise SystemExit('续课历史对账未通过：' + '；'.join(problems))
    elif preflight:
        require_day_preparation(day, requirements, authority['端'], bool(state and not args.重开))
    archived = (state.get('归档放行', []) + state.get('放行', [])) if state else []
    if state and not args.重开:
        state['已开课'] = True
        record = {'时间': now(), '原话': args.原话}
        if scope:
            record['原号续课'] = scope
        state.setdefault('开课记录', []).append(record)
        save_session(state)
        print(f'续上第{day}天会话：当前位置 {state.get("位置")}，阶段 {state.get("阶段")}。')
    else:
        state = {'天': day, '已开课': True, '开课记录': [{'时间': now(), '原话': args.原话}],
                 '恢复事件': task.get('currentEventId') if saved_day == day and not args.重开 else day_events(day)[0]['id'],
                 '位置': None, '阶段': None, '本次已讲': [], '已复习': [], '新要求': requirements if day >= 3 else [], '放行': [],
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
    if scope:
        print(f'已开放原第{scope["原条"]}条限定续课。')
    if continuing:
        print('同课次续课：固定稿按真实停点逐件复核与封存。可用“取 --只验”预演当前稿。')
        return
    pkg = actor_seal_path(PREP_DIR / f'第{day:02d}天', authority['端'])
    if pkg.exists():
        print(f'有课前封存成品：{pkg.relative_to(ROOT)}。上课用  发送闸门.py 取  逐条取用。')
        if preflight:
            return  # 写入开课记录前已实际重验。
        bad = []
        for it in load_json(pkg, {}).get('成品', []):   # 规则或考核变了，旧审查可能已失效：开课时就说清
            f = pkg.parent / it['文件']
            if not f.is_file() or sha256(f.read_text(encoding='utf-8').encode('utf-8')) != it['哈希']:
                bad.append(f'{it["文件"]}（封存后被改过）')
                continue
            h, b = parse_draft(f.read_text(encoding='utf-8'))
            if needs_review(h.get('类型'), state, package=True):
                ctx = build_ctx(state, dict(h, _body=b), package=True, actor=authority['端'])
                ctx['_body'] = b
                errs = check_reviews(f, f.read_text(encoding='utf-8'), h, b, sections(b), h.get('类型'), ctx, True)
                errs += binding_problems(f, it.get('审查绑定'), receipt_version(f, state.get('新要求'), h.get('类型'), authority['端']), authority['端'])
                if errs:
                    bad.append(f'{it["文件"]}（需两份当前有效且已绑定的本端独立审查）')
        if bad:
            print('封存成品需重审，重审前这些条目  取  不出来，要么重审，要么当场写：' + '；'.join(bad))
    else:
        print('没有课前封存成品：每条消息当场写草稿、过闸、需审的先审，再原样发送。')


def pending_tail_release(state):
    """只查本轮尚未开始下一段的段尾；事务、临时收口和普通答疑不消费回复。"""
    if state.get('阶段') != '段完' or state.get('待发小结'):
        return None
    for entry in reversed(state.get('放行', [])):
        kind = entry.get('类型')
        if kind in ('事务', '收口'):
            continue
        if kind not in ('核答', '答疑'):
            return None
        path = ROOT / entry['文件']
        digest = entry['哈希']
        for source in (path, path.parent / '审查原稿' / (digest + '.md')):
            if source.resolve().is_relative_to(ROOT.resolve()) and source.is_file():
                raw = source.read_text(encoding='utf-8')
                if sha256(raw.encode()) == digest:
                    break
        else:
            raise ValueError(f'第{entry["序号"]}次放行的段尾原稿无法按哈希核回')
        header, body = parse_draft(raw)
        tail = section_text(sections(body), '段尾')
        if re.search(r'(?:回(?:复|我)?|说)\s*[“「"]?继续(?:[”」"\s。！？，、；]|$)', tail):
            return entry
        if kind == '核答' or header.get('用途') == '续发小结':
            return None
    return None


def next_lesson_permission(state, header, wording, reply_to):
    """以教师从当前对话取得的原话绑定本轮段尾流水；预验与回看不消耗口令。"""
    reviewing = header.get('类型') == '重讲' and (
        header.get('重发原条') or (header.get('事件'), str(header.get('段'))) ==
        ((state.get('位置') or {}).get('事件'), str((state.get('位置') or {}).get('段'))))
    if header.get('类型') not in ('开场', '讲解', '净题', '重讲') or reviewing:
        if reply_to is not None:
            raise ValueError('段尾回复流水只用于开始下一教学段')
        return None
    waiting = pending_tail_release(state)
    if not waiting:
        if reply_to is not None:
            raise ValueError('当前没有与该回复流水对应的待继续段尾')
        return None
    seq = waiting['序号']
    scope = f'{state["天"]}:{seq}'
    if wording != '继续' or reply_to != scope:
        raise ValueError(f'第{seq}次放行的段尾仍待回复；收到学生随后单独的“继续”后，'
                         f'用 --原话 继续 --回复流水 {scope} 核发下一段')
    return {'回复流水': scope, '原话': wording}


def release_permission(state, header, args):
    try:
        return next_lesson_permission(state, header, getattr(args, '原话', None),
                                      getattr(args, '回复流水', None))
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


def cmd_yingshi(args):
    state = current_session()
    opened = [str(x.get('时间', '')) for x in (state or {}).get('开课记录', []) if isinstance(x, dict)]
    if (not state or not state.get('已开课') or int(state.get('天', 0)) < 3
            or not opened or max(opened)[:10] != now()[:10]):
        raise SystemExit('先按用户今天的开课口令开课，再办理应试调度。')
    teaching_authority()
    act = {'动作': args.动作, '时间': now(), '原话': args.原话.strip()}
    if args.动作 == '开启':
        act['日期'] = now()[:10]
        if args.日期 and args.日期 != act['日期']:
            raise SystemExit('应试调度只能按今天（北京时间）开启，不能预开以后的日期。')
        act['事件'] = yingshi_snapshot(act['日期'])
    else:
        pos = state.get('位置') or {}
        act['事件'] = args.事件 or pos.get('事件')
        act['段'] = args.段 if args.段 is not None else pos.get('段')
    problem = apply_yingshi_action(state, act)
    if problem:
        raise SystemExit(problem)
    state.setdefault('应试调度记录', []).append(act)
    save_session(state)
    if args.动作 == '开启':
        print('应试调度已开启（' + act['日期'] + '）：' + '、'.join(
            f"{r['id']}（原第{r['原课次']}课次，{r['应试日期']}）" for r in act['事件']))
    else:
        print(f"{args.动作}：{act['事件']} 第{act['段']}段；当前阶段 {state.get('阶段')}")


def cmd_check(args, register=True):
    official = register
    if register:
        require_confirmed_rule_files()
    state = current_session()
    if state is None:
        state = {'天': 0}
        if register:
            for p_ in args.草稿:
                h_, _ = parse_draft(Path(p_).read_text(encoding='utf-8'))
                if h_.get('类型') != '事务':
                    raise SystemExit('还没开课：用户说“开始”后先运行 开课。开课前只能发“事务”（如接手报告），且不编号。')
            register = False
    authority = teaching_authority() if register else None
    preflight = register and state.get('已开课') and state['天'] >= 3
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
        h, b = parse_draft(Path(p).read_text(encoding='utf-8'))
        if preflight:
            if live_continuation(state, h):
                problems = session_integrity(state)
                if problems:
                    raise SystemExit('续课历史对账未通过：' + '；'.join(problems))
            else:
                require_day_preparation(state['天'], state.get('新要求', []), authority['端'], True)
                preflight = False
        if register and h.get('用途') == '续发小结' and (args.原话 != '继续' or len(args.草稿) != 1):
            raise SystemExit('续发小结须单独运行核，并用 --原话 提供正文发出后收到的“继续”。')
        permission = release_permission(state, h, args) if register else None
        report = is_intake(h,b)
        intake = load_json(intake_file()) if official and report else None
        if official and not report and (register or h.get('类型') in TEACHING_TYPES):
            require_intake()
        if official and report:
            owner = authority or teaching_authority()
            if not intake or intake.get('端') != owner['端']:
                raise SystemExit('接手报告需要本次 start 生成的正确端简报凭据。')
            require_current_intake_progress(intake)
            intake['日期'] = now()[:10]
            if not relpath(p).startswith(f'发送闸门/会话/草稿/第{int(intake["天"]):02d}天/'):
                raise SystemExit('接手报告须放入本课次的会话草稿目录。')
        res, header, body, raw, ctx = gate_one(p, state, actor=authority['端'] if authority else None, intake=intake)
        if res.ok and (register or state.get('天') == 0):
            parts, delivery = check_delivery(body, state, res, p if register else None,
                                             authority['端'] if authority else None)
        print_result(p, res)
        if not res.ok:
            all_ok = False
            continue
        if official and report:
            intake.update(草稿=relpath(p), 草稿哈希=sha256(Path(p).read_bytes()))
            save_json(intake_file(), intake)
        if not register and state.get('天') == 0:
            print_delivery(body, parts=parts)
            continue
        if register:
            advance(state, header, body)
            log_release(state, p, header, raw, '当场', pre, delivery=delivery, authority=authority)
            if permission:
                state['放行'][-1]['段尾接续'] = permission
            if report:
                record = {k:intake[k] for k in ('端', '码', '天', '日期', '位置', '接续', '变更')}
                record['成品'] = int(INTAKE_FORMAT.fullmatch(body.strip()).group('成品'))
                state['放行'][-1]['本次接手简报'] = record
            save_session(state)
            print_delivery(body, state, parts)
    if not all_ok:
        raise SystemExit(1)


def marker(state):
    """重发保留原课堂条号，内部放行序号仍逐次递增。"""
    return f'✅ 第{state["天"]}天·第{classroom_number(session_releases(state)[-1])}条'


def print_delivery(body, state=None, parts=None):
    if parts is None:
        entries = session_releases(state)
        actor = release_actor(entries[-1]) if entries else None
        parts = prepare_delivery(body, state or {'天': 0}, actor=actor)
    print('—— 原样发送（不增不减，不改一个字；最后一行标记也要发）——')
    if state is not None:
        mk = marker(state)
        if parts and parts[-1][0] == '文字':
            parts[-1] = ('文字', parts[-1][1] + '\n\n' + mk)
        else:
            parts.append(('文字', mk))
    if state is not None and release_actor(session_releases(state)[-1]) == 'GPT':
        from urllib.parse import quote
        blocks = []
        for kind, content in parts:
            if kind == '图':
                path = delivery_asset(content).resolve()
                blocks.append(f'![课堂配图](<{quote(str(path), safe="/")}>)')
            else:
                blocks.append(content)
        print('\n\n'.join(blocks))
        print('—— 发送结束 ——')
        return
    for kind, content in parts:
        if kind == '图':
            print(f'〔发图〕{content}')
        else:
            print(content)
            print('〔以上一段文字〕')
    print('—— 发送结束 ——')


def cmd_packet(args):
    require_confirmed_rule_files()
    by_day = {}
    for path in args.草稿:
        header, body = parse_draft(Path(path).read_text(encoding='utf-8'))
        day = None
        if args.封存:
            day_text = str(header.get('天', ''))
            if not day_text.isdecimal() or int(day_text) < 1:
                raise SystemExit('封存审查包中的草稿须写明正整数课次。')
            day = int(day_text)
            source = Path(path).resolve()
            if not source.is_relative_to(PREP_DIR / f'第{day:02d}天'):
                raise SystemExit('封存审查包的草稿课次与备课目录不一致。')
            if by_day and day not in by_day:
                raise SystemExit('一个封存审查包只收同一课次的草稿。')
        by_day.setdefault(day, []).append((path, body))
    for day, drafts in by_day.items():
        authority = teaching_authority(allow_preparation=True, day=day) if args.封存 else teaching_authority()
        state = (load_session(day) or {'天': day}) if args.封存 else (current_session() or {'天': 0})
        ctx = build_ctx(state, package=args.封存, actor=authority['端'])
        if not args.封存:
            intake = load_json(intake_file())
            if intake:
                intake['日期'] = now()[:10]
            for path, _ in drafts:
                result, header, *_ = gate_one(path, state, actor=authority['端'], intake=intake, review=False)
                if state.get('已开课') and state['天'] >= 3:
                    live_continuation(state, header)
                if not result.ok:
                    print_result(path, result)
                    raise SystemExit('先修程序检查指出的问题，再渲染并交独立审查。')
        if args.封存 and day >= 3:
            ctx['备课交接依据'] = preparation_handoff(day)
            ids = {parse_draft(Path(path).read_text(encoding='utf-8'))[0].get('事件') for path, _ in drafts}
            entries = [e for e in preparation_plan(day)['事件'] if e['事件'] in ids]
            print('课前材料须核现行实际事件、阶段与范围。互斥首稿各自审，规范答卷只在学生实际提交并核答后取。')
            print(json.dumps(entries, ensure_ascii=False, indent=2))
        deliveries = {path: prepare_delivery(body, state, actor=authority['端']) for path, body in drafts}
        print(review_packet([path for path, _ in drafts], ctx, deliveries, freeze=fresh_review_required(state)))


def package_files(day_dir):
    day_dir = Path(day_dir)
    originals = {p.name: p for p in day_dir.glob('[0-9][0-9]*.md')}
    for revision in (day_dir / '修订').glob('[0-9][0-9]*.md'):
        originals[revision.name] = revision
    return [originals[name] for name in sorted(originals, key=lambda n: (int(re.match(r'\d+', n)[0]), n))]


def actor_seal_path(day_dir, actor):
    # 原有单端封存继续使用原路径，另一端的封存独立保存、互不覆盖。
    shared = Path(day_dir) / '封存.json'
    separate = Path(day_dir) / f'封存-{actor}.json'
    if separate.exists():
        return separate
    if not shared.exists() or load_json(shared, {}).get('审查负责端') == actor:
        return shared
    return separate


def active_seal(day_dir, actor):
    seal = load_json(actor_seal_path(day_dir, actor), {})
    return seal if seal.get('审查负责端') == actor else {}


def reusable_preparation_seals(directory, plan, drafts, state, actor):
    """续接时保留仍完好的旧绑定。符合当前义务的新双审须通过正常封存。"""
    requirements = state.get('新要求', [])
    seal = matching_preparation_seal(directory, plan, requirements, actor)
    items = seal.get('成品', [])
    if not seal or [p.name for p, _, _ in drafts] != [Path(str(it.get('文件'))).name for it in items]:
        return {}
    try:
        frozen = preparation_seal_prefixes(items, requirements)
    except ValueError:
        return {}
    old = {}
    for i, (draft, item, (prefix, version)) in enumerate(zip(drafts, items, frozen)):
        path, header, _ = draft
        if not matches_sealed_draft(directory, draft, item, version, actor):
            continue
        current = receipt_version(path, requirements, header['类型'], actor)
        still_applies = compatible_version(version, requirements, header['类型'])
        if ((still_applies and version == current)
                or (state.get('已开课') and not still_applies and len(review_files(path, current, actor)) < 2)):
            old[i] = (item, prefix, version)
    return old


def cmd_seal(args):
    name = args.天
    day = int(re.sub(r'\D', '', str(name)))
    authority = teaching_authority(allow_preparation=True, day=day)
    require_confirmed_rule_files()
    d = PREP_DIR / f'第{day:02d}天'
    files = package_files(d)
    if not files:
        raise SystemExit(f'{d} 里没有成品草稿')
    state = load_session(day) or {}
    requirements = state.get('新要求', [])
    if day >= 3:
        drafts, plan = prepared_drafts(d), preparation_plan(day)
        issues = validate_day_materials(plan, drafts)
        if issues:
            raise SystemExit('当日固定教学材料未备齐：\n' + '\n'.join(issues))
        actor = authority['端']
        reused = reusable_preparation_seals(d, plan, drafts, state, actor)
        frozen = [reused[i][1:] if i in reused else None for i in range(len(drafts))]
        results = verify_prepared_drafts(plan, drafts, requirements, actor, freeze=frozen)
        sealed, pending = [], []
        current_stamp = rules_version(requirements)
        for i, ((path, header, _), (result, raw)) in enumerate(zip(drafts, results)):
            print_result(path.relative_to(ROOT), result)
            if i in reused:
                item, prefix, version = reused[i]
                sealed.append(dict(item, 封存要求版本=rules_version(prefix)))
                if not compatible_version(version, requirements, header['类型']):
                    pending.append(path.name)
                continue
            version = receipt_version(path, requirements, header['类型'], actor)
            sealed.append({'文件': path.relative_to(d).as_posix(), '哈希': sha256(raw.encode()),
                           **{k: header.get(k) for k in ('类型','事件','段','段名')}, '规则版本': version,
                           '封存要求版本': current_stamp, '审查': [p.name for p in review_files(path, version, actor)],
                           '审查绑定': review_bindings(path, version, actor), '通过': result.ok})
        bad = sum(not result.ok for result, _ in results)
        print(f'第{day}天固定成品共{len(sealed)}件，本次封存核验有{bad}件未通过。')
        if bad:
            raise SystemExit(1)
        target = actor_seal_path(d, actor)
        with tempfile.TemporaryDirectory(prefix='.封存-', dir=d) as folder:
            material = Path(folder) / target.name
            save_json(material, {
                '天': day, '封存时间': now(), '规则版本': rules_version(), '审查负责端': actor,
                '备课清单': preparation_fingerprint(plan), '备课交接': preparation_handoff(day)[0],
                '成品': sealed, '全部通过': True})
            material.replace(target)
        if pending:
            print('以下稿件保留原封存，按本类型当前要求双审并封存后方可取用。')
            for name in pending:
                print(' - ' + name)
        return
    task = system_task()
    state = {'天': day, '已开课': True, '恢复事件': args.恢复 or task.get('currentEventId'), '位置': None,
             '阶段': None, '本次已讲': [], '已复习': [], '新要求': requirements,
             '放行': [], '收口建议次数': 0, '事件已完成': {}}
    sealed, bad = [], 0
    headers = [parse_draft(f.read_text(encoding='utf-8'))[0] for f in files]
    labels = [header.get('段名', '') for header in headers]
    for i, f in enumerate(files):
        expect = next((labels[j] for j in range(i + 1, len(files)) if labels[j]), None)
        res, header, body, raw, ctx = gate_one(f, state, package=True, simulate=True, expect_next=expect,
                                               actor=authority['端'])
        if res.ok:
            check_delivery(body, state, res, f, authority['端'])
        print_result(f.relative_to(ROOT), res)
        if not res.ok:
            bad += 1
        advance(state, header, body)
        version = receipt_version(f, requirements, header['类型'], authority['端'])
        sealed.append({'文件': f.relative_to(d).as_posix(), '哈希': sha256(raw.encode('utf-8')), '类型': header['类型'],
                       '规则版本': version,
                       '事件': header.get('事件'), '段': header.get('段'), '段名': header.get('段名'),
                       '审查': [x.name for x in review_files(f, version, authority['端'])],
                       '审查绑定': review_bindings(f, version, authority['端']), '通过': res.ok})
    out = {'天': day, '封存时间': now(), '规则版本': rules_version(), '审查负责端': authority['端'], '成品': sealed,
           '全部通过': bad == 0}
    save_json(actor_seal_path(d, authority['端']), out)
    print(f'共 {len(files)} 条，未通过 {bad} 条。' + ('已全部封存。' if bad == 0 else '未通过的不能上课取用，先改好重审再封存。'))
    if bad:
        raise SystemExit(1)


def continuation_fixed_material(state, user_choice=''):
    day = state['天']
    directory = PREP_DIR / f'第{day:02d}天'
    drafts = prepared_drafts(directory)
    plan = preparation_plan(day)
    target, selected, _ = next_prepared_material(plan, drafts, state, user_choice=user_choice)
    eid = selected['事件']
    entry = next(e for e in plan['事件'] if e['事件'] == eid)
    # 复用现行结构规则，校验目标事件；其他事件的固定稿不参与本次封存。
    same_event = [draft for draft in drafts if draft[1].get('事件') == eid]
    issues = validate_day_materials(dict(plan, 事件=[entry]), same_event)
    if issues:
        raise SystemExit('当前事件固定结构未通过：' + '；'.join(issues))
    index = next(i for i, draft in enumerate(drafts) if draft[0] == target)
    return directory, target, material_next_labels(plan, drafts, index)


def cmd_take(args):
    authority = teaching_authority()
    require_intake()
    require_confirmed_rule_files()
    state = current_session()
    if not state or not state.get('已开课'):
        raise SystemExit('还没开课')
    day = state['天']
    continuing = saved_course_continuation(state)
    if continuing:
        problems = session_integrity(state)
        if problems:
            raise SystemExit('续课历史对账未通过：' + '；'.join(problems))
        d, target, next_labels = continuation_fixed_material(state, args.按用户选择 or '')
    elif day >= 3:
        d, seal, drafts = require_day_preparation(day, state.get('新要求', []), authority['端'], True)
        target, _, _ = next_prepared_material(preparation_plan(day), drafts, state,
                                              user_choice=getattr(args, '按用户选择', ''))
    else:
        d = PREP_DIR / f'第{day:02d}天'
        seal = active_seal(d, authority['端'])
        target = None
    if not continuing:
        if not seal:
            raise SystemExit('当天没有本端封存成品，请由本端独立审查、封存，或当场写草稿过闸')
        if not seal.get('全部通过') or not all(it.get('通过') for it in seal.get('成品', [])):
            raise SystemExit('当天备课包未全部通过，需完成审查并重新封存')
        if not current_package_base(seal, state.get('新要求')):
            raise SystemExit('封存后规则已变化，须按当前规则重审、重新封存')
        candidates = {p.relative_to(d).as_posix(): p for p in package_files(d)}
        if list(candidates) != [it['文件'] for it in seal['成品']]:
            raise SystemExit('当天备课的文件或修订顺序已变化，须重新封存')
        # 修订稿沿用原文件名。已发原稿保留可重放，本次续课从下一条起。
        sent = {Path(e['文件']).name for e in state.get('放行', []) if e.get('来源') == '封存'}
        if day < 3:
            target = next((p for p in candidates.values() if p.name not in sent), None)
    if target is None:
        raise SystemExit('封存成品已全部发完')
    if args.文件:
        requested = Path(args.文件)
        if requested != Path(target.name) and (d / requested).resolve() != target.resolve():
            raise SystemExit(f'本次只能按封存顺序取 {target.name}')
    if not continuing:
        item = next(x for x in seal['成品'] if d / x['文件'] == target)
        raw = target.read_text(encoding='utf-8')
        typ = parse_draft(raw)[0].get('类型')
        version = item.get('规则版本', seal['规则版本'])
        if (item.get('类型') != typ or not compatible_version(version, state.get('新要求'), typ)
                or receipt_version(target, state.get('新要求'), typ, authority['端']) != version):
            raise SystemExit('这条成品适用的规则已变化，须按本类型当前规则重审、重新封存')
        if sha256(raw.encode('utf-8')) != item['哈希']:
            raise SystemExit(f'{target.name} 封存后被改过，要重新过闸、重审、重封存')
        if needs_review(item.get('类型'), state, package=True):
            if seal.get('审查负责端') != authority['端']:
                raise SystemExit(f'这条成品缺当前 {authority["端"]} 负责端的独立审查，请本端重审、重封存后取用。')
            if binding_problems(target, item.get('审查绑定'), version, authority['端']):
                raise SystemExit('封存审查未绑定或已变化，要按当前规则重审、重新封存；旧证据保持原样')
    permission = None if args.只验 else release_permission(
        state, parse_draft(target.read_text(encoding='utf-8'))[0], args)
    pre = snapshot(state)
    res, header, body, raw, ctx = gate_one(
        target, state, package=True, actor=authority['端'], expect_next=next_labels if continuing else None)
    if res.ok:
        parts, delivery = check_delivery(body, state, res, target, authority['端'])
    print_result(target.relative_to(ROOT), res)
    if not res.ok:
        print('（规则或进度已变化，这条成品要按新规则改好重审后才能发；改不及就当场写草稿过闸。）')
        raise SystemExit(1)
    if args.只验:
        print('当前固定稿通过程序、双审及图文预演。未写放行，未推进课堂。')
        return
    advance(state, header, body)
    log_release(state, target, header, raw, '封存', pre, True, delivery, authority)
    if permission:
        state['放行'][-1]['段尾接续'] = permission
    if continuing:
        state['放行'][-1]['续课逐件封存'] = True
    if day >= 3 and getattr(args, '按用户选择', ''):
        # 真实请求用于解释替代路线和帮助记录，绝不显示在待发正文。
        state['放行'][-1]['路线选择原话'] = args.按用户选择
    save_session(state)
    print_delivery(body, state, parts)


REQUIREMENT_ID = re.compile(r'RQ-[0-9a-f]{16}')
REQUIREMENT_FIELDS = ('要求', '适用', '禁用', '必含')
REQUIREMENT_HEADING = '## 课中新增要求的日结落实'


def replaced_ids(req):
    """替换可写一个编号；合并多条时写编号列表。"""
    value = req.get('替换')
    if not value:
        return []
    return [value] if isinstance(value, str) else list(value)


def replacement_valid(value):
    if isinstance(value, str):
        return bool(REQUIREMENT_ID.fullmatch(value))
    return (isinstance(value, list) and len(value) >= 2 and len(set(value)) == len(value)
            and all(isinstance(v, str) and REQUIREMENT_ID.fullmatch(v) for v in value))


def apply_requirement(entries, req):
    """新条文仅接替明确指定且有交集的旧条文范围。"""
    key = req['编号']
    scope = req['适用']
    # 先核完全部前项再改：任一前项已无交集就整条不生效，不留下半改的状态。
    updates = {}
    for prior_id in replaced_ids(req):
        prior = entries.get(prior_id)
        overlap = set(scope) & set(prior['适用']) if prior else set()
        if not overlap:
            return f'{key} 指定的前项 {prior_id} 在适用范围内已无有效条文'
        updates[prior_id] = dict(prior, 适用=[typ for typ in prior['适用'] if typ not in overlap])
    entries.update(updates)
    entries[key] = req
    return ''


def legacy_requirement_fingerprint(req):
    return sha256(json.dumps(req, ensure_ascii=False, sort_keys=True).encode('utf-8'))


def legacy_requirement_bindings(state):
    """只绑定此前确实存在的旧条目，保留先前放行前态。"""
    originals, bindings, invalid = {}, {}, []
    for req in state.get('新要求', []):
        if not req.get('编号') and isinstance(req.get('原话'), str):
            originals[legacy_requirement_fingerprint(req)] = req
        elif req.get('迁移自'):
            source = req['迁移自']
            prior = originals.get(source) if isinstance(source, str) else None
            raw = norm(prior['原话']) if prior else ''
            if (not raw or source in bindings or len(raw) != req.get('原话长度')
                    or sha256(raw.encode('utf-8')) != req.get('原话指纹')):
                invalid.append(req.get('编号'))
            else:
                bindings[source] = req['编号']
    return bindings, invalid


def active_requirements(state, rl):
    persisted = rl.get('课堂新增要求', {})
    entries = {}
    selected = persisted if state.get('回归要求版本', True) else {}
    # 第3天的前态按当时已登记的要求顺序重放，归档后也不向旧记录追溯新要求。
    recorded_day3 = DAY3_REQUIREMENTS if state.get('天', 0) <= 3 and '回归要求版本' not in state else ()
    # 第3天课堂登记过的后续要求（含合并接替旧项的）也按登记先后套用，前项先于接替项生效。
    session_ids = {r.get('编号') for r in state.get('新要求', []) if r.get('编号')}
    deferred = set(recorded_day3) | (session_ids if recorded_day3 else set())
    for key, req in selected.items():
        if key in deferred:
            continue
        apply_requirement(entries, dict(req, 编号=key))
        if key == state.get('回归要求版本'):
            break
    bindings, _ = legacy_requirement_bindings(state)
    legacy = []
    for req in state.get('新要求', []):
        if not req.get('编号'):
            if legacy_requirement_fingerprint(req) not in bindings:
                legacy.append(req)
        elif req['编号'] not in persisted or req['编号'] in deferred:
            apply_requirement(entries, req)
    return legacy + [req for req in entries.values() if req['适用']]


def check_user_wording(raw, authored):
    source = norm(raw)
    return bool(source and source in norm(authored))


def private_requirement_file(req_id):
    folder = subprocess.run(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.strip()
    return Path(folder) / '课中要求原话' / (req_id + '.json')


def cmd_require(args):
    state = current_session()
    if not state or not state.get('已开课'):
        raise SystemExit('还没开课')
    wording = args.要求.strip()
    migration = getattr(args, '旧项', None)
    source = None
    if migration is not None:
        if args.原话 is not None or args.替换:
            raise SystemExit('迁移旧项直接按旧 N 编号选择，不再输入原话或替换编号。')
        legacy = {f'N{i:02d}': req for i, req in enumerate(
            (r for r in state.get('新要求', []) if not r.get('编号')), 1)}
        prior = legacy.get(migration, {})
        if not prior.get('原话'):
            raise SystemExit('没有这个旧课堂要求编号。')
        source = legacy_requirement_fingerprint(prior)
        bindings, _ = legacy_requirement_bindings(state)
        if source in bindings:
            raise SystemExit(f'{migration} 已登记为 {bindings[source]}。')
    else:
        prior = {'原话': args.原话 or ''}
    raw = prior['原话'].strip()
    forbidden = args.禁用 if args.禁用 is not None else prior.get('禁用', [])
    required = args.必含 if args.必含 is not None else prior.get('必含', [])
    words = forbidden + required
    if not raw or not wording or any(c in wording for c in '\n|') or any(not w.strip() for w in words):
        raise SystemExit('原话和整理后的要求均须填写，整理后的要求写成一行。')
    if any(check_user_wording(raw, value) for value in [wording] + words):
        raise SystemExit('“要求”和关键词须整理为可执行要求，不照录整条用户原话。')
    req_id = 'RQ-' + uuid.uuid4().hex[:16]
    replace_list = list(dict.fromkeys(args.替换 or []))
    replaces = (replace_list[0] if len(replace_list) == 1 else replace_list) if replace_list else None
    entries = {req['编号']: req for req in active_requirements(state, rules()) if req.get('编号')}
    if any(r not in entries for r in replace_list):
        raise SystemExit('指定的旧要求编号当前没有有效条文。')
    scope = args.适用 or (list(dict.fromkeys(t for r in replace_list for t in entries[r]['适用']))
                          if replace_list else list(TEACHING_TYPES))
    req = {'编号': req_id, '时间': now(), '要求': wording, '适用': list(dict.fromkeys(scope)),
           '禁用': forbidden, '必含': required,
           '原话指纹': sha256(norm(raw).encode('utf-8')), '原话长度': len(norm(raw))}
    if source:
        req['迁移自'] = source
    if replaces:
        req['替换'] = replaces
        problem = apply_requirement(entries, req)
        if problem:
            raise SystemExit(problem)
    evidence = private_requirement_file(req_id)
    evidence.parent.mkdir(mode=0o700, exist_ok=True)
    save_json(evidence, {'编号': req_id, '时间': req['时间'], '原话': prior['原话']})
    state.setdefault('新要求', []).append(req)
    save_session(state)
    previous = f'，在交集范围内替换 {"、".join(replace_list)}' if replace_list else ''
    print(f'已登记 {req_id}{previous}，下一条起生效。日结按同一编号落实到讲课框架、规则对照及反例。')


def framework_requirement_rows(fw):
    section = re.search(r'^' + re.escape(REQUIREMENT_HEADING) + r'\n(.*?)(?=^## |\Z)', fw, re.M | re.S)
    rows = re.findall(r'^\|\s*(RQ-[0-9a-f]{16})\s*\|\s*([^|\n]+)\|\s*$', section[1], re.M) if section else []
    return rows


def requirement_shape(req):
    wording = req.get('要求')
    types = req.get('适用')
    bad_words = any(not isinstance(req.get(k), list)
                    or any(not isinstance(w, str) or not w.strip() for w in req[k]) for k in ('禁用', '必含'))
    return (isinstance(wording, str) and bool(wording.strip()) and not any(c in wording for c in '\n|')
            and isinstance(types, list) and bool(types) and all(isinstance(t, str) and t in TEACHING_TYPES for t in types)
            and len(set(types)) == len(types) and not bad_words)


def framework_requirement_text(req):
    suffix = f'（替换 {"、".join(replaced_ids(req))} 在重合类型上的要求）' if req.get('替换') else ''
    return req['要求'] + suffix


def persisted_requirement_problems(rl, fw):
    entries = rl.get('课堂新增要求', {})
    rows = framework_requirement_rows(fw)
    out = []
    active = {}
    for req_id in dict.fromkeys(list(entries) + [key for key, _ in rows]):
        req = entries.get(req_id)
        if (not REQUIREMENT_ID.fullmatch(req_id) or not isinstance(req, dict)
                or set(req) - {'替换', '原话指纹', '原话长度'} != set(REQUIREMENT_FIELDS) | {'坏样例'} or not requirement_shape(req)
                or (('原话指纹' in req or '原话长度' in req) and not
                    (re.fullmatch(r'[0-9a-f]{64}', str(req.get('原话指纹', '')))
                     and type(req.get('原话长度')) is int and req['原话长度'] > 0))
                or ('替换' in req and not replacement_valid(req['替换']))):
            out.append(f'{req_id} 没有有效的课堂要求与检查定义')
            continue
        problem = apply_requirement(active, dict(req, 编号=req_id))
        if problem:
            out.append(problem)
        row = [value.strip() for key, value in rows if key == req_id]
        if row != [framework_requirement_text(req)]:
            out.append(f'{req_id} 须在讲课框架中按编号写一行相同的整理后要求')
        sample = req['坏样例']
        if not isinstance(sample, str) or Path(sample).name != sample or not (REGRESS_DIR / sample).is_file():
            out.append(f'{req_id} 缺少回归反例')
    return out


def requirement_case_matches(req_id, req, header, errors):
    target = '闸S23' if req['禁用'] or req['必含'] else '闸S24'
    return (req_id in split_items(header.get('来源', '')) and header.get('期望') == f'拦 {target}'
            and any(code == target and req_id in message and
                    (target == '闸S23' or '审查不过' in message) for code, message in errors))


def cmd_persist_requirement(args):
    req_id = args.编号
    state = current_session() or {}
    req = next((r for r in state.get('新要求', []) if r.get('编号') == req_id), {})
    if not REQUIREMENT_ID.fullmatch(req_id) or not requirement_shape(req):
        raise SystemExit('没有这条已登记的课中新要求。')
    sample = REGRESS_DIR / args.样例
    if sample.name != args.样例 or sample.suffix != '.md' or not sample.is_file():
        raise SystemExit('回归反例须在发送闸门/回归/下。')
    rl = copy.deepcopy(rules())
    for prior_id in replaced_ids(req):
        if prior_id not in rl.get('课堂新增要求', {}):
            raise SystemExit(f'先落实被替换的 {prior_id}，再落实 {req_id}。')
    import shutil
    raw = sample.read_text(encoding='utf-8')
    header, body = parse_draft(raw)
    fixture_state = case_state(header)
    fixture_state['回归要求版本'] = req_id if req_id in rl.get('课堂新增要求', {}) else True
    fixture_state['新要求'].append(req)
    target = make_fixture(sample, header, body, raw, fixture_state) if header.get('夹具审查') == '是' else sample
    try:
        result = gate_one(target, fixture_state, simulate=True, regression=True)[0]
    finally:
        if target != sample:
            shutil.rmtree(target.parent)
    if not requirement_case_matches(req_id, req, header, result.errors):
        raise SystemExit(f'{req_id} 的反例须因违反这条要求被拦下。')
    entry = {key: req[key] for key in REQUIREMENT_FIELDS}
    entry.update({key: req[key] for key in ('原话指纹', '原话长度') if key in req})
    entry['坏样例'] = sample.name
    if req.get('替换'):
        entry['替换'] = req['替换']
    rl.setdefault('课堂新增要求', {})[req_id] = entry
    path = ROOT / '进度/讲课框架.md'
    fw = path.read_text(encoding='utf-8')
    rows = [value.strip() for key, value in framework_requirement_rows(fw) if key == req_id]
    wording = framework_requirement_text(entry)
    row = f'| {req_id} | {wording} |'
    if not rows:
        if REQUIREMENT_HEADING not in fw:
            fw = fw.rstrip() + '\n\n' + REQUIREMENT_HEADING + '\n\n| 编号 | 执行要求 |\n|---|---|\n'
        block = re.search(r'^' + re.escape(REQUIREMENT_HEADING) + r'\n.*?(?=^## |\Z)', fw, re.M | re.S)
        # 新行接在本节最后一条要求行之后，留在要求表内，不落到表后的说明文字里。
        last = None
        for m in re.finditer(r'^\|\s*RQ-[0-9a-f]{16}\s*\|[^\n]*\n', fw[block.start():block.end()], re.M):
            last = m
        if last:
            at = block.start() + last.end()
            fw = fw[:at] + row + '\n' + fw[at:]
        else:
            fw = fw[:block.end()].rstrip() + '\n' + row + '\n\n' + fw[block.end():]
        path.write_text(fw, encoding='utf-8')
    elif rows != [wording]:
        raise SystemExit(f'{req_id} 的讲课框架行存在冲突，请按登记内容核对。')
    save_json(RULES, rl)
    print(f'{req_id} 已落实。确认讲课框架的新节对照及本次修改的规则文件后跑自检。')


def requirement_quote_count(text, req, raw=''):
    source = norm(raw)
    cleaned = norm(text)
    length = req.get('原话长度')
    digest = req.get('原话指纹')
    if source:
        return cleaned.count(source)
    if type(length) is int and 0 < length <= len(cleaned) and isinstance(digest, str):
        return sum(sha256(cleaned[i:i + length].encode('utf-8')) == digest
                   for i in range(len(cleaned) - length + 1))
    return int(bool(digest) and sha256(cleaned.encode('utf-8')) == digest)


def changed_rule_texts():
    paths = set(monitored_rule_files())
    diff = subprocess.run(['git', 'diff', '--no-renames', '--name-only', '-z', 'HEAD'], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout
    new = subprocess.run(['git', 'ls-files', '--others', '--exclude-standard', '-z'], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    for rel in sorted(paths.intersection((diff + new).split(chr(0)))):
        path = ROOT / rel
        if path.is_file():
            original = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=ROOT,
                                      capture_output=True, text=True).stdout
            updated = path.read_text(encoding='utf-8')
            yield original, updated


def requirement_wording_problems(state, rl):
    # 暂停保存和换日后的维护也核已登记原话。规则中长期保留的只有指纹和长度。
    registered = dict(rl.get('课堂新增要求', {}))
    registered.update({r['编号']: r for r in (state or {}).get('新要求', []) if r.get('编号')})
    problems, changes = [], None
    for key, req in registered.items():
        raw = load_json(private_requirement_file(key), {}).get('原话', '')
        if not (raw or req.get('原话长度')):
            continue
        if changes is None:
            changes = list(changed_rule_texts())
        if any(requirement_quote_count(after, req, raw) > requirement_quote_count(before, req, raw)
               for before, after in changes):
            problems.append(f'{key} 的用户原话混入了规则文件，请保留编号和整理后的要求')
    return problems


def requirement_day_end_problems(state, rl, fw):
    entries = rl.get('课堂新增要求', {})
    bindings, invalid = legacy_requirement_bindings(state)
    problems = [f'{req_id} 无法核回所绑定的旧要求原件' for req_id in invalid]
    old_index = 0
    for req in state.get('新要求', []):
        req_id = req.get('编号')
        if not isinstance(req_id, str) or not REQUIREMENT_ID.fullmatch(req_id):
            old_index += 1
            if legacy_requirement_fingerprint(req) not in bindings:
                problems.append(f'旧格式要求 N{old_index:02d} 未落实：由授课人整理中性条文，通过 新要求 --旧项 登记。')
            continue
        entry = entries.get(req_id, {})
        if not isinstance(entry, dict) or not requirement_shape(entry) or any(entry.get(key) != req.get(key) for key in (*REQUIREMENT_FIELDS, '替换')):
            problems.append(f'{req_id} 课中新要求还未按编号写回讲课框架和规则对照')
            continue
        raw = load_json(private_requirement_file(req_id), {}).get('原话', '')
        wrote_quote = any(requirement_quote_count(value, req, raw)
                          for value in [entry['要求']] + entry['禁用'] + entry['必含'])
        if wrote_quote:
            problems.append(f'{req_id} 的用户原话混入了规则文件，请保留编号和整理后的要求')
    return problems + requirement_wording_problems(state, rl) + persisted_requirement_problems(rl, fw)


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
    bindings, _ = legacy_requirement_bindings(state)
    old_index = 0
    for r in state.get('新要求', []):
        if not r.get('编号'):
            old_index += 1
            target = bindings.get(legacy_requirement_fingerprint(r))
            text = f'已登记为 {target}，旧原件保留。' if target else '待整理，参照会话原件。'
            print(f'课中新要求：{r["时间"][11:16]} N{old_index:02d} {text}')
        else:
            print(f'课中新要求：{r["时间"][11:16]} {r["编号"]} {r["要求"]}')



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


SECTION_SKIP = ('发送闸门/', '开课简报.py', '协作同步.py', '实发核对.py', '现行引用核对.py', '30天带学规划', '每日教学安排', '冲刺段方案', '主干方法/')


# 已有条文指向的现行取材、判定和维护依据；整文件校验，数学题和学习事实另走业务检查。
RULE_DEPENDENCIES = (
    '发送闸门/备课/第03天/概念段序.json',
    '系统原件/方案/说明.md',
    '系统原件/资料/教学备课母本/使用说明.md',
    'phone_runtime.py',
    '接收核验.py',
    '工具/仓库续接核验.py',
    '工具/Codex平台读回.py',
    '工具/主控指令.py',
    '系统原件/方案/课堂执行/N1窄屏公式呈现-教师说明.md',
    '系统原件/方案/课堂执行/N1窄屏公式呈现.json',
    '系统原件/方案/课堂执行/N1公式呈现取用.py',
    '系统原件/方案/课堂执行/N1发送负载核验.py',
    '系统原件/方案/课堂执行/RF7完整复练.py',
    '系统原件/方案/课堂执行/T1课堂任务.py',
    '系统原件/方案/课堂执行/T3原题路线.py',
    '系统原件/方案/课堂执行/T3概念课堂.py',
    '系统原件/方案/课堂执行/逐日小节衔接.md',
    '系统原件/方案/课堂执行/DOT云端运行与维护约定.md',
    '系统原件/方案/课堂执行/云端原文件使用与维护入口.md',
    '系统原件/方案/系统维护/维护证据归档约定.md',
    '系统原件/方案/系统维护/修订中断与并发恢复.md',
    '系统原件/方案/系统维护/维护归档核验.py',
    '系统原件/方案/系统维护/当前版本核验.py',
    '系统原件/方案/系统维护/当前叙述核验.py',
    '系统原件/方案/系统维护/当前叙述绑定.json',
    '系统原件/方案/系统维护/当前预算视图.py',
    '系统原件/方案/系统维护/当前日程叙述核验.py',
    '系统原件/资料/教学备课母本/N1训练与补救/S2训练执行.py',
)


def monitored_rule_files():
    spec = importlib.util.spec_from_file_location('开课简报_清单', ROOT / '开课简报.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    files = list(mod.RULE_FILES) + list(RULE_DEPENDENCIES)
    files.extend((
        '发送闸门.py', '协作同步.py', '实发核对.py', '现行引用核对.py', '发送闸门/术语.json', '发送闸门/手机呈现.cjs',
        '发送闸门/package.json', '发送闸门/package-lock.json', '发送闸门/核算依赖.txt', '发送闸门/回归/历史问题对照.json',
        '系统原件/学习记录/三方卡点逐项闭环表.md',
        '系统原件/学习记录/教学问题与改进记录.md',
        '系统原件/学习记录/教师问题与整改表.md',
        '系统原件/方案/系统维护/系统问题与整改表.md',
    ))
    # 考核题干、答案判据与历史反例也是独审依据。改动样例原文字节同样使旧回执失效。
    files.extend(relpath(path) for path in sorted(REGRESS_DIR.iterdir()) if path.suffix in ('.md', '.json'))
    return list(dict.fromkeys(files))


def rule_files():
    """保留原有节级对照，整文件字节另由独立指纹文件校验。"""
    return [f for f in monitored_rule_files() if f not in RULE_DEPENDENCIES and not any(part in f for part in SECTION_SKIP)
            and f not in ('发送闸门.py', '系统原件/学习记录/教学问题与改进记录.md',
                          '系统原件/学习记录/教师问题与整改表.md',
                          '系统原件/方案/系统维护/系统问题与整改表.md')
            and (ROOT / f).is_file()]


def retired_wording_matchers(registry, rows):
    """完整检出从登记的旧提交读摘录以快速匹配；浅克隆缺原件时用前八字指纹扫描。"""
    files = {}
    exact, unknown = {}, {}
    commit = registry.get('摘录基线', '')
    for row in rows:
        word = None
        if re.fullmatch('[0-9a-f]{40}', commit):
            for location in row['来源']:
                rel, line = location.rsplit(':', 1)
                if rel not in files:
                    git = subprocess.run(['git', 'show', commit + ':' + rel], cwd=ROOT, capture_output=True)
                    files[rel] = git.stdout.decode('utf-8-sig').splitlines() if not git.returncode else []
                lines = files[rel]
                if line.isdecimal() and 0 < int(line) <= len(lines):
                    for quoted in re.findall(r'“([^”]+)”', lines[int(line) - 1]):
                        candidate = norm(quoted)
                        if len(candidate) == row['长度'] and sha256(candidate.encode()) == row['全文指纹']:
                            word = candidate
                            break
                if word is not None:
                    break
        if word is None:
            unknown.setdefault(row['前八字指纹'], []).append(row)
        else:
            exact[word] = row['来源'][0]
    return exact, unknown


def retired_wording_problems(monitored):
    """只比对从规范层撤下的逐字摘录。学习事实和原始反馈档案按其原用途保存。"""
    registry = load_json(REGRESS_DIR / '已撤原话指纹.json', {})
    rows = registry.get('已撤摘录')
    if not isinstance(rows, list) or not rows:
        return ['缺少已撤原话的来源与指纹清单']
    for row in rows:
        if (not row.get('来源') or type(row.get('长度')) is not int or row['长度'] < 8
                or not all(re.fullmatch('[0-9a-f]{64}', row.get(key, '')) for key in ('前八字指纹', '全文指纹'))):
            return ['已撤原话的来源或指纹格式错误']
    exact, prefixes = retired_wording_matchers(registry, rows)
    # 回归和学习事实保存实物证据。包依赖文件仅记录名称、版本、来源和完整性摘要。
    excluded = {'系统原件/方案/系统维护/系统问题与整改表.md', '发送闸门/package.json', '发送闸门/package-lock.json'}
    scope = {p for p in monitored if p.endswith(('.md', '.json')) and p not in excluded
             and not p.startswith(('系统原件/学习记录/', '发送闸门/回归/'))}
    scope.update(('开课简报.py', '发送闸门/对照表.md', '系统原件/方案/覆盖与容量/逐日执行事件.json',
                  '系统原件/资料/教学备课母本/有效备课修订.json', '系统原件/资料/教学备课母本/同型训练索引.json',
                  '系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json',
                  '系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json',
                  '系统原件/资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json',
                  '系统原件/资料/教学备课母本/N1训练与补救/T3原题动作路线.json',
                  '系统原件/资料/教学备课母本/分阶段课堂/T3概念分段映射.json'))
    errors = []
    for rel in sorted(scope):
        path = ROOT / rel
        if not path.is_file():
            continue
        content = path.read_text(encoding='utf-8-sig')
        if rel.endswith('.json'):
            # 按解码后的字符串核对，也涵盖 JSON 中的 Unicode 与换行转义。
            pending, strings = [json.loads(content)], []
            while pending:
                value = pending.pop()
                if isinstance(value, str):
                    strings.append(value)
                elif isinstance(value, dict):
                    pending.extend(value.keys())
                    pending.extend(value.values())
                elif isinstance(value, list):
                    pending.extend(value)
            content = '\0'.join(strings)
        flat = norm(content)
        hits = {source for word, source in exact.items() if word in flat}
        for i in range(len(flat) - 7 if prefixes else 0):
            candidates = prefixes.get(sha256(flat[i:i + 8].encode()), ())
            for row in candidates:
                if sha256(flat[i:i + row['长度']].encode()) == row['全文指纹']:
                    hits.add(row['来源'][0])
        if hits:
            errors.append(f'{rel} 出现已撤逐字摘录（原位置 {"、".join(sorted(hits))}），请使用整理后的规则')
    return errors


def rule_file_problems():
    baseline = load_json(RULE_FILE_BASELINE, {})
    expected = set(monitored_rule_files())
    out = retired_wording_problems(expected)
    for rel in sorted(expected | set(baseline)):
        path = ROOT / rel
        if rel not in expected:
            out.append(f'现行规则文件已从清单移除：{rel}')
        elif not path.is_file():
            out.append(f'现行规则文件缺失：{rel}')
        elif sha256(path.read_bytes()) != baseline.get(rel):
            out.append(f'现行规则文件字节已变或未确认：{rel}（确认规则文件）')
    return out


def require_confirmed_rule_files():
    problems = rule_file_problems()
    if problems:
        raise SystemExit('发前规则文件核验未通过：\n' + '\n'.join(problems))


def cmd_confirm_rule_files(args):
    expected = set(monitored_rule_files())
    targets = expected if args.全部 else set(args.文件)
    if not targets or targets - expected:
        raise SystemExit('只确认清单上的现行规则文件：' + '、'.join(sorted(targets - expected)))
    missing = sorted(rel for rel in targets if not (ROOT / rel).is_file())
    if missing:
        raise SystemExit('现行规则文件缺失：' + '、'.join(missing))
    baseline = {} if args.全部 else load_json(RULE_FILE_BASELINE, {})
    baseline.update({rel: sha256((ROOT / rel).read_bytes()) for rel in sorted(targets)})
    save_json(RULE_FILE_BASELINE, dict(sorted(baseline.items())))
    print(f'已确认 {len(targets)} 份现行规则文件的字节指纹。')


def rule_sections(source_paths=None):
    """节级指纹（审计：讲课框架等大段文字不在任何条目里，改了发现不了）：每个规则文件按“## ”分节，
    每节整体一条。节里任何一个字改了都要重新确认对照，新写进去的要求就不会漏挂检查。"""
    out = {}
    for rel in rule_files():
        txt = (ROOT / rel).read_text(encoding='utf-8').replace('\r\n', '\n')
        short = Path(rel).stem
        parts = re.split(r'^(## .*)$', txt, flags=re.M)
        if parts[0].strip():
            key = f'节·{short}·开头'
            out[key] = (out[key] + '\n' if key in out else '') + parts[0]
            if source_paths is not None:
                source_paths.setdefault(key, []).append(rel)
        for i in range(1, len(parts), 2):
            title = re.sub(r'\s+', '', parts[i][3:])[:24]
            key = f'节·{short}·{title}'
            n = 2
            while key in out:
                key, n = f'节·{short}·{title}·{n}', n + 1
            out[key] = parts[i] + parts[i + 1]
            if source_paths is not None:
                source_paths[key] = [rel]
    return out


def fingerprint(text):
    return sha256(re.sub(r'\s+', '', text).encode('utf-8'))[:12]


def cmd_anchor(args):
    """把一段回归样例加进考核池末尾（只许追加），并写它错处原文的指纹（明文不留在规则.json）。"""
    rl = copy.deepcopy(rules())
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


def certified_case_sources(rl):
    return {key for example in rl.get('已核错稿', {}).values() for key in example['条目']}


def cmd_confirm(args):
    """维护：新增或改动的条目配好检查后确认，把当前原文指纹写入对照表。"""
    rl = copy.deepcopy(rules())
    items = written_items()
    codes = ({c['编号'] for c in rl['机械检查']} | {q['编号'] for q in rl['审查项']}
             | {q['编号'] for q in rl['流程审查项']} | {'程序·' + k for k in rl['流程程序']})
    targets = list(items) if args.全部 else args.编号
    case_src = set()
    if set(targets) & certified_case_sources(rl):
        # JSON 中的定向样例和独立判定都必须与发送入口一致，不能靠列编号凑样例。
        if not historical_regression_problems():
            case_src = certified_case_sources(rl)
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
        e = rl['对照'].setdefault(k, {} if k.startswith('节·') else {'内容': f'见对应条目 {k}'})
        if args.检查:
            e['检查'] = split_items(args.检查)
        if args.流程:
            e['流程'] = args.流程
        bad = [c for c in e.get('检查', []) if c not in codes]
        if bad:
            errs.append(f'{k} 引用了不存在的检查 {bad}')
        if not e.get('检查'):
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
    # 流程检查名称必须能落到当前实现；独审题须能被实际课堂或保存入口分派。
    phases = {'开场', '备课', '日结', '排程', '交接', '维护'}
    for q in rl['流程审查项']:
        if q.get('时机') not in phases or not q.get('问题', '').endswith(('？', '。')):
            out.append(f'流程独审时机或问题无效：{q["编号"]}')
    functions = {}
    for name, impl in rl['流程程序'].items():
        rel, _, func = impl.partition(':')
        if rel not in functions:
            src = ROOT / rel
            functions[rel] = {n.name for n in ast.parse(src.read_text()).body
                              if isinstance(n, ast.FunctionDef)} if rel in ('发送闸门.py', '协作同步.py') else set()
        if func not in functions[rel]:
            out.append(f'程序落点不存在：{name} {impl}')
    for k, text in items.items():
        e = table.get(k)
        if not e:
            out.append(f'新条目没有落点：{k}（{re.sub(chr(10), " ", text)[:30]}…）')
        elif not e.get('检查'):
            out.append(f'条目无可执行的程序或独审问题：{k}')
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
    names.update({'程序·' + k: v for k, v in rl['流程程序'].items()})
    names.update({q['编号']: q['时机'] + '：' + q['问题'] for q in rl['流程审查项']})
    items = written_items()
    section_sources = {}
    rule_sections(section_sources)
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
            mech = [c for c in cs if c.startswith(('闸', '程序·')) and c != '程序·规则节核验']
            qs = [c for c in cs if c.startswith(('Q','流程·'))]
            if mech:
                cnt['程序拦'] += 1
            elif qs:
                cnt['仅审查'] += 1
            else:
                cnt['仅流程'] += 1
            src = (e.get('内容') or f'见对应条目 {k}').strip()
            if k in section_sources:
                src = '、'.join(f'[{rel}](../{rel})' for rel in section_sources[k])
            line = f'- {k}：{src}'
            if mech:
                line += '\n  - 程序拦：' + '；'.join(f'{c} {names.get(c, "")}' for c in mech)
            if qs:
                line += '\n  - 审查：' + '；'.join(c + ' ' + names[c] if c.startswith('流程·') else c for c in qs)
            if '程序·规则节核验' in cs:
                line += '\n  - 条文变更：逐节核对原文指纹，变更条文另有按编号的保存前独审。'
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
    log_path = '系统原件/学习记录/学习事件记录.md'
    hp = subprocess.run(['git', 'show', 'HEAD:' + log_path], cwd=ROOT, capture_output=True)
    if hp.returncode:
        return ['读不到已提交的学习事件记录，停止对账']
    old_log = hp.stdout.decode('utf-8')
    new_log = (ROOT / log_path).read_bytes().decode('utf-8')
    if not new_log.startswith(old_log):
        return ['学习事件记录只可续写，已提交的本轮以前原文须保留']
    added = new_log[len(old_log):]
    answers = re.split(r'^#{2,4}\s*(F\d{3})(?!\d)', added, flags=re.M)
    new_answers = list(zip(answers[1::2], answers[2::2]))
    old_ids = set(re.findall(r'^#{2,4}\s*(F\d{3})(?!\d)', old_log, flags=re.M))
    ids_added = [f for f, _ in new_answers]
    if old_ids.intersection(ids_added) or len(set(ids_added)) != len(ids_added):
        probs.append('本次学习事件记录有重复的作答编号')
    mentioned = set(re.findall(r'D\d{2}-[a-z]+-\d{2}', added))
    state_path = '系统原件/学习记录/系统状态.json'
    old_system = head_json(state_path) or {}
    new_system = load_json(ROOT / state_path, {})
    for key in ('sessionEvidence', 'teachingInteractionEvents'):
        if new_system.get(key) != old_system.get(key):
            probs.append(f'历史试课证据 {key} 不能通过正式课保存改写或补造')
    old_formal = old_system.get('formalEvidence', [])
    formal = new_system.get('formalEvidence', [])
    if not isinstance(formal, list) or not all(isinstance(e, dict) for e in formal):
        return probs + ['系统中的正式作答证据格式异常']
    if formal[:len(old_formal)] != old_formal:
        probs.append('系统中的正式作答证据只可续写，已提交的证据须保留')
    formal_added = formal[len(old_formal):]
    if [e.get('id') for e in formal_added] != ids_added:
        probs.append('系统中的正式作答证据与新增学习记录 F 标题未一一对应')
    formal_by_id = {e.get('id'): e for e in formal_added}
    old_task = old_system.get('currentTask', {})
    new_task = new_system.get('currentTask', {})
    last = new_task.get('lastEvidence')
    if last != old_task.get('lastEvidence') and last not in {e.get('id') for e in formal}:
        probs.append('系统停点引用了无法核对的最后作答证据')
    oe, ne = old_task.get('currentEventId'), new_task.get('currentEventId')
    od, nd = str(old_task.get('contentDay') or ''), str(new_task.get('contentDay') or '')
    moved = oe != ne or od != nd
    if moved and (not nd or not ne):
        probs.append('系统进度不能清空日号或当前事件')
    changed = bool(added.strip() or moved or formal_added)
    releases = (state or {}).get('放行', [])
    if not changed:
        return probs + session_integrity(state) + (replay_problems(state) if state and state.get('天') else [])
    if not releases:
        what = (ids_added + sorted(mentioned))[:6] + ([f'进度 {oe}→{ne}'] if moved else [])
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
        moved_upto = max([order.index(x.get('事件')) - 1 for x in releases
                          if x.get('挪动') and x.get('事件') in order] + [-1])
        for ev in today:
            if ev.get('kind') in ('repair', 'buffer', 'closing') or completed_event(state, ev['id']):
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
    for row in ((state or {}).get('应试调度') or {}).get('事件', []):
        if row['id'] not in kinds:
            kinds[row['id']] = row.get('kind')
    ys_ids = [r['id'] for r in ((state or {}).get('应试调度') or {}).get('事件', []) if r['id'] not in ids]
    teach = [e for e in releases if e.get('类型') != '事务']   # 事务不算任何事件的过闸
    released = {e.get('事件') for e in teach}
    for eid in sorted((mentioned & set(ids + ys_ids)) - released):
        probs.append(f'对账不符：学习记录写了本日事件 {eid}，放行记录里却没有这个事件的过闸消息（没过闸就发了，或记错事件）')
    # 同一条核答只支持一个新 F 号，且必须对上新记录中的完整原答和明确写出的事件。
    answered = [e for e in new_rel if e.get('类型') == '核答' and not e.get('预写') and e.get('学生原答')]
    for fid, block in new_answers:
        explicit = set(re.findall(r'D\d{2}-[a-z]+-\d{2}', block))
        record = formal_by_id.get(fid, {})
        event = record.get('event')
        match = next((e for e in answered if event == e.get('事件') and (not explicit or event in explicit)
                      and str(record.get('day')) == str(state['天'])
                      and all(norm(part) in norm(block) for part in e['学生原答'] if part.strip())), None)
        if match:
            answered.remove(match)
        else:
            probs.append(f'对账不符：新增 {fid} 找不到对应事件及完整原答相符的本次核答')
    if next_day_start:
        pass
    elif ne and ne not in ids:
        probs.append(f'对账不符：系统进度 {ne} 不在会话那天（第{state["天"]}天）的日表里')
    elif moved and ne:
        start = ids.index(oe) if (od == nd and oe in ids) else 0
        if ne and ids.index(ne) >= start:
            moved_upto = max([ids.index(e['事件']) - 1 for e in teach if e.get('挪动') and
                              e.get('事件') in ids[:ids.index(ne) + 1]] + [-1])
            for index in range(start, ids.index(ne)):
                eid = ids[index]
                if kinds.get(eid) not in ('repair', 'buffer') and not completed_event(state, eid) and index > moved_upto:
                    probs.append(f'对账不符：系统进度推到 {ne}，此前的 {eid} 未结束；净题或讲解放行不等于已核答或讲完')
        else:
            said = [x.get('原话', '') for x in state.get('开课记录', []) + state.get('新要求', [])]
            said += [str(e.get(k) or '') for e in releases for k in ('学生原话', '学生提问')]
            if not any(w in s for s in said for w in ('重讲', '重新', '从头', '再讲', '没学过')):
                probs.append(f'系统进度从 {oe} 倒退到 {ne}，但本次会话里没有用户要求重讲的原话记录（开课原话、新要求或学生原话）')
    return probs


def completed_event(state, event):
    pos = state.get('位置') or {}
    if pos.get('事件') == event and state.get('阶段') != '段完':
        return False
    return state.get('事件已完成', {}).get(event) is True


def session_releases(state):
    return (state or {}).get('归档放行', []) + (state or {}).get('放行', [])


def saved_session(state):
    return head_json(f'发送闸门/会话/第{int(state["天"]):02d}天.json') or {}


def new_releases(state):
    """归档和当前放行合在一起编号；重开也不能免掉新放行检查。"""
    return session_releases(state)[len(session_releases(saved_session(state))):]


SESSION_METADATA = ('开课记录', '新要求', '应试调度记录')


def session_seed(day):
    task = (head_json('系统原件/学习记录/系统状态.json') or {}).get('currentTask', {})
    resume = task.get('currentEventId') if str(task.get('contentDay')) == str(day) else day_events(day)[0]['id']
    return {'天': day, '已开课': True, '开课记录': [], '恢复事件': resume, '位置': None, '阶段': None,
            '本次已讲': [], '已复习': [], '新要求': [], '收口建议次数': 0, '事件已完成': {}}


def match_session_state(derived, recorded, upper=None):
    """位置、阶段等只由已验证的前一状态和草稿推进。开课原话、课中新要求只能依序追加。"""
    if not isinstance(recorded, dict):
        return False
    old_log, new_log = derived.get('应试调度记录', []), recorded.get('应试调度记录', [])
    if not isinstance(new_log, list) or new_log[:len(old_log)] != old_log:
        return False
    stamps = [str(x.get('时间', '')) for x in derived.get('开课记录', []) + old_log if isinstance(x, dict)]
    floor = max(stamps, default='')
    for act in new_log[len(old_log):]:
        when = str(act.get('时间', '')) if isinstance(act, dict) else ''
        # 调度动作的时间须晚于此前开课与调度记录、早于其后的放行和保存时刻，不能事后预开以后的日期。
        if not when or when < floor or when > (upper or now()):
            return False
        opened = [str(x.get('时间', '')) for x in recorded.get('开课记录', []) if isinstance(x, dict)
                  and str(x.get('时间', '')) <= when]
        if not opened or max(opened)[:10] != when[:10]:
            return False   # 调度动作须在同一天的开课之后
        floor = when
        if apply_yingshi_action(derived, copy.deepcopy(act)):
            return False
    if {k: v for k, v in derived.items() if k not in SESSION_METADATA} != {
            k: v for k, v in recorded.items() if k not in SESSION_METADATA}:
        return False
    for k in ('开课记录', '新要求'):
        old = derived.get(k, [])
        new = recorded.get(k)
        if not isinstance(new, list) or new[:len(old)] != old:
            return False
        for item in new[len(old):]:
            if not isinstance(item, dict):
                return False
            if k == '开课记录':
                quote, day = str(item.get('原话', '')), recorded.get('天')
                if opening_command_problem(quote, day) and opening_command_problem(quote, day, restart=True):
                    return False
            if k == '新要求' and not (requirement_shape(item) or item.get('原话')):
                return False
    if not recorded.get('开课记录'):
        return False
    derived.update({k: copy.deepcopy(recorded[k]) for k in SESSION_METADATA if k in recorded})
    return True


def restart_state(recorded, seed):
    opened = recorded.get('开课记录') if isinstance(recorded, dict) else None
    if not isinstance(opened, list) or not opened or not isinstance(opened[0], dict):
        return None
    if not re.search(r'重讲|重新|从头|再讲|没学过', str(opened[0].get('原话') or '')):
        return None
    candidate = copy.deepcopy(seed)
    return candidate if match_session_state(candidate, recorded) else None


def replay_problems(state):
    """从上次保存的状态依次推进，逐条验草稿和前态，最后比对所存会话停点。"""
    probs = []
    old = saved_session(state)
    entries = session_releases(state)
    if any(not isinstance(e, dict) for e in entries):
        return ['放行记录格式异常']
    seed = session_seed(state['天'])
    derived = snapshot(old) if old else copy.deepcopy(seed)
    archived = len(state.get('归档放行', []))
    active_from = len(old.get('归档放行', []))
    for i, e in enumerate(entries[len(session_releases(old)):], start=len(session_releases(old))):
        f = ROOT / (e.get('文件') or '')
        if not f.is_file():
            return probs   # session_integrity 已报，缺少草稿无法再推后续状态
        raw = f.read_text(encoding='utf-8')
        h, body = parse_draft(raw)
        if classroom_number(e) != next_classroom_number(entries[:i], h):
            return probs + [f'第{i + 1}次放行的课堂条号与草稿或历史放行不符']
        legacy = legacy_release_module(state, e)
        pre = e.get('前态')
        if not match_session_state(derived, pre, upper=e.get('时间')):
            restarted = restart_state(pre, seed) if active_from < i <= archived else None
            if restarted is None:
                return probs + [f'放行第{e.get("序号")}条前态与开课位置或上一条放行后状态不连续']
            derived, active_from = restarted, i
        st = copy.deepcopy(derived)
        st['放行'] = entries[active_from:i]
        st['归档放行'] = entries[:active_from]
        permission = e.get('段尾接续')
        try:
            expected = next_lesson_permission(st, h, (permission or {}).get('原话'),
                                              (permission or {}).get('回复流水'))
            if permission != expected:
                raise ValueError('段尾回复记录与当时等待不符')
        except (ValueError, AttributeError) as exc:
            return probs + [f'第{i + 1}次放行：{exc}']
        if legacy:
            errs_ = legacy.replay_one(f, st, e, pre)
            if not errs_:
                legacy.advance(st, h, body)
        else:
            errs_ = replay_one(f, st, e, pre, advance_state=True)
            # 旧放行仍核当时的出站字节；本版写入的流水按新的标点位置核回。
            punctuation_version = e.get('手机句读版本', 1)
            if type(punctuation_version) is not int or punctuation_version not in (1, 2):
                errs_.append(('闸F18', '未知的手机句读版本'))
            elif punctuation_version != 2 and compatible_version(
                    e.get('规则版本'), pre.get('新要求'), h.get('类型')):
                errs_.append(('闸F18', '现行放行须绑定本次使用的手机句读版本'))
            errs_ += [('闸F18', p) for p in delivery_problems(
                body, pre, e.get('待发图文'), release_actor(e), attach_punctuation=punctuation_version == 2)]
        for code, msg in errs_[:4]:
            probs.append(f'放行第{e.get("序号")}条（{e.get("文件")}）按当时状态重过闸不通过 [{code}] {msg[:60]}')
        if errs_:
            return probs
        derived = snapshot(st)
        for k in ('类型', '事件', '段', '学生原答', '学生提问', '学生原话', '新讲', '挪动'):
            if e.get(k) != h.get(k):
                probs.append(f'放行第{e.get("序号")}条记的{k}“{e.get(k)}”与草稿头“{h.get(k)}”不一致（放行记录被改或伪造）')
        package = str(e.get('文件', '')).startswith('发送闸门/备课/')
        if e.get('预写') != (h.get('预写') == '是') or e.get('包') != package or e.get('来源') != ('封存' if package else '当场'):
            probs.append(f'放行第{e.get("序号")}条的预写或封存标记与草稿不一致')
        need = 2 if package else 1
        if legacy:
            continue   # 已锁定的整改前真实放行按固定旧实现复验；不补造当时没有的审查。
        if needs_review(h.get('类型'), pre, package=package):
            actor = e['授课权依据']['端']  # replay_one 已核回对应提交的实际持权端
            probs.extend(f'放行第{e.get("序号")}条：{msg}' for _, msg in
                         binding_problems(f, e.get('审查绑定'), e.get('规则版本'), actor, historical=True))
            ok = 0
            sessions = set()
            for rf in review_files(f, e.get('规则版本'), actor):
                rv = load_json(rf, {})
                if rv.get('图文指纹') != delivery_digest(e.get('待发图文')):
                    probs.append(f'放行第{e.get("序号")}条的图文与独立审查记录不符')
                dg = sha256(raw.encode('utf-8'))
                cite = e.get('考核引文口径') == EXAM_CITATION_POLICY
                errs = (review_identity_problems(rv, dg, live_citation=cite)
                        if rv.get('草稿哈希') == dg else ['哈希不符'])
                if not errs:
                    sessions.add(norm(rv.get('审查会话', '')))
                    ok += 1
            if ok < need or len(sessions) < need:
                probs.append(f'放行第{e.get("序号")}条（{h.get("类型")}）找不到有效审查（要 {need} 份，有效 {ok} 份）')
    final = snapshot(state)
    if not match_session_state(derived, final):
        if active_from < len(entries) == archived and restart_state(final, seed):
            active_from = archived
        else:
            probs.append('会话所存停点与逐条放行后的状态不一致')
    if active_from != archived:
        probs.append('归档放行位置缺少对应的重开记录')
    return probs


def replay_authority(entry):
    import 协作同步 as sync
    authority = entry.get('授课权依据')
    if not isinstance(authority, dict):
        raise ValueError('缺当时的授课权依据')
    actor, base = authority.get('端'), authority.get('提交')
    if actor not in ('GPT', 'Claude') or not isinstance(base, str) or not re.fullmatch(r'[0-9a-f]{40}', base):
        raise ValueError('授课权依据格式异常')
    sync.git('merge-base', '--is-ancestor', base, 'HEAD')
    lock, current = sync.lock_at(base), sync.lock_at('HEAD')
    history = lock['history']
    if lock.get('preparationDay') is not None:
        raise ValueError('备课占用不能作为实际课堂消息的放行依据')
    if lock.get('holder') != actor or current['history'][:len(history)] != history:
        raise ValueError('放行所记的授课端与对应提交的授课权不一致')
    at = dt.datetime.fromisoformat(entry['时间'])
    ended = current['history'][len(history):]
    if at < dt.datetime.fromisoformat(lock['since']) or (
            ended and at > dt.datetime.fromisoformat(ended[0]['at'])):
        raise ValueError('放行时间超出所记端的授课权持有时段')
    return actor


def replay_one(f, st, e, pre, *, advance_state=False):
    """按放行时的规则重跑整条检查。放行记的规则版本必须是当前或上次提交的规则文件真实算得出的版本，
    否则判伪造（审计五：乱写规则版本可让重放只核底线）。"""
    global RULES, TERMS, RULE_FILE_BASELINE
    try:
        actor = replay_authority(e)
    except (RuntimeError, TypeError, KeyError, ValueError, OSError) as exc:
        return [('闸S24', f'放行授课权依据无法核回：{exc}')]
    citation = e.get('考核引文口径')
    if citation not in (None, EXAM_CITATION_POLICY):
        return [('闸S24', '放行所记的考核引文口径无法核回')]
    ver = e.get('规则版本')
    typ = parse_draft(f.read_text(encoding='utf-8'))[0].get('类型')
    if typ not in TYPES or typ != e.get('类型') or e.get('版本范围') not in (None, '消息类型'):
        return [('闸S00', '放行类型或规则版本的范围与原稿不符')]
    # 已发放行沿用写入时的口径，旧版本仍须等于当时完整前态算出的真实指纹。
    scope = typ if e.get('版本范围') == '消息类型' else None
    swap = None
    current_rules = compatible_version(ver, pre.get('新要求'), scope)
    if not current_rules and st.get('天') == 3:
        # 已发而尚未保存的旧稿按当时的精确版本核回。只走历史入口。
        recorded = pre.get('新要求', [])
        ids = {r.get('编号') for r in recorded}
        current_rules = any(added not in ids and compatible_version(ver, recorded, scope, bundle)
                            for added, bundle in day3_previous_rule_bundles())
    if not current_rules:
        hr = subprocess.run(['git', 'show', 'HEAD:' + str(RULES.relative_to(ROOT))], cwd=ROOT, capture_output=True)
        ht = subprocess.run(['git', 'show', 'HEAD:' + str(TERMS.relative_to(ROOT))], cwd=ROOT, capture_output=True)
        hb = subprocess.run(['git', 'show', 'HEAD:' + str(RULE_FILE_BASELINE.relative_to(ROOT))], cwd=ROOT, capture_output=True)
        if hr.returncode or ht.returncode or hb.returncode or not compatible_version(ver, pre.get('新要求'), scope, (hr.stdout, ht.stdout, hb.stdout)):
            return [('闸S00', '放行记的规则版本既不是当前规则、也不是上次提交的规则算得出的（放行记录被改或伪造）')]
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix='闸门重放'))
        (tmp / 'r.json').write_bytes(hr.stdout)
        (tmp / 't.json').write_bytes(ht.stdout)
        (tmp / 'b.json').write_bytes(hb.stdout)
        swap = (RULES, TERMS, RULE_FILE_BASELINE, tmp)
        RULES, TERMS, RULE_FILE_BASELINE = tmp / 'r.json', tmp / 't.json', tmp / 'b.json'
        _CANARY_IDS.clear()
    try:
        next_labels = None
        if (current_rules and e.get('包') and saved_course_continuation(st)
                and e.get('续课逐件封存') is not True):
            return [('闸S19', '同课续课固定稿缺逐件封存标记')]
        if e.get('续课逐件封存') is True:
            if not e.get('包') or not saved_course_continuation(st):
                return [('闸S19', '放行没有已保存的同课次续课依据')]
            _, target, next_labels = continuation_fixed_material(st, e.get('路线选择原话', ''))
            if target.resolve() != f.resolve():
                return [('闸S19', '放行不是实际停点可取的固定稿')]
        recorded_intake = e.get('本次接手简报')
        res, header, body, _, _ = gate_one(f, st, package=bool(e.get('包')), actor=actor, intake=recorded_intake,
                                          replay_version=ver, replay_live=current_rules, expect_next=next_labels,
                                          replay_exam_citation=citation == EXAM_CITATION_POLICY)
        if is_intake(header, body) and (not isinstance(recorded_intake, dict) or recorded_intake.get('端') != actor):
            res.add('闸S46', '接手报告缺放行时绑定的本端简报')
        if res.ok and advance_state:
            advance(st, header, body)
        return res.errors
    except SystemExit as exc:
        return [('闸S00', f'重放失败：{exc}')]
    finally:
        if swap:
            import shutil
            RULES, TERMS, RULE_FILE_BASELINE, tmp = swap
            shutil.rmtree(tmp, ignore_errors=True)
            _CANARY_IDS.clear()


def day3_previous_rule_bundles():
    """逐次撤回未保存课次的要求更新。旧放行只认实际使用的完整指纹。"""
    previous_rules = copy.deepcopy(rules())
    archived = previous_rules.get('课堂新增要求', {})
    mapping = previous_rules.get('对照', {}).get('节·讲课框架·课中新增要求的日结落实', {})
    previous_files = load_json(RULE_FILE_BASELINE, {})
    # 2026-11-27 只为用户确认免核改了实发核对程序；旧放行时的实发核对程序指纹还原为交接时的值。
    previous_files['实发核对.py'] = 'f8eb79fa5fe3e7dc18f22240e2ac758a9dc106d9e52d4dabb5bf14b988d19578'
    recorded = (
        (REASONING_REQUIREMENT, ('RQ-896f45d12015402d', FRESH_REVIEWER_REQUIREMENT), '9a28f8bd08fd', '2026-11-26T10:53:18+08:00',
         '4db76711fcfcbf60df3299f4b16f714452f70e564bf346e95707ed8fa18639f2',
         '415efe1acbb97cce5190da4da56caa9eb510d2a7bf60b2e23a8c67931348d005',
         'e0be88b9d07514b58855c326edcf239a8e83f2bbbabbdf37356cb914ea6b3b46',
         'd2689c9f37972b0f694a108669e92102e6345daa639bfd7a1a03fb57d98e5e71'),
        (PLAIN_WORDING_REQUIREMENT, (), '234e42103a82', '2026-11-26T10:32:00+08:00',
         'a0e20085acff4f55ea60d767cde9f0b0f780e47bb4a125119c0897c0b3b946f2',
         '1d6f2cd75f39eb1d57dc3d010575c77cff5bb9029311abbeb2b39d4e82fc9748',
         'dfaade09a6aa4b5f62e90e9918b1e40bd63901076f8c4c3728a5709d1bfac15d',
         '93037b94aefffac2ae9d65d3140b12d250eaa2ecde1ec3a5ac69ade4ab250cbc'),
        (WORDING_REQUIREMENT, (), 'f20fadc9b95c', '2026-11-26T10:11:37+08:00',
         'a9e2c1a28de736e443268303254a456b890c7102e6d99d16157e44414f3179b0',
         'e3f6db1762a08f47a42fc3e23e6235ea8e082204919e4492e74f9b9f12060832',
         '4e485a4e01c889d0ae6a715405c61c68daeaf76210f3203c861db0ee7e5d7564',
         '73ff74bf9b8f1a5f574d3ff857a6259193d66cb8b8360bb63bef0fd1a3488e73'),
        (PICTURE_TRACE_REQUIREMENT, (), '1c7d49a0f0be', '2026-11-26T07:59:50+08:00',
         '486794175c6428ea2bc8c705372bf0a35dd7eb73947995bc6e76bb5a5aa3f33b',
         '649521d17ee3c428226efc5a3394d41a4b1f0456c8df57b4e859d4a8812e8d2d',
         '1a002a9e59a0413813532a3b81ac23ac1742273577d1f020c7b26310c6d25671',
         '71c2730dec18ed54754f7af86c94b542f09623b614e880e497aba32e55cc586c'),
        (READTHROUGH_REQUIREMENT, ('RQ-03d5837a8c9f4b3a', 'RQ-3918ca61f54e43eb', 'RQ-2493f6ab6c01413f'),
         '6db536e1c4ba', '2026-11-23T05:21:04+08:00',
         'd21accfe46bda724c57d9a0a3a3f624c735c2aedae547419d7a2db8ec64f232b',
         '9e5127fad5501ca1abae10e08cbc86339b9e9c067f0ce99538681e86d1f5959a',
         '6a5b6907fd54944ff7e206ba7bbc07e09cda2e5ad5ff78b1eb71858b1a1d739c',
         '5c68c3385c623ea17e6023a8289e81c629aebdc82180bf1a3542a8fa111ef998'),
    )
    for added, related, fingerprint, confirmed, gate_hash, framework_hash, rules_hash, baseline_hash in recorded:
        for key in (added, *related):
            sample = archived.pop(key, {}).get('坏样例')
            if sample:
                previous_files.pop(f'发送闸门/回归/{sample}', None)
        previous_files['发送闸门/说明.md'] = 'ddefb647bf9bcf50dba434b822e458d3cac2cdaf92fe45921996ba92fd1f453c'
        mapping.update(指纹=fingerprint, 确认=f'GPT {confirmed}')
        original_rules = (json.dumps(previous_rules, ensure_ascii=False, indent=1) + '\n').encode()
        previous_files.update({'发送闸门.py': gate_hash, '发送闸门/规则.json': sha256(original_rules),
                               '进度/讲课框架.md': framework_hash})
        original_files = (json.dumps(previous_files, ensure_ascii=False, indent=1) + '\n').encode()
        if sha256(original_rules) == rules_hash and sha256(original_files) == baseline_hash:
            yield added, (original_rules, TERMS.read_bytes(), original_files)


def session_integrity(state):
    """会话只许追加：和上次提交的同日会话比，旧放行（含归档）一条不能少、不能改；每条放行都能核回草稿原文。"""
    probs = []
    paths = '发送闸门/会话'
    prior = head_json(f'{paths}/当前.json')
    if prior and not state:
        return ['已提交的课堂会话指针或对应会话文件丢失，不能跳过对账']
    touched = subprocess.run(['git', 'status', '--porcelain', '-z', '-uall', '--', paths],
                             cwd=ROOT, capture_output=True, check=True).stdout.decode()
    current_name = f'{paths}/第{int(state["天"]):02d}天.json' if state else None
    for item in touched.split('\0'):
        if re.fullmatch(f'{paths}/第[0-9]+天.json', item[3:]) and item[3:] != current_name:
            probs.append(f'已有会话只能在当前课堂维护：{item[3:]}')
    if not state:
        return probs
    old = session_releases(saved_session(state))
    entries = session_releases(state)
    if any(not isinstance(e, dict) for e in entries):
        return probs + ['放行记录格式异常']
    if entries[:len(old)] != old:
        probs.append('上次保存的放行有删改或重排；会话记录只许追加')
    if [e.get('序号') for e in entries] != list(range(1, len(entries) + 1)):
        probs.append('放行序号必须从1开始连续，不能插入、跳过或重复')
    home = f'{paths}/草稿/第{int(state["天"]):02d}天/'
    prep = f'发送闸门/备课/第{int(state["天"]):02d}天/'
    for e in entries:
        rel = e.get('文件') or ''
        f = ROOT / rel
        if not rel.startswith((home, prep)) or f.is_symlink() or relpath(f) != rel:
            probs.append(f'放行第{e.get("序号")}条草稿不在当日草稿或封存目录：{rel}')
        elif not f.is_file():
            probs.append(f'放行第{e.get("序号")}条的草稿文件不见了：{rel}（放行记录核不回原文）')
        elif sha256(f.read_text(encoding='utf-8').encode('utf-8')) != e.get('哈希'):
            probs.append(f'放行第{e.get("序号")}条的草稿在放行后被改过：{rel}')
    return probs


def release_evidence(day, seq):
    state = load_session(day)
    if not state:
        raise ValueError(f'找不到第{day}天课堂会话')
    entries = session_releases(state)
    if not 1 <= seq <= len(entries):
        return None
    entry = entries[seq - 1]
    if entry.get('序号') != seq:
        raise ValueError(f'第{day}天放行记录序号不连续')
    if '待发图文' in entry:
        if classroom_number(entry) != seq:
            return {'课堂条号': classroom_number(entry), '待发图文': entry['待发图文']}
        return entry['待发图文']
    if not legacy_release_module(state, entry):
        raise ValueError(f'第{day}天第{seq}条没有可验证的历史放行图文')
    draft = (ROOT / entry['文件']).read_text(encoding='utf-8')
    if sha256(draft.encode()) != entry['哈希']:
        raise ValueError('原放行稿与原始指纹不一致')
    return delivery_record(delivery_plan(parse_draft(draft)[1]))


# GPT 放行必须取得实发证据。按本会话可用的官方接口或对应账户导出核对，手机画面由收件端另证。
# Claude 端沿用已授权的逐段原样发送口径。
# 只对明确记为 Claude 端的放行免平台核对；GPT端、缺端旧记录及其他取值照旧要求。
NO_READBACK_ENDS = frozenset({'Claude'})


def release_actor(entry):
    authority = entry.get('授课权依据')
    actor = authority.get('端') if isinstance(authority, dict) else None
    return actor if actor in ('Claude', 'GPT') else None


def release_needs_readback(day, seq):
    entries = session_releases(load_session(day) or {})
    if not 1 <= seq <= len(entries):
        return True
    side = release_actor(entries[seq - 1])
    return side not in NO_READBACK_ENDS


def tracked_releases():
    """跨课次从放行原记录重建待核索引，旧课次的免核与延期范围沿用原约定。"""
    tracked = {}
    for path in SESSION_DIR.glob('第*天.json'):
        state = load_json(path)
        for row in session_releases(state):
            if tracks_receipt(row):
                tracked[(state['天'], row['序号'])] = row
    return tracked


def tracks_receipt(row):
    return row.get('实发核验') == '随进度跟踪' and release_actor(row) == 'GPT'


def pending_receipt_status(additional_reports=()):
    from 实发核对 import save_problems
    tracked = tracked_releases()
    if not tracked:
        return []
    outstanding = {}
    issues = save_problems(SESSION_DIR / '实发核对', release_evidence, lambda d: len(session_releases(load_session(d))),
                           readback_required=release_needs_readback, tracked=tracked, outstanding=outstanding,
                           additional_reports=additional_reports)
    if issues:
        raise ValueError('；'.join(issues))
    return [f'第{day}天第{classroom_number(tracked[(day, seq)])}条（流水{seq}）：{reason}'
            for (day, seq), reason in sorted(outstanding.items())]


def automatic_readback_files(actor, *, preview=False):
    """返回正式相对路径及相应缓存。预演只读取工作区，不发布或清理正式文件。"""
    if actor != 'GPT':
        return {}
    state = current_session()
    tracked = tracked_releases()
    candidates = dict(tracked)
    for row in new_releases(state) if state else ():
        if release_actor(row) == 'GPT':
            candidates[(state['天'], row['序号'])] = row
    by_day = {}
    for (day, seq), row in sorted(candidates.items()):
        by_day.setdefault(day, []).append(row)
    generated = {}
    for day, rows in by_day.items():
        generated.update(readback_day(day, rows, tracked, preview))
    return generated


def readback_day(day, pending, tracked, preview):
    from 实发核对 import read_report, record_report, save_problems
    from 工具.Codex平台读回 import Unavailable, release_reports, verified_release_report
    import 协作同步 as sync

    root = SESSION_DIR / '实发核对'
    folder = root / f'第{day:02d}天'
    cache = sync.git_dir() / 'math2-codex-readback'
    groups = []
    for row in pending:
        if (not groups or row['序号'] != groups[-1][-1]['序号'] + 1
                or row.get('Codex线程') != groups[-1][-1].get('Codex线程')
                or row.get('授课权依据') != groups[-1][-1].get('授课权依据')
                or tracks_receipt(row) != tracks_receipt(groups[-1][-1])):
            groups.append([])
        groups[-1].append(row)

    identities = {}
    def problems(verified=None, additional_reports=()):
        return save_problems(root, release_evidence, lambda d: len(session_releases(load_session(d))),
                             readback_required=release_needs_readback,
                             new_gpt_releases=[(day, row['序号']) for row in pending],
                             verified=verified, additional_reports=additional_reports, tracked=tracked, identities=identities)

    verified = set()
    initial = problems(verified)
    if initial and all((day, row['序号']) in tracked for row in pending):
        raise ValueError('；'.join(initial))
    generated = {}
    if initial or any((day, row['序号']) not in verified for row in pending):
        reports = []
        try:
            for group in groups:
                if all((day, row['序号']) in verified for row in group):
                    continue
                thread = group[0].get('Codex线程')
                if all((day, row['序号']) in tracked for row in group):
                    if thread:
                        reports.extend(release_reports(thread, day, group, release_evidence, allow_pending=True))
                elif thread:
                    reports.append(verified_release_report(thread, day, group, release_evidence))
                else:
                    raise ValueError('放行未记录 Codex 线程，请任课端从原客户端按实际消息 ID 导入')
        except (Unavailable, ValueError, KeyError, TypeError, OSError, TimeoutError) as exc:
            raise ValueError(f'Codex 自动核对未完成：{exc}。保留本地放行，任课端补齐实收证据后重试。') from exc
        if folder.resolve() != folder or (cache / folder.name).resolve() != cache / folder.name:
            raise ValueError('自动核对证据目录不能重定向')
        for report in reports:
            for seq, msg in enumerate(report['消息'], report['起号']):
                old_id = identities.get((day, seq))
                if old_id is not None and old_id != msg['消息ID']:
                    raise ValueError('本次实发与已登记的对应消息 ID 不一致')
            cached = record_report(report, cache, return_path=True)
            if cached.is_symlink() or read_report(cached)[0] != report:
                raise ValueError('实发核对缓存与本次平台观测不符')
            target = folder / cached.name
            generated[target.relative_to(ROOT).as_posix()] = cached
            if preview and not target.exists():
                continue
            if not target.exists():
                folder.mkdir(parents=True, exist_ok=True)
                # 完整写入后发布，避免中断留下半个 JSON；与 git 目录位于不同磁盘时也可工作。
                with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
                    tmp.write(cached.read_bytes())
                staged = Path(tmp.name)
                try:
                    os.link(staged, target)
                except FileExistsError:
                    pass
                finally:
                    staged.unlink(missing_ok=True)
            if target.is_symlink() or target.read_bytes() != cached.read_bytes():
                raise ValueError('自动核对摘要同名内容不一致')
        remaining = problems(additional_reports=generated.values() if preview else ())
        if remaining:
            raise ValueError('；'.join(remaining))

    # 流程审查包可能已落盘；只自动随存此批、同线程且与本机生成缓存逐字节相同的文件。
    for group in groups:
        thread = group[0].get('Codex线程')
        for target in folder.glob('*.json'):
            cached = cache / folder.name / target.name
            if not cached.is_file() or target.is_symlink() or cached.is_symlink():
                continue
            report, _, _ = read_report(target)
            if (group[0]['序号'] <= report['起号'] <= report['止号'] <= group[-1]['序号']
                    and report['来源'] in (f'Codex 会话 {thread}', f'Codex 账户导出 {thread}')
                    and target.read_bytes() == cached.read_bytes()):
                generated[target.relative_to(ROOT).as_posix()] = cached
    return generated


def cmd_actual_delivery(args):
    from 实发核对 import import_export, import_attachment_supplement
    teaching_authority()
    try:
        root = SESSION_DIR / '实发核对'
        if args.补图原记录:
            original = root / args.补图原记录
            key = import_attachment_supplement(Path(args.导出), original, root, release_evidence)
            print('实发补图证据摘要：' + key)
            return
        key, issues, unknown = import_export(Path(args.导出), root, release_evidence)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise SystemExit(f'实发核对失败：{exc}') from exc
    print('实发证据摘要：' + key)
    for msg in issues:
        print('不一致：' + msg)
    for msg in unknown:
        print('未证实：' + msg)
    if issues:
        raise SystemExit(1)
    if unknown:
        raise SystemExit(2)
    print('指定范围的平台导出与放行逐条一致。')


DAY3_DEFERRED_BASE = '30ce39e5582576a935b451ecce93c1749860bc5c'
DAY3_DEFERRED_LIST = '发送闸门/会话/实发核对/第03天-延期核验清单.json'
DAY3_DEFERRED_SHA256 = '0bb7f41ea9976208c5136249437843872d38048ed25aa2e17048ca0c6b2938f5'


def day3_attachment_deferral(files, state, recon_only):
    path = ROOT / DAY3_DEFERRED_LIST
    base = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    reissue = system_task().get('pendingClassroomReissue')
    if (recon_only or base != DAY3_DEFERRED_BASE or not state or state.get('天') != 3
            or len(session_releases(state)) != 19 or reissue != {
                'day': 3, 'event': 'D03-concept-03', 'segment': 5, 'number': 17}
            or DAY3_DEFERRED_LIST not in files or not path.is_file()
            or sha256(path.read_bytes()) != DAY3_DEFERRED_SHA256):
        raise ValueError('附件延期仅适用于第3天原第17条暂停交接及其固定待核清单')
    return {(3, row['放行流水'], row['课堂条号'], row['平台消息ID'], row['图文位置'], row['基线SHA256'])
            for row in load_json(path)}


def day_end_problems(files, recon_only=False, defer_attachment_evidence=False, *, preview_evidence=None):
    probs = []
    if not recon_only and not selftest(quiet=True):   # 只对账时由 协作同步.py check 先跑过自检
        probs.append('闸门自检未通过')
    state = current_session()
    probs += reconcile_problems(state)
    from 实发核对 import save_problems
    evidence_root = SESSION_DIR / '实发核对'
    original = subprocess.run(['git', 'diff', '--quiet', '--no-renames', '--diff-filter=DMT', 'HEAD',
                               '--', str(evidence_root.relative_to(ROOT))], cwd=ROOT)
    if original.returncode:
        probs.append('已入库实发核对证据缺失、改写或无法从提交确认；更正请另导入')
    deferred = set()
    if defer_attachment_evidence:
        try:
            deferred = day3_attachment_deferral(files, state, recon_only)
        except ValueError as exc:
            probs.append(str(exc))
    probs += save_problems(evidence_root, release_evidence, lambda day: len(session_releases(load_session(day))),
                           deferred=deferred, readback_required=release_needs_readback,
                           additional_reports=(preview_evidence or {}).values(), tracked=tracked_releases(),
                           new_gpt_releases=[(state['天'], e['序号']) for e in new_releases(state)
                                             if release_actor(e) == 'GPT'] if state else ())
    probs += process_save_problems(files, not recon_only, preview_evidence)
    if not state:
        return probs + requirement_wording_problems(state, rules())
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
        # 课后仅新增已核对过的收件证据时，不重复已经保存的日结。
        receipt_only = closed and not new_releases(state) and all(
            path.startswith('发送闸门/会话/实发核对/') for path in process_change_set())
        if not day_changed and (not closed or receipt_only):
            return probs + requirement_wording_problems(state, rules())
    fw = (ROOT / '进度/讲课框架.md').read_text(encoding='utf-8')
    probs += requirement_day_end_problems(state, rules(), fw)
    if not state.get('放行'):
        return probs
    tl = terms()
    days = {t['词']: set(t.get('已讲', [])) for t in tl['术语']}
    for w_ in state.get('本次已讲', []):
        if state['天'] not in days.get(w_, set()):
            probs.append(f'本次新讲的“{w_}”没写回 发送闸门/术语.json 的“已讲”（第{state["天"]}天）')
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


def cmd_preparation_check(args):
    """备课保存对账不重新写日结；完成时按同一公开开课门槛逐份核。"""
    import 协作同步 as sync
    owner = teaching_authority(allow_preparation=True, day=args.天)
    problems = []
    try:
        sync.preparation_scope(args.文件, args.天)
        if args.完成:
            requirements = (load_session(args.天) or {}).get('新要求', [])
            require_day_preparation(args.天, requirements, owner['端'])
    except (RuntimeError, SystemExit, ValueError) as exc:
        problems.append(str(exc))
    state = current_session()
    problems.extend(reconcile_problems(state))
    from 实发核对 import save_problems
    problems.extend(save_problems(SESSION_DIR / '实发核对', release_evidence,
                                  lambda day: len(session_releases(load_session(day))),
                                  readback_required=release_needs_readback, tracked=tracked_releases()))
    print(json.dumps({'passed': not problems, 'problems': problems}, ensure_ascii=False))
    if problems and not args.json:
        raise SystemExit(1)


def cmd_day_end(args):
    probs = day_end_problems(args.文件, recon_only=args.只对账,
                            defer_attachment_evidence=args.延期附件核验)
    if args.json:
        print(json.dumps({'passed': not probs, 'problems': probs}, ensure_ascii=False))
    else:
        for x in probs:
            print(' - ' + x)
        print('日结检查：' + ('通过' if not probs else f'未通过（{len(probs)} 项），补齐后才能保存释放'))
    raise SystemExit(0 if not probs or args.json else 1)


# ---------------------------------------------------------------- 自检

def historical_regression_problems():
    """历史坏稿的定向触发、相邻对照和本轮维护独审记录。"""
    index = load_json(REGRESS_DIR / '历史问题对照.json')
    if not isinstance(index, dict):
        return ['缺历史问题对照']
    sources = index['问题来源']
    samples = index['程序反例']
    reviews = index['维护独立盲评']
    required = set(('J01 J03 J05 J07 J11 J12 J13 J14 J17 J18 J20 J21 J22 J26 J32 J47 J48 J49 '
                    'J50 J56 J57 J58 J59 J60 J61 J62 J63 J64 J65 系统S01 系统S05 系统S07 系统S15 '
                    '系统S21 系统S33 系统S34 系统S37 系统S39 系统S46 系统S47 系统S48 系统S50 系统S51 '
                    '系统S52 系统S53 系统S54').split())
    covered = {key for row in samples + reviews for key in row['条目']}
    errors = []
    if required - covered or set(sources) != covered:
        errors.append('历史问题来源与反例编号不全或彼此不一致')
    for key, row in sources.items():
        path = ROOT / row['问题表']
        marker = r'^\|\s*' + re.escape(row['表内编号']) + r'(?:\s|\|)'
        if not path.is_file() or not re.search(marker, path.read_text(encoding='utf-8'), re.M):
            errors.append(f'{key} 的历史问题表找不到该编号')
    rl = rules()
    extra = load_json(REGRESS_DIR / '其他历史问题.json')
    if not isinstance(extra, dict):
        return errors + ['缺其余历史问题逐项分类与反例']
    items = written_items()
    classified = extra['来源分类']
    curriculum_ids = {key for key in items if re.fullmatch(r'T\d{3}|J\d{2}|系统S\d{2}', key)}
    md_sources = set()
    for path in REGRESS_DIR.glob('*.md'):
        header, _ = parse_draft(path.read_text(encoding='utf-8'))
        md_sources.update(split_items(header.get('来源', '')))
    missing = curriculum_ids - md_sources - set(sources) - set(classified)
    if missing or set(classified) - curriculum_ids:
        errors.append('历史问题登记覆盖不全或有未知编号：' + '、'.join(sorted(missing | (set(classified) - curriculum_ids))))
    covered_extra = {key for row in extra['维护独立盲评'] + extra['程序反例'] for key in row['条目']}
    covered_extra.update(extra['推送读回']['条目'])
    source_locations = {}
    for key, entry in classified.items():
        text = items.get(key, '')
        if entry.get('后来事例') and entry['后来事例'] not in items:
            errors.append(f'{key} 的后来事例不能核回')
        if entry['证据类型'] == '问题表列为防范':
            if key in covered_extra or '潜在' not in text or entry.get('后来事例'):
                errors.append(f'{key} 的历史/防范归类与来源不符')
        elif key not in covered_extra:
            errors.append(f'{key} 缺定向反例')
        path = ROOT / entry['问题表']
        marker = re.compile(r'(?:^\|\s*|^#{1,4}\s*(?:第.{0,24}｜)?)' + re.escape(entry['表内编号']) + r'(?!\d)')
        lines = path.read_text(encoding='utf-8-sig').splitlines() if path.is_file() else []
        line_number = next((i for i, line in enumerate(lines, 1) if marker.search(line)), None)
        if line_number is None:
            errors.append(f'{key} 缺问题表原始位置')
        else:
            source_locations[key] = f'{entry["问题表"]}:{line_number}'
    if covered_extra - set(classified):
        errors.append('额外历史反例含未登记来源')
    import 协作同步 as sync
    readback = extra['推送读回']
    if any(readback['检查'] not in rl['对照'][k]['检查'] for k in readback['条目']):
        errors.append('保存完成的历史问题未绑定远端读回')
    for observed, expected in [('b' * 40, False), ('a' * 40, True)]:
        try:
            sync.verify_remote_readback('a' * 40, observed + '\trefs/heads/main')
            accepted = True
        except RuntimeError:
            accepted = False
        if accepted != expected:
            errors.append('远端返回的提交与待保存提交不同却报告成功，或相同提交误拦')
    reviews = reviews + extra['维护独立盲评']
    samples = samples + extra['程序反例']
    process_q = {q['编号']: q for q in rl['流程审查项']}
    for row in reviews:
        check = row['复核环节']
        if any(check not in rl['对照'][key]['检查'] for key in row['条目']):
            errors.append(f'{row["条目"]} 的独立复核环节未接入对照表：{check}')
        for side, decision in [('坏稿', '不过'), ('改正片段', '过')]:
            record = row[side]
            parts = [row['情境'], record['正文'], record['结论'], record['理由']]
            digest = sha256(json.dumps(parts, ensure_ascii=False, separators=(',', ':')).encode())
            if record['结论'] != decision or not record['理由'].strip() or digest != record['审查指纹']:
                errors.append(f'{row["条目"]} 的{side}未绑定本项的独立维护审查')
            if check.startswith('流程·') and row in extra['维护独立盲评']:
                q = process_q.get(check, {})
                if q.get('时机') != row['消息类型']:
                    errors.append(f'{check} 没有在 {row["消息类型"]} 审查')
                    continue
                position = source_locations.get(row['条目'][0], '')
                answer = {'结论': decision, '说明': record['理由'], '依据位置': position, '引用': record['正文']}
                if q['时机'] == '开场':
                    header = {'类型': '开场', '天': '3', '事件': 'D03-opening-01', '段': '1'}
                    ctx = build_ctx(case_state(header), dict(header, _body=record['正文']))
                    secs = sections(record['正文'])
                    if check not in {item['编号'] for item in review_items('开场', secs, ctx)}:
                        errors.append(f'开场审查包缺少 {check}')
                    replay = {'草稿哈希': digest, '逐项': {check: answer}}
                    results = validate_review(replay, digest, record['正文'], header, secs, '开场', ctx)
                    refused = any(code == '闸S24' and message.startswith(check + ' ') for code, message in results)
                else:
                    refused = bool(process_answer_problems([q], {check: answer}))
                if refused != (decision == '不过'):
                    errors.append(f'{row["条目"]} 的{side}流程结论与实际拒绝不符')
            if check.startswith('Q'):
                # 按无标签片段走课堂的真实派题与收回答案路径。仅计本项的具体拒绝，不计缺回执。
                text = record['正文']
                typ = row['消息类型']
                header = {'类型': typ, '天': '3', '事件': 'D03-concept-03', '段': '1'}
                ctx = build_ctx(case_state(header), dict(header, _body=text))
                ctx['_body'] = text
                secs = sections(text)
                if check not in {item['编号'] for item in review_items(typ, secs, ctx)}:
                    errors.append(f'{row["条目"]} 的{side}在审查包中收不到 {check}')
                else:
                    # 只检查这个独立结论的传递，不为片段制作可用于课堂的有效回执。
                    answer = {'结论': decision, '说明': record['理由'], '引用': text}
                    replay = {'草稿哈希': digest, '逐项': {check: answer}}
                    results = validate_review(replay, digest, text, header, secs, typ, ctx)
                    refused = any(code == '闸S24' and reason.startswith(check + ' 审查不过')
                                  for code, reason in results)
                    if refused != (decision == '不过'):
                        errors.append(f'{row["条目"]} 的{side}未按独立复核 {check} 的结论执行')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / '定向回归.md'
        registry = rl['已核错稿']
        referenced = {key for key, entry in rl['对照'].items() if '闸S47' in entry['检查']}
        if referenced != {key for proven in registry.values() for key in proven['条目']}:
            errors.append('实时错稿清单的条目与对照表不一致')
        checked = set()
        for row in reviews:
            body = row['坏稿']['正文']
            key = sha256(body.encode())
            known = registry.get(key)
            if known is None:
                continue
            checked.add(key)
            if known['条目'] != row['条目'] or known['类型'] != row.get('消息类型'):
                errors.append(f'{row["条目"]} 的实时错稿未绑定已审正文及场景')
                continue
            typ = known['类型']
            meta = {'类型': typ, '天': '3', '事件': 'D03-concept-03', '段': '1', **known.get('教学头', {})}
            controls = [(meta, body, True), (meta, row['改正片段']['正文'], False),
                        (meta, '辨析以下错误说法：' + body + '请指出问题。', False),
                        (dict(meta, 类型='净题'), body, False)]
            for field in known.get('教学头', {}):
                other = dict(meta)
                other[field] = {'天': '4', '事件': 'D03-question-05', '段名': '一般变换的证明'}[field]
                controls.append((other, body, False))
            for context, text, expected in controls:
                raw = '---\n' + '\n'.join(f'{k}：{v}' for k, v in context.items()) + '\n---\n' + text
                path.write_text(raw, encoding='utf-8')
                header, _ = parse_draft(raw)
                result = gate_one(path, case_state(header), simulate=True)[0]
                triggered = any(code == '闸S47' and known['原因'] in msg for code, msg in result.errors)
                if triggered != expected:
                    errors.append(f'{row["条目"]} 实时拦截误判或漏判（{context}）')
        if checked != set(registry):
            errors.append('实时错稿清单存在未以实际代码重放的记录')
        for row in samples:
            if '复用文件' in row:
                raw = (REGRESS_DIR / row['复用文件']).read_text(encoding='utf-8')
                drafts = [raw, raw.replace(*row['对照替换'])]
            elif '原稿文件' in row:
                raw = (REGRESS_DIR / row['原稿文件']).read_text(encoding='utf-8')
                header, bad = parse_draft(raw)
                try:
                    blob = (ROOT / header['证据文件']).read_bytes()
                    source = json.loads(blob)
                    pointer = header['证据JSON指针'].split('/')
                    turn, item = int(pointer[2]), int(pointer[4])
                    msg = source['turns'][turn]['items'][item]
                    a, b = map(int, header['证据字符范围'].split(':'))
                    exact = (pointer[1::2] == ['turns', 'items', 'text'] and msg['type'] == 'agentMessage'
                             and header['证据消息ID'] == msg['id'] and msg['text'][a:b] == bad
                             and header['证据文件SHA256'] == sha256(blob)
                             and header['证据正文SHA256'] == sha256(bad.encode()))
                except (OSError, KeyError, ValueError, IndexError):
                    exact = False
                if not exact:
                    errors.append(f'{row["条目"]} 的教师原文无法按范围或指纹核回')
                if '对照文件' in row:
                    good = parse_draft((REGRESS_DIR / row['对照文件']).read_text(encoding='utf-8'))[1]
                elif '对照替换' in row:
                    good = bad.replace(*row['对照替换'])
                else:
                    good = row['改正片段']
                prefix = raw.split('\n---\n', 1)[0] + '\n---\n'
                drafts = [prefix + bad, prefix + good]
            else:
                drafts = []
                for side, context in [('坏稿', '情境'), ('改正片段', '对照情境')]:
                    metadata = {'类型': '讲解', '天': 3, '事件': 'D03-concept-03', '段': 1, **row[context]}
                    head = []
                    for key, value in metadata.items():
                        if isinstance(value, (dict, list)):
                            value = json.dumps(value, ensure_ascii=False)
                        head.append(f'{key}：{value}')
                    drafts.append('---\n' + '\n'.join(head) + '\n---\n' + row[side])
            hits = []
            for raw in drafts:
                path.write_text(raw, encoding='utf-8')
                header, _ = parse_draft(raw)
                result = gate_one(path, case_state(header), simulate=True)[0]
                hits.append(any(code == row['检查'] and row['拒绝原因含'] in message for code, message in result.errors))
            if hits != [True, False]:
                errors.append(f'{row["条目"]} 坏稿与改正片段未区分“{row["拒绝原因含"]}”')
    return errors


def calc_regression_problems():
    basic = [
        (['A = [[2,1],[4,3]]', '逆(A) == [[F(3,2),F(-1,2)],[-2,1]]', '行列式(A) == 2'], ''),
        (['矩阵([[3]]) == [[3]]', '余子式([[0]],1,1)==1', '代数余子式([[3]],1,1)==1', '伴随([[0]])==[[1]]'], ''),
        (['0.1+0.2==0.3', '秩(E(2))/秩(E(3))==2/3', '1<1.0000001<1.0000002', 'sqrt(4)==2'], ''),
        (['1==1.0000001'], '不成立'),
        (['余子式([[3]],1.5,1)==1'], '需要整数'),
        (['余子式([[3]],1,0)==1'], '有效行号和列号'),
        (['伴随([[1,2]])==[[1]]'], '只对方阵'),
    ]
    symbolic = [
        (['导数(lambda x: x**2, 2) == 4', "极限(lambda x: (1-cos(sqrt(x)))/x, 0, '+') == F(1,2)"], ''),
        (['积分(sin,0,pi)==2', '导数(exp,1)==e', '二阶导数(sin,pi/2)==-1'], ''),
        (["导数(abs,0,'左')==-1", "导数(abs,0,'+')==1", "极限(sqrt,0,'右')==0"], ''),
        (['f = lambda x: F(1,3)*x**3', '导数(f,2)==4', '导数(tan,0)==1', '导数(ln,2)==1/2'], ''),
        (['积分(abs,-1,1)==1', '积分(sin,pi,0)==-2', '积分(sqrt,0,0)==0'], ''),
        (['极限(lambda x:x/x,0)==1', 'sqrt(2)**2==2'], ''),
        (['导数(abs,0)==0'], '左侧和右侧一阶导数'),
        (['二阶导数(lambda x:x*abs(x),0)==0'], '左侧和右侧二阶导数'),
        (['极限(lambda x:abs(x)/x,0)==0'], '左侧和右侧极限'),
        (['极限(lambda x:sin(1/x),0)==0'], '精确实数'),
        (['极限(lambda x:sqrt(x)*sqrt(x),0)==0'], '实数定义域'),
        (['导数(lambda x:x/x,0)==0'], '有限的精确实数'),
        (['积分(lambda x:x/x,0,0)==0'], '有限的精确实数'),
        (['积分(lambda x:1/x,-1,1)==0'], '整个闭区间'),
        (['导数(exp,1)==2.7182818'], '不成立'),
    ]
    try:
        _symbolic()
    except _CalcBackendUnavailable:
        symbolic = [(['导数(lambda x:x**2,2)==4'], '核算依赖.txt')]
    errors = []
    with tempfile.TemporaryDirectory(prefix='math2-calc-regression-') as folder:
        path = Path(folder) / '核算回归.md'
        for expressions, expected in basic + symbolic:
            header = '---\n类型：答疑\n天：3\n学生提问：要怎样核对这一步？\n'
            calc = ''.join(f'核算：{line}\n' for line in expressions)
            raw = header + calc + '---\n先核查这一步。\n\n回到：原题这一步。\n'
            path.write_text(raw, encoding='utf-8')
            result = gate_one(path, case_state(parse_draft(raw)[0]), simulate=True, regression=True)[0]
            # 这是定向机械回归，正式送审仍要有独立回执。
            found = [msg for code, msg in result.errors if code == '闸S20']
            if any(code not in ('闸S20', '闸S24') for code, _ in result.errors) or (
                    expected and (len(found) != 1 or expected not in found[0]) or not expected and found):
                errors.append(f'核算回归未达预期：{expressions[-1]}（{result.errors}）')
    return errors


def selftest(quiet=False):
    from 现行引用核对 import missing_references
    ok = True
    msgs = []
    rl = rules()
    # 1. 对照表完整：写明的每条规则、要求、问题都有落点，落点编号都存在
    codes = ({c['编号'] for c in rl['机械检查']} | {q['编号'] for q in rl['审查项']}
             | {q['编号'] for q in rl['流程审查项']} | {'程序·' + k for k in rl['流程程序']})
    table = rl['对照']
    cov, n_items = coverage_problems(rl)
    cov += rule_file_problems()
    for text, expected in (('把伴随的每格除以 d', False), ('把第二行的每格除以 2', True),
                           ('整行除以 2', True), ('R1÷2', True), ('第1列加第2列', True)):
        if bool(ROW_OP_RE.search(text)) != expected:
            cov.append(f'行列操作识别与实际操作范围不符：{text}')
    pool = frozen_pool()
    pool_names = [item[0] for item in pool]
    changes = rl.get('考核样例更正', {})
    if (changes.keys() & set(changes.values()) or len(set(changes.values())) != len(changes)
            or any(old not in pool_names or new not in pool_names or pool_names.index(new) <= pool_names.index(old)
                   for old, new in changes.items())):
        cov.append('考核样例更正须指向新追加、唯一且不成链的样例')
    if [name for name, _, _ in pool] != rl.get('考核池', []):
        cov.append('考核池清单有样例原文缺失')
    for name, excerpt, source in pool:
        if source != '好样例' and not anchor_windows(name, excerpt):
            cov.append(f'考核 {name} 在公开题面中找不到已登记的错处原文，须重新确认考核锚点')
    for name, group in EXAM_QUOTE_GROUPS.items():
        excerpt = next((body for file, body, _ in pool if file == name), '')
        fragments = list(group['错处'])
        if '呈现' in group:
            fragments.append(group['呈现'][0])
        if not all(matches_fragment(name, fragment, excerpt) for fragment in fragments):
            cov.append(f'考核 {name} 的组合引文未落到冻结题面')
        for rule, fragment in group.get('条文原句', {}).items():
            if not matches_fragment(name, fragment, written_items().get(rule, '')):
                cov.append(f'考核 {name} 的补充条文引文未落到登记来源')
    for quote, accepted in (
            ('开第3天', True), ('请开始第 3 天吧！', True), ('开始今天的课', True),
            ('开始', True), ('开始第4天吧', False), ('先别开始第3天', False),
            ('暂时不开始', False), ('继续', False)):
        if bool(opening_command_problem(quote, 3)) == accepted:
            cov.append(f'开课口令回归与预期不符：{quote}')
    cov += historical_regression_problems()
    cov += missing_references(ROOT)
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
        if not v.get('检查'):
            ok = False
            msgs.append(f'对照表 {k} 没有任何落点')
    # 2. 回归样例
    cases = sorted(REGRESS_DIR.glob('*.md'))
    passed = 0
    case_results = {}
    # 生命周期内的每条反例按引入时的规则检验；后续替换不会抹去原条文的可验证记录。
    sample_versions = {v['坏样例']: key for key, v in rl.get('课堂新增要求', {}).items()
                       if isinstance(v, dict) and isinstance(v.get('坏样例'), str)}
    for c in cases:
        raw = c.read_text(encoding='utf-8')
        header, body = parse_draft(raw)
        want = header.get('期望', '')
        state = case_state(header)
        state['回归要求版本'] = sample_versions.get(c.name) or header.get('情景要求版本')
        target = c
        if header.get('夹具审查') == '是':
            target = make_fixture(c, header, body, raw, state)
        res, h2, b2, raw2, ctx = gate_one(target, state, simulate=True, regression=True)
        if target != c:   # 夹具临时目录用完即删
            import shutil
            shutil.rmtree(Path(target).parent, ignore_errors=True)
        case_results[c.name] = (header, res.errors)
        codes_hit = {code for code, _ in res.errors}
        if want == '过':
            good = res.ok
        else:
            want_codes = set(split_items(want.replace('拦', '')))
            good = bool(want_codes & codes_hit)
        # 精确断言：须由指定原因拦下（期望含），且指定原因不得出现（期望不含），防止被别的错误顺带拦住。
        texts = [m for _, m in res.errors]
        for need in split_items(header.get('期望含', '')):
            good = good and any(need in m for m in texts)
        for avoid in split_items(header.get('期望不含', '')):
            good = good and not any(avoid in m for m in texts)
        if good:
            passed += 1
        else:
            ok = False
            msgs.append(f'回归样例未达期望：{c.name} 期望{want}，实际{"通过" if res.ok else "拦下 " + "、".join(sorted(codes_hit))}')
    # 3. 每个“已存在”的问题至少有一个回归样例或审查项（只有流程类除外）
    covered_by_case = certified_case_sources(rl)  # 自检上半段已重放每个已核错稿
    for c in cases:
        h, _ = parse_draft(c.read_text(encoding='utf-8'))
        covered_by_case |= set(split_items(h.get('来源', '')))
    for k, v in table.items():
        occurred_mech = re.match(r'^T\d{3}$', k) and any(c.startswith('闸') for c in v.get('检查', []))
        if (v.get('需样例') or occurred_mech) and k not in covered_by_case:
            ok = False
            msgs.append(f'{k} 标了“需样例”，回归目录里没有对应样例')
    fw = (ROOT / '进度/讲课框架.md').read_text(encoding='utf-8')
    requirement_problems = persisted_requirement_problems(rl, fw)
    if not requirement_problems:
        for req_id, req in rl.get('课堂新增要求', {}).items():
            header, errors = case_results.get(req['坏样例'], ({}, []))
            if not requirement_case_matches(req_id, req, header, errors):
                requirement_problems.append(f'{req_id} 的反例须因违反该条要求被拦下：{req["坏样例"]}')
    if requirement_problems:
        ok = False
        msgs.extend(requirement_problems)
    calc_problems = calc_regression_problems()
    if calc_problems:
        ok = False
        msgs.extend(calc_problems)
    # 4. 宽度估计校准（N1窄屏实测：原式超宽，窄屏版不超）
    cal = calibrate()
    reissue_error = reissue_regression() or registered_reissue_regression() or saved_course_regression()
    if reissue_error:
        ok = False
        msgs.append(reissue_error)
    feedback_error = feedback_summary_regression()
    if feedback_error:
        ok = False
        msgs.append(feedback_error)
    readthrough_error = readthrough_regression() or reasoning_regression()
    if readthrough_error:
        ok = False
        msgs.append(readthrough_error)
    reviewer_error = reviewer_reuse_regression()
    if reviewer_error:
        ok = False
        msgs.append(reviewer_error)
    mobile_error = mobile_delivery_test()
    if mobile_error:
        ok = False
        msgs.append(f'手机公式实际出站回归失败：{mobile_error}')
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
            '事件已完成': json.loads(header.get('情景已完成', '{}')),
            **({'应试调度': json.loads(header['情景应试调度'])} if header.get('情景应试调度') else {}),
            **({'搁置': json.loads(header['情景搁置'])} if header.get('情景搁置') else {})}


_CANARY_IDS = {}


@lru_cache(maxsize=128)
def is_thought_outcome_exam(name):
    header, body = parse_draft((REGRESS_DIR / name).read_text(encoding='utf-8'))
    codes = split_items(header.get('期望', '').replace('拦', ''))
    thought = section_text(sections(body), '思路')
    return '闸S43' in codes and bool(EARLY_ANSWER.search(plain_text(thought)))


def canary_accept(name, src, *, current_citation=False):
    """考核段可接受的条文编号：样例来源，加上闸门对这段实际拦下的每项检查所对应的全部写明条目。
    审查者写出其中任一条（这段确实违反的条文）即算答对，不要求猜中出题人想的那一条。"""
    key = (name, current_citation)
    if key not in _CANARY_IDS:
        ids = set(canary_ids(src)) - {'__无__'}
        c = REGRESS_DIR / name
        header, body = parse_draft(c.read_text(encoding='utf-8'))
        codes = set(split_items(header.get('期望', '').replace('拦', '')))   # 考核池只收“除出题针对的错外没有别的内容错”的样例
        for k, v in rules().get('对照', {}).items():
            if codes & set(v.get('检查', [])):
                ids.add(k)
        if current_citation and is_thought_outcome_exam(name) and written_items().get(THOUGHT_RULE):
            ids.add(THOUGHT_RULE)
        _CANARY_IDS[key] = ids or {'__无__'}
    return _CANARY_IDS[key]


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
    items = {}
    for i, q in enumerate(review_items(header.get('类型'), secs, ctx)):
        answer = {'结论': '过'}
        if lines_:
            answer['引用'] = lines_[i % len(lines_)]
        if q.get('编号') == 'Q32':
            answer['引用'] = body.strip()
        items[q['编号']] = answer
    for k, answer in items.items():
        if k.startswith('流程·'):
            answer.update(依据位置=relpath(case) + ':1', 说明='自检夹具专用，按此模拟情境检查流程字段')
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
    for req_id in split_items(header.get('夹具拒绝要求', '')):
        if req_id in items and REQUIREMENT_ID.fullmatch(req_id):
            items[req_id] = {'结论': '不过', '说明': '此处的处理违反本项要求。'}
    if header.get('夹具逐项') == '不适用':
        items = {k: {'结论': '不适用', '说明': '本段无此项，不适用'} for k in items}
    if header.get('夹具考核') == '编号不对':
        kh = {kid: {'结论': '不过', '说明': '违反要求99、T999'} for kid in kh}
    if header.get('夹具考核') == '无编号':
        kh = {kid: {'结论': '不过', '说明': '这段违反了写明规则'} for kid in kh}
    if header.get('夹具考核') == '判过':
        kh = {kid: {'结论': '过', '说明': '夹具：判过'} for kid in kh}
    cold = None if header.get('夹具缺冷读') == '是' else {
        '审查会话': header.get('夹具冷读会话', '回归冷读会话'), '审查者': header.get('夹具冷读者', '回归冷读者'),
        '前轮冷读者': split_items(header.get('夹具前轮冷读者', '')), '草稿哈希': digest, '结论': '过', '必须改': [],
        '逐句': (split_items(header['夹具冷读逐句']) if header.get('夹具冷读逐句') else
                 ['夹具冷读：段首能看懂', '夹具冷读：题目能看懂', '夹具冷读：步骤能看懂'])}
    if cold is not None and header.get('夹具冷读缺前轮') == '是':
        cold.pop('前轮冷读者')
    save_json(tmp / (case.name + '.审查-夹具.json'),
              {'仅回归': True, '冷读': cold, '草稿哈希': digest, '审查版本': 2, '规则版本': rules_version(state.get('新要求'), header.get('类型')),
               '写稿端': 'GPT', '审查端': 'GPT', '写稿会话': '回归写稿会话', '审查会话': '回归独立审查会话',
               '写稿人': header.get('夹具写稿人', '回归写稿人'),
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
    p = sub.add_parser('主控指令', help='读取本端教师在当前环节要做的操作和验收条件')
    p.add_argument('--天', type=int)
    p.add_argument('--稿', type=Path)
    p.add_argument('--环节', choices=('接手', '备课', '冷读', '独审', '取稿', '课堂', '保存', '验收'))
    p.add_argument('--json', action='store_true')
    p = sub.add_parser('开课')
    p.add_argument('--天', required=True)
    p.add_argument('--原话', required=True)
    p.add_argument('--重开', action='store_true', help='当天会话作废重建（用户要求从头重讲时）')
    for name in ('核', '试'):
        p = sub.add_parser(name)
        p.add_argument('草稿', nargs='+')
        p.add_argument('--原话', help='单独发小结或按段尾开始下一段时填写本次学生原话')
        p.add_argument('--回复流水', help='本次回复所接的课次:段尾放行流水')
    p = sub.add_parser('应试调度', help='用户授权后开启17天调度、搁置或恢复一段（只改课序，不放宽质量检查）')
    p.add_argument('--原话', required=True, help='用户本次授权的原话')
    p.add_argument('--动作', choices=YS_ACTIONS, default='开启')
    p.add_argument('--日期', help='开启时的北京时间日期，默认今天')
    p.add_argument('--事件')
    p.add_argument('--段', type=int)
    p = sub.add_parser('审查包')
    p.add_argument('草稿', nargs='+')
    p.add_argument('--封存', action='store_true')
    p = sub.add_parser('封存')
    p.add_argument('天')
    p.add_argument('--恢复', help='封存模拟的起始事件（默认系统状态 currentEventId）')
    p = sub.add_parser('备课清单')
    p.add_argument('--天', type=int, required=True)
    p = sub.add_parser('取')
    p.add_argument('文件', nargs='?')
    p.add_argument('--原话', help='按段尾开始下一段时，填写本次学生单独回复的原话')
    p.add_argument('--回复流水', help='本次回复所接的课次:段尾放行流水')
    p.add_argument('--只验', action='store_true', help='按实际停点预演当前固定稿，不写放行')
    p.add_argument('--按用户选择', help='用户明确要求先讲或示范时，记录当次真实原话以取已备讲解')
    p = sub.add_parser('新要求')
    p.add_argument('原话', nargs='?')
    p.add_argument('--旧项', help='迁移既有旧格式要求，例如 N01，追加绑定记录')
    p.add_argument('--要求', required=True, help='教师整理为简洁、可执行的中性要求')
    p.add_argument('--适用', nargs='+', choices=TEACHING_TYPES)
    p.add_argument('--替换', nargs='+', help='明确替换既有课堂要求，填写 RQ 编号；合并多条时依次列出')
    p.add_argument('--禁用', nargs='*')
    p.add_argument('--必含', nargs='*')
    p = sub.add_parser('落地要求')
    p.add_argument('编号')
    p.add_argument('样例')
    sub.add_parser('状态')
    sub.add_parser('日报')
    p = sub.add_parser('实发核对')
    p.add_argument('导出')
    p.add_argument('--补图原记录', help='仅补原读回的缺图，指定相对于实发核对目录的原记录路径')
    p = sub.add_parser('自检')
    p.add_argument('--json', action='store_true')
    sub.add_parser('对照表')
    p = sub.add_parser('接手报告模板')
    p.add_argument('--会话类型', choices=INTAKE_READ, required=True)
    p.add_argument('--模型', required=True)
    p.add_argument('--强度', choices=INTAKE_EFFORT, required=True)
    p.add_argument('--昨日共', type=int, required=True)
    p.add_argument('--已落实', type=int, required=True)
    p = sub.add_parser('流程审查包')
    p.add_argument('--日结', action='store_true', help='为日结或释放时的保存准备流程审查')
    p = sub.add_parser('确认规则文件')
    p.add_argument('文件', nargs='*')
    p.add_argument('--全部', action='store_true')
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
    p = sub.add_parser('备课检查')
    p.add_argument('--天', type=int, required=True)
    p.add_argument('--完成', action='store_true')
    p.add_argument('--json', action='store_true')
    p.add_argument('--文件', nargs='*', default=[])
    p = sub.add_parser('日结检查')
    p.add_argument('--json', action='store_true')
    p.add_argument('--文件', nargs='*', default=[])
    p.add_argument('--只对账', action='store_true', help='暂停、换端的普通保存用：只做对账和闸门记录入列检查')
    p.add_argument('--延期附件核验', action='store_true', help='仅限第3天本次经授权的暂停交接')
    a = ap.parse_args()
    if a.cmd == '主控指令':
        from 工具.主控指令 import show
        return show(sys.modules[__name__], a)
    try:
        from 工具.主控指令 import notify
        notify(sys.modules[__name__], a)
    except (Exception, SystemExit) as exc:
        # 审查包会冻结原稿，流程审查包可能保存读回。只有只读诊断可在提示损坏时继续。
        diagnostic = a.cmd in ('状态', '日报', '试', '备课清单', '接手报告模板', '备课检查', '日结检查', '自检')
        if not (diagnostic or (a.cmd == '取' and a.只验)):
            raise SystemExit(f'教师指令读取失败，已在执行{a.cmd}前中止：{exc}') from exc
        print(f'教师指令读取失败，继续只读诊断：{exc}', file=sys.stderr)
    if a.cmd == '开课':
        cmd_open(a)
    elif a.cmd == '应试调度':
        cmd_yingshi(a)
    elif a.cmd == '核':
        cmd_check(a, True)
    elif a.cmd == '试':
        cmd_check(a, False)
    elif a.cmd == '审查包':
        cmd_packet(a)
    elif a.cmd == '封存':
        cmd_seal(a)
    elif a.cmd == '备课清单':
        cmd_prepare_plan(a)
    elif a.cmd == '取':
        cmd_take(a)
    elif a.cmd == '新要求':
        teaching_authority()
        cmd_require(a)
    elif a.cmd == '考核锚点':
        cmd_anchor(a)
    elif a.cmd == '落地要求':
        teaching_authority()
        cmd_persist_requirement(a)
    elif a.cmd == '实发核对':
        cmd_actual_delivery(a)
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
    elif a.cmd == '接手报告模板':
        intake_template(a)
    elif a.cmd == '流程审查包':
        process_packet(a)
    elif a.cmd == '备课检查':
        cmd_preparation_check(a)
    elif a.cmd == '日结检查':
        cmd_day_end(a)
    elif a.cmd == '确认规则文件':
        cmd_confirm_rule_files(a)
    elif a.cmd == '确认对照':
        cmd_confirm(a)
    elif a.cmd == '对照表':
        cmd_table(a)


if __name__ == '__main__':
    main()
