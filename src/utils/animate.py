# src/utils/animate.py
"""
动画工具 - 命令行进度动画
"""

import time
import html
import random
from typing import List, Optional, Tuple

from .theme_palette import current_palette, runtime_accent


def _lighten(color: str) -> str:
    """根据当前主题以不同程度向白色混合强调色。"""
    value = (color or "").strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        return color or "#007acc"
    try:
        rgb = [int(value[i:i + 2], 16) for i in (0, 2, 4)]
    except ValueError:
        return color or "#007acc"
    amount = 0.30 if current_palette().is_dark else 0.10
    blended = [round(ch + (255 - ch) * amount) for ch in rgb]
    return "#" + "".join(f"{ch:02x}" for ch in blended)


# 动画类型定义
ANIMATE_TYPES = [
    # (type, [base_char, char1, char2])
    (0, [" ", "><('>", "><>"]),
    (0, [".", ".!|.|!.", ".!|.|!."]),
    (0, ["_", "_.--._", "_.-*-._"]),
    (0, ["-", "\\(^o^)/", "/(-.-)\\"]),
    (0, ["/", "2", "B"]),
    (0, ["-", ">o<", "<->"]),
    (0, [" ", "<(^_^)>", "<(^o^)>"]),
    (0, ["-", "-<==>-", "-<++>-"]),
    (1, [" ", "^[o_o]^", "*[-_-]*"]),
    (1, [" ", "(*' v')", "('v '*)"]),
    (1, [" ", "~~(ToT)", "(ToT)~~"]),
    (1, [" ", "(๑´ڡ`๑)", "(๑´ڡ`๑)"]),
    (1, [" ", "( `(00)`)", "(`(00)` )"]),
    (1, [" ", "'^( )^'", "'^( )^'"]),
    (1, [" ", "(@.@)", "(-.-)"]),
    (1, [" ", "(*^_^*)", "(*^o^*)"]),
    (1, [" ", "(^_^)/~", "(^o^)/~"]),
    (2, [" ", "><('>", "<')><"]),
    (2, [" ", ">----<>", "<>----<"]),
    (2, ["_", "^^ ^", "^ ^^"]),
    (2, [" ", "><====>", "<====><"]),
    (2, ["_", "_o_o_o_", "o_o_o__"])
]


class animate:
    """
    命令行动画类
    
    用于在命令行中显示进度条和动画效果
    """

    def __init__(self,
                 html_mode: bool = False,
                 len1: int = 25,
                 len2: int = 12):
        """
        初始化动画
        
        Args:
            len1: 进度条长度
            len2: 辅助动画长度
        """
        # 随机选择动画类型
        ty = random.randint(0, len(ANIMATE_TYPES) - 1)

        self.html_mode = html_mode
        if self.html_mode:
            self.esc = lambda s: html.escape(s, quote=False).replace(
                ' ', '&nbsp;')
        else:
            self.esc = lambda s: s

        # 进度条参数
        self.len1 = len1

        # 辅助动画参数
        self.type, self.s = ANIMATE_TYPES[ty]
        self.len2 = len2

        # 重置状态
        self.reset()

    def reset(self):
        """重置动画状态"""
        self.zipstartT = time.perf_counter()

        # 进度条参数
        self.loca = 0
        self.dire1 = 1

        # 辅助动画参数
        self.i = 0
        self.trig = random.randint(len(self.s) + 4, self.len2)

        if self.type == 0:
            self.dire2 = [1]
            self.buf = [["", ""]]
        elif self.type == 1:
            self.dire2 = [1]
            self.buf = [[self.s[1], ""]]
        elif self.type == 2:
            self.dire2 = [1, -1]
            self.buf = [[self.s[1], ""], ["", ""]]

        self.bb = len(self.dire2) * [self.s[0] * self.len2]

    def _advance(self, prog: int):
        """推进箭头位置 (next1 / next1_html 共用, 保证两种模式状态一致)"""
        if self.loca + self.dire1 >= self.len1 or self.loca + self.dire1 < prog:
            self.dire1 *= -1
        else:
            self.loca += self.dire1

    def next1(self, progress: int, fill_color: Optional[str] = None) -> str:
        """
        生成进度条 (纯文本, 用于 CLI 模式)
        
        Args:
            progress: 进度百分比 (-1表示无进度)
            fill_color: 填充色; 为 None 时使用当前主题强调色
        Returns:
            str: 进度条字符串
        """
        if progress == -1:
            return ""

        prog = int(progress / 100 * self.len1)

        if not self.html_mode:
            a = '█' * prog + " " * (self.len1 - prog)
            a = a[0:self.loca] + "-><"[self.dire1] + a[self.loca + 1:]
            self._advance(prog)
            return a

        # HTML 模式下生成HTML 实心色条, 用于 GUI 模式, 不依赖字体
        fill_color = fill_color or runtime_accent()
        arrow = "-><"[self.dire1]

        cells = ['F' if i < prog else ' ' for i in range(self.len1)]
        cells[self.loca] = 'A'
        self._advance(prog)
        out = []
        i = 0
        while i < self.len1:
            if cells[i] == 'F':
                j = i
                while j < self.len1 and cells[j] == 'F':
                    j += 1
                out.append(f'<span style="background-color:{fill_color};">' +
                           '&nbsp;' * (j - i) + '</span>')
                i = j
            elif cells[i] == 'A':
                out.append(html.escape(arrow))
                i += 1
            else:
                out.append('&nbsp;')
                i += 1

        return "".join(out)

    def _judge(self):
        """判断动画状态"""
        if self.type == 0:
            if self.i % self.trig == 0:
                self.buf[0][0] = self.s[1] if random.randint(
                    0, 1) == 0 else self.s[2]
                self.i = 0
                self.trig = random.randint(
                    max(len(self.s[1]), len(self.s[2])) + 4, self.len2)

        elif self.type == 1:
            if self.i >= self.len2 and (self.i - self.len2) % (
                    self.len2 - len(self.s[1])) == 0:
                if self.dire2[0] == 1:
                    self.bb = [
                        self.s[0] * (self.len2 - len(self.s[2])) + self.s[2]
                    ]
                else:
                    self.bb = [
                        self.s[1] + self.s[0] * (self.len2 - len(self.s[1]))
                    ]
                self.dire2[0] *= -1

        elif self.type == 2:
            if (self.i - self.len2) % (2 * self.len2) == 0:
                self.buf[1][1] = self.s[2]
            elif (self.i - self.len2) % (2 * self.len2) == self.len2:
                self.buf[0][0] = self.s[1]

    def next2(self, fill_color: Optional[str] = None) -> str:
        """
        生成辅助动画
        
        Args:
            fill_color: 基础主题色; 为 None 时使用当前主题强调色

        Returns:
            str: 动画字符串
        """
        self._judge()

        b = self.s[0] * self.len2

        for j, d in enumerate(self.dire2):
            if d == 1:
                self.bb[j] = (self.s[0] if self.buf[j][0] == "" else
                              self.buf[j][0][-1]) + self.bb[j][0:-1]
                self.buf[j][0] = self.buf[j][0][:-1]
            elif d == -1:
                self.bb[j] = self.bb[j][1:] + (self.s[0] if self.buf[j][1]
                                               == "" else self.buf[j][1][0])
                self.buf[j][1] = self.buf[j][1][1:]

            for k in range(self.len2):
                b = b[0:k] + (self.bb[j][k] if self.bb[j][k] != self.s[0] else
                              b[k]) + b[k + 1:]

        self.i += 1

        if not self.html_mode:
            return b

        # 等宽字体保证动画字符更换时, HTML 文本宽度保持稳定。
        fill_color = _lighten(fill_color or runtime_accent())
        text = "".join(" " if ch == self.s[0] else ch for ch in b)
        text = html.escape(text).replace(" ", "&nbsp;")
        return (f'<span style="font-family:\'Courier New\';'
                f'color:{fill_color};">{text}</span>')

    def timetake(self) -> str:
        """
        获取运行时间
        
        Returns:
            str: 格式化时间字符串
        """
        timing = time.perf_counter() - self.zipstartT
        ret = f"<{int(timing//3600):02d}:{int(timing%3600//60):02d}:{int(timing%60):02d}>"
        return self.esc(ret)

    def mergeBar_next(self,
                      progress: int,
                      link_str: str = "|",
                      fill_color: Optional[str] = None) -> str:
        """
            生成进度条合并进度条

            Args:
                progress: 进度百分比 (-1表示无进度)
                fill_color: 填充色; 为 None 时使用当前主题强调色

            Returns:
                str: 进度条字符串
            """

        if progress is not None:
            if self.html_mode:
                mid = [self.next1(progress, fill_color),
                       self.next2(fill_color)]
            else:
                mid = [self.next1(progress), self.next2()]
        else:
            if self.html_mode:
                mid = [self.next2(fill_color)]
            else:
                mid = [self.next2()]

        return link_str.join(["", *mid, ""])
