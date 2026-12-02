---
name: halfcharge-ui
description: 独立、轻量的跨端界面设计与工程落地 Skill。为新 App 或 Web 产品产出三版可离线操作的并排小样，定稿后沉淀 DESIGN.md 与完整跨端 Design Tokens（Web/TS/SwiftUI/Jetpack Compose），并内置存量项目分阶段改版、六维界面评审与多视口自动截图验收。
---

# HalfCharge UI · 半格电 UI

HalfCharge UI 面向需要真实可交互交付的 App、Web、后台与组件界面任务。核心原则：**不空谈视觉概念，先把同一个真实任务做出来，亲自用过、截过图、验过灰度骨架与对比度再定稿。**

工具链仅依赖 Python 3 标准库（自动截图调用本机 Chrome / Chromium / Edge，无需安装第三方依赖）。**深色模式由用户选用。** 用户未选择时，直接交付浅色，不生成深色候选、主题切换、深色 Tokens 或 `@media (prefers-color-scheme: dark)`。维护已有产品时，按改动范围保留已启用主题。

## 一、新产品探索（三版可操作并排小样）

动手前先读 [品牌视觉基因](guides/brand.md) 与 [质感与审美底线](guides/craft.md)，先判断当前题材属于**「精密器物/效率类」**还是**「人文纸本/生活内容类」**，守住「30% 视觉重锚 + 品类温度适配 + 三版骨架互斥 + 真实数值直达」四大铁律。

1. **提炼真实任务与防「凑按钮」设计**：
   - 从需求提炼**核心任务闭环**、**贴近日常的真实内容**，以及**会改变后续操作的状态**；
   - 先做交互减法：若推进核心数据（如更新阅读页码、记一笔支出）本身即代表今日已完成记录，**直接将其与打卡状态合一**，严禁机械拆出语义重叠的“推进 + 打卡”双按钮；凡涉及页码、金额、时长等连续数值，必须设计**滑尺或点击直输任意目标值 + 快捷步进**，严禁只给 `+1` 或死板的 `+10` 逼用户连点。
2. **阶段 A · 先锁互斥架构，再独立精做三版首屏（防同构换皮与注意力摊薄）**：
   - 按 [品牌视觉基因](guides/brand.md#二三版探索的三大招牌演绎骨架与主控件必须互斥) 规划三版：**01 精密主控版（Flagship）**、**02 画廊器物版（Gallery）**、**03 杂志编辑版（Editorial）**。**三版必须在顶栏形态、首屏第一主角、高频操作控件与内容组织上彻底拉开**（严禁三版共用“Logo+日期顶栏 → 统计大卡 → 四行列表 → 底栏双按钮”同一张线框图，也严禁为了塞图表砍掉书摘/手记等另一半核心价值）。
   - 宿主支持子 Agent 时，拆成 **3 个独立子 Agent** 各自精做 1 版；不支持时逐版做完一版再开下一版。严禁在单次生成里仓促塞完三套代码导致每版退化为 70 分线框。
3. **首屏截图、自动体检与灰度盲审**：编写 `ideas.json`（含 `title`、`viewport` 与 `ideas` 数组，每项含 `id`、`name`、`approach`、`file`、`moment`，阶段 B 补 `previewAction`），运行：
   ```sh
   python3 tools/capture.py <ideas.json> <shots目录> --viewports mobile   # Web 产品改为 desktop
   ```
   输出单屏图、彩色总览 `sheet.png`、灰度构图 `sheet-gray.png` 及布局体检（横向溢出、底部空洞、**腰部断层空洞**、**吸底栏截字**、破图等）。按 [新产品候选首屏验收](guides/review.md#新产品候选首屏验收) 检查：自动体检告警必须清零；灰度图下若两版骨架雷同、品类失温（如读书 App 做成蓝紫计步器）或存在毛坯破绽，立即定向重修。
4. **阶段 B · 接入完整交互并抽检二级页**：在各版独立 HTML 中补齐「任意数值推进/直输 -> 二级详情/全局内容浏览 -> 非填表快记 -> 即时反馈与撤销（Undo）」，**详情与快记页必须延续本方向的排印、色彩与去方框语言**。填好 `previewAction` 后重跑 `capture.py` 复核 `sheet-detail.png`（确保吸底栏零遮挡截字），最后运行：
   ```sh
   python3 tools/compare.py <ideas.json> <compare.html>
   ```
   交付顶边齐平、去套娃的离线交互对比页（支持跨刷新保存操作与一键「复制选择」定稿）。
5. **验收最终单文件**：最后一次 CSS 修改后重新打包，直接用浏览器打开最终 HTML，按 [最终离线对比页验收](guides/review.md#最终离线对比页验收) 逐版验证排版、滚动、底部主操作，以及并排预览、放大、返回和刷新之间的数据连续性，再交付。

## 二、定稿与完整跨端 Design Tokens

1. 以用户确认的编号或导出的选择记录为准，在项目中沉淀 `DESIGN.md`（记录代表场景、信息层级、核心状态、布局共识、无障碍与异常处理）。
2. 建立 `tokens.json`（必填 `light`，`dark` 仅在用户选择支持深色模式时成对补充；可按需配置 `spacing`、`radius`、`typography`、`motion`），按 [实现指南](guides/implementation.md) 运行：
   ```sh
   python3 tools/colors.py <tokens.json> <输出目录> [--android-package com.example.design]
   ```
   自动校验全部文字/背景配对 >= `4.5:1`（WCAG AA）并输出 `halfcharge.css`、`halfcharge-tokens.ts`、`HalfChargeColors.swift` 与 `HalfChargeColors.kt`。
3. 以项目现有框架、路由与导航为准落地实现，不强行替换原有技术栈。

## 三、存量项目改版

遇到已有产品的界面重构、体验打磨或局部修补时，先阅读 [存量改版指南](guides/redesign.md)：
- 局部修补沿用现有规范直接修改并用截图核对；
- 涉及结构重构时，用 `tools/compare.py` 做「现状基线 vs 改版候选」同路径并排对比，拍板后按「语义底座 -> 核心任务页 -> 公共组件 -> 清理旧样式」分阶段替换。

## 四、界面评审与自动多视口截图验收

交付前或评审现有页面时，按 [界面评审清单](guides/review.md) 与 [质感与审美底线](guides/craft.md) 执行检查，并运行自动截图工具做实测验收：
```sh
python3 tools/capture.py <页面URL或本地HTML> <输出目录> [--themes light,dark] [--full-page]
python3 tools/capture.py <ideas.json> <输出目录> [--viewports mobile|desktop]
```
结合实测截图与体检报告，按 `P0 阻断 / P1 体验损伤 / P2 打磨建议` 给出具体位置和可执行改法。
