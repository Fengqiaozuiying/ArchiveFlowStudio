# UI 主题与样式架构

本文件说明界面颜色/样式的唯一来源与扩展方式，避免再次出现"同一个颜色在
QSS、各控件 `if is_dark` 分支、Python 取色三处各写一遍"的历史问题。

## 分层与职责

```text
src/utils/theme_palette.py     颜色令牌（唯一的十六进制色值表）+ 主题派生
        ▲                                    │
        │ palettes                           │ @token@ 解析
src/gui/styles/__init__.py     样式加载/解析入口（assets、apply_style）
        │                                    │
        ├── theme.qss                        ├── 控件级模板（apply_style）
        ▼                                    ▼
src/gui/theme.py               ThemeManager：应用调色板/全局 QSS/图标，广播信号
        ▼
   各控件：只关心布局与状态，颜色全部来自令牌
```

| 层 | 文件 | 能做什么 | 不能做什么 |
| --- | --- | --- | --- |
| 令牌层 | `src/utils/theme_palette.py` | 定义语义颜色、字体、间距；派生强调色主题 | 不写控件选择器 |
| 样式层 | `src/gui/styles/theme.qss` | 全局选择器；只写 `@token@` | 不写十六进制颜色 |
| 样式层 | `src/gui/styles/__init__.py` | 解析令牌、注入控件级 QSS、图标路径 | 不定义颜色值 |
| 应用层 | `src/gui/theme.py` | 何时应用（切主题、原生调色板、图标刷新） | 不定义颜色/尺寸 |

## 新增或修改颜色的唯一流程

1. 在 `theme_palette.py` 的 `_LIGHT_TOKENS` 与 `_DARK_TOKENS` **同时**加同名
   key（测试会校验两张表 key 集合一致）。
2. 在 `theme.qss` 中用 `@your_token@`；控件级样式同样写 `@your_token@`。
3. 不要在两个主题文件里各写一份样式 —— 现在只有 `theme.qss` 一份。

常见令牌分组：底/面（`window`/`base`/`surface`/`group_surface`/
`inset_surface`）、文字（`text`/`muted`/`disabled_text`）、边框、强调色
（`accent` 系列）、交互态（`hover`/`pressed`/`overlay_*`）、状态
（`status_*`，语义固定，不参与强调色派生）、单元格状态（`cell_*`）。

选中态必须成对使用 `selection` + `selection_text`（不要在控件里自己拼
`rgba(0,122,204,0.3)`）：浅色下是蓝底白字，强调色主题下由 accent 派生，
文字色由对比度自动选择。

## 写控件级样式

```python
from ..styles import apply_style
from ...utils.theme_palette import current_colors   # 需要直接取色时

apply_style(self, """
    QWidget#my_panel {
        background-color: @surface@;
        border: 1px solid @border@;
        border-radius: @panel_radius@;
    }
""")
```

`apply_style()` 会记录模板，并自动在 `theme_changed` 时重新解析，控件不必
再连接主题信号。模板里拼错的令牌在开发期会以 `ValueError` 抛出，运行期
降级为不解析并打印警告。控件被销毁后会自动断开监听，不会在切换主题时报
"Internal C++ object already deleted"。

需要手绘/原生 API 取色时用 `current_colors()["token"]`；不要再写
`palette_for(theme_manager.current_theme, ...)`（测试会拦截这种重复拼装）。

## 主题切换约定

- `ThemeManager.set_theme()` 的顺序：记录调色板 → 原生 `QPalette` → 图标
  加载器 → 全局 QSS → 广播 `theme_changed` → 递归刷新图标。
- 主题相关的非 QSS 资源（SVG 图标、pixmap 着色）在控件上实现
  `refresh_icon()`，由 `ThemeManager` 递归树统一调用；不要在控件里单独
  `connect(theme_changed)`。
- 例外：启动画面 `splash_screen.py` 是独立的品牌深色画面，不跟随运行主题。

## 不变量（由 tests/test_theme_palette.py 守护）

1. 浅色/深色令牌表 key 完全一致、值非空。
2. `theme.qss` 不含任何十六进制色值，解析后不残留 `@...@`。
3. `src/gui/styles` 下有且仅有 `theme.qss` 一份全局样式。
4. `src/gui` 内不允许再出现 `palette_for(theme_manager.current_theme, ...)`。

## 历史包袱（已移除）

- `light_theme.qss` / `dark_theme.qss` 双份样式 + 十六进制→令牌的角色替换表：
  同一色值在不同主题里承担不同角色时无法区分，改一个颜色要动两份文件。
- `theme.py` 里运行时重写标题栏内联样式、`_update_icons` 等与控件自带样式
  重复的逻辑。
- `TitleBar` / `NavColumn` / `SidebarItem` / `StatusBar` / `MessageDialog`
  中的 `is_dark if ... else ...` 颜色分支。
- 未被任何代码引用的 `IconButton` / `CollapsiblePanel` / `SettingsGroup`
  控件模块。
- `checkbox.py` 里与 `IconLoader` 重复的 SVG 解析/着色/缓存实现。
- `statistics_tab.py` 里深浅两份表格样式 + 字符串替换打补丁：
  现在是一份 `_TABLE_STYLE` 令牌模板。
- `task_group_item.py` / `task_list_item.py` 的 `_is_dark` 分支、手工
  `enterEvent`/`leaveEvent` 换色、右键菜单自带深色 QSS（改用全局 QSS）。

## 迁移状态（后续可继续）

各页面（`help_tab`、`overview_tab`、`statistics_tab` 的富文本、
`task_info_panel`、`task_view`、`sticky/*`）仍残留部分写死的十六进制颜色
和 `if is_dark` 分支。迁移方式与上面一致：抽成 `_XXX_QSS` 令牌模板 +
`apply_style`，文字色/HTML 颜色改用 `current_colors()["token"]`。
一次性全量迁移风险较大，建议按页面逐个走，改完跑
`tests/test_theme_palette.py` 与三种主题的离屏渲染对比。
