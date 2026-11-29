"""从第3天两个真实算式复现独立引用及复算，不登记课堂事实。"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate


class ShortEquation(unittest.TestCase):
    def test_exact_equation_and_independent_reason(self):
        for equation, note in [
            ('-1+2=1,', '将 x=-1 和 y=2 代入原题第一式，左边相加得到右边的 1。'),
            ('|A|=(a-2)K,', '从第2列提出相同的因子 a-2，所余行列式为 K。'),
            ('X=-A^{-1}B^{-1}.', '在 AX=-B^{-1} 两边同时左乘逆矩阵，次序保持。'),
        ]:
            with self.subTest(equation=equation):
                literal = equation.rstrip('.,')
                self.assertFalse(gate.anchor_problem(equation, f'“{literal}”。{note}'))
                for generic in ['', '完全正确。', '已复核，符合要求。', '按第2份稿，完全无误。']:
                    self.assertTrue(gate.anchor_problem(equation, f'“{literal}”。{generic}'))

    def test_wrong_sign_order_or_incomplete_formula(self):
        for source, misquote in [
            ('-1+2=1,', '1+2=1'), ('-1+2=1,', '1'), ('-1+2=1,', '-1+2=10'),
            ('|A|=(a-2)K,', '|A|=(a+2)K'), ('X=-A^{-1}B^{-1}.', 'X=-B^{-1}A^{-1}'),
            ('|A|=(a-2)K,', '|A|=(a-2)K+1'), ('|A|=(a-2)K,', '(a-2)K'),
            ('|A|=(a-2)K,', '2'), ('X=-A^{-1}B^{-1}.', '1'),
        ]:
            with self.subTest(misquote=misquote):
                self.assertTrue(gate.anchor_problem(source, f'{misquote}，这是从第2列提出因子所得。'))


if __name__ == '__main__':
    unittest.main()
