# 从选定小样到项目实现

在 `DESIGN.md` 写明代表场景、用户动作、需要立即反馈的状态以及选中方向的理由。记录布局和组件共识，并注明键盘、无障碍字号、错误与空态怎样处理。实现过程中始终对照同一组真实内容。

## 单版 App 预览

单方向 App 的离线 HTML 用 `tools/compare.py ideas.json app-preview.html` 打包。清单中的 `ideas` 只放一个完整 App，在同级加 `"screens": [{"id":"home","name":"首页"},{"id":"detail","name":"详情"},{"id":"editor","name":"编辑"}]`。每个实际界面填一个按钮名，默认方向和主流程由同一份 App HTML 提供。

- App 监听窗口事件 `halfcharge:preview-screen`，用 `event.detail` 中的界面 ID 调用自己的导航。需要相关记录时使用已选记录或可操作的示例数据，沿用 App 自己的编辑与取消逻辑。
- 首次渲染和每次导航完成后，App 发出 `window.dispatchEvent(new CustomEvent('halfcharge:screen-change', {detail: screenId}))`。外层收到首个有效界面 ID 后启用按钮，随后用它同步所选状态。
- 外层显示 HalfCharge UI、项目名、手机 390px、桌面宽屏和具名界面按钮。界面与视口切换都使用同一个 App 实例。三版选型继续用原有多候选清单。

## 完整跨端 Design Tokens

在项目里建立 `tokens.json`，必填 `light` 颜色；**`dark` 为可选项**，仅当用户明确选用深色模式时成对补充；可按需补充 `spacing`、`radius`、`typography`、`motion`。

### 颜色角色

必填 `light`（启用深色模式时 `dark` 必须声明完全一致的 `#RRGGBB` 角色集合）：

| 角色 | 必填 | 用途 |
| --- | --- | --- |
| `background` / `foreground` | 是 | 页面背景 / 正文（强制 >= 4.5:1） |
| `surface` / `surfaceText` | 是 | 容器背景 / 容器正文（强制 >= 4.5:1） |
| `accent` / `accentText` | 是 | 主操作背景 / 主操作文字（强制 >= 4.5:1） |
| `muted` / `mutedText` | 可选 | 次级底色 / 弱化辅助文字（配对出现时强制 >= 4.5:1） |
| `border` | 可选 | 分割线与细边框 |
| `danger` / `dangerText` | 可选 | 危险/错误操作底色与文字（配对出现时强制 >= 4.5:1） |
| `success` / `warning` | 可选 | 成功与提醒语义色 |

### 尺寸、排版与动效（可选）

- `spacing`：如 `xs`、`sm`、`md`、`lg`、`xl`（整数 px）
- `radius`：如 `sm`、`md`、`lg`、`pill`（整数 px）
- `typography`：`fontSans`、`fontMono` 与 `scale`（每项包含 `size`、`lineHeight`、`weight`）
- `motion`：如 `fast`、`normal`、`slow`（整数 ms）

### 生成跨端产物

```sh
python3 tools/colors.py <tokens.json> <输出目录> [--android-package com.example.design]
```

校验全部对比度通过后，工具会输出四份可直接接入项目的产物：

- **Web (`halfcharge.css`)**：提供 `--hc-*` CSS 变量（若包含 `dark` 主题，自动随系统切换并支持 `data-theme="light"` / `"dark"`）。
- **Web / React / Expo (`halfcharge-tokens.ts`)**：强类型 TypeScript 常量对象，便于在 React、Expo 或 Tailwind 配置里直接引用。
- **SwiftUI (`HalfChargeColors.swift`)**：提供 `HalfChargeColors`（含 `dark` 时自动随系统明暗自适应）及 `HalfChargeTokens`（`Spacing` / `Radius` / `Typography` / `Motion`）。
- **Jetpack Compose (`HalfChargeColors.kt`)**：提供 `HalfChargeColors.light`（含 `dark` 时同步输出 `HalfChargeColors.dark`）及 `HalfChargeTokens`（`Dp` / `TextStyle` / `Motion`）。

## 自动截图与原生核对

1. **Web / H5 自动多视口截图**：
   ```sh
   python3 tools/capture.py <页面URL或本地HTML> <输出目录> [--themes light,dark] [--full-page]
   ```
   只需 Python 3 与本机 Chrome / Chromium / Edge，即可一次性生成桌面（1440×900）与手机（390×844）的 `@2x` 截图和 `gallery.html` 总览页（启用深色模式时加 `--themes light,dark` 同步输出明暗 4 张图），对照 [界面评审清单](review.md) 检查溢出、对比度与层次。
2. **原生端核对**：以实际业务状态（例如「一盏茶」的空闲、冲泡中、完成三态）为准，完整走通交互、切后台恢复、系统大字号、iOS 安全区和 Android 返回键行为；Android 连真机验收。
