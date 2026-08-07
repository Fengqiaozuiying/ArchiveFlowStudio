# src/utils/animate.py
"""
动画工具 - 命令行进度动画
"""

import time
import random
from typing import List, Tuple

# 动画类型定义
ANIMATE_TYPES = [
    # (type, [base_char, char1, char2])
    (0, [" ", "><('>", "><>"]),
    (0, [".", ".!|.|!.", ".!|.|!."]),
    (0, ["_", "_.--._", "_.-*-._"]),
    (0, ["-", "\\(^o^)/", "/(-.-)\\"]),
    (0, ["/", "2", "B"]),
    (0, ["-", ">o<", "<->"]),
    (1, [" ", "^[o_o]^", "*[-_-]*"]),
    (1, [" ", "(*' v')", "('v '*)"]),
    (1, [" ", "~~(ToT)", "(ToT)~~"]),
    (1, [" ", "(๑´ڡ`๑)", "(๑´ڡ`๑)"]),
    (1, [" ", "( `(00)`)", "(`(00)` )"]),
    (1, [" ", "'^( )^'", "'^( )^'"]),
    (1, [" ", "(@.@)", "(-.-)"]),
    (2, [" ", "><('>", "<')><"]),
    (2, [" ", ">----<>", "<>----<"]),
    (2, ["_", "^^ ^", "^ ^^"])
]


class animate:
    """
    命令行动画类
    
    用于在命令行中显示进度条和动画效果
    """

    def __init__(self, len1: int = 25, len2: int = 12):
        """
        初始化动画
        
        Args:
            len1: 进度条长度
            len2: 辅助动画长度
        """
        # 随机选择动画类型
        ty = random.randint(0, len(ANIMATE_TYPES) - 1)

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

    def next1(self, progress: int) -> str:
        """
        生成进度条
        
        Args:
            progress: 进度百分比 (-1表示无进度)
            
        Returns:
            str: 进度条字符串
        """
        if progress == -1:
            return ""

        prog = int(progress / 100 * self.len1)
        a = '█' * prog + " " * (self.len1 - prog)
        a = a[0:self.loca] + "-><"[self.dire1] + a[self.loca + 1:]

        if self.loca + self.dire1 >= self.len1 or self.loca + self.dire1 < prog:
            self.dire1 *= -1
        else:
            self.loca += self.dire1

        return "|" + a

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

    def next2(self) -> str:
        """
        生成辅助动画
        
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
        return "|" + b

    def timetake(self) -> str:
        """
        获取运行时间
        
        Returns:
            str: 格式化时间字符串
        """
        timing = time.perf_counter() - self.zipstartT
        return f"<{int(timing//3600):02d}:{int(timing%3600//60):02d}:{int(timing%60):02d}>"
