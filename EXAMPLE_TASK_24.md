# 示例任务 — content_task_24

## 概览

| 属性 | 值 |
|------|-----|
| 原视频 | 417.356s (~7min)，1080×1920，30fps |
| 来源 | 抖音分享链接 → DouyinResolver |
| 作者 | @中医副主任杨哲 |
| 主题 | "气色差，记住就调心" — 中医科普 |
| 模式 | semantic_rewrite（语义重构） |

## 流水线路径

```
抖音链接 → download → MiMo 视觉提取 (vision_facts.json)
  → DeepSeek 报告 (understanding_report.md)
  → 剪辑解构 (duration/SRT/sentences/events/candidates)
  → 决策引擎 (60s/90s/180s/83s compliant_min)
  → 语义重构 (30s/60s/90s 脚本)
  → 包装 (字幕/视觉/高亮/旁白)
  → 工程生成 (预览/剪映/达芬奇)
```

## 医疗合规

该视频涉及中医方剂建议（四物汤），系统自动：

1. MiMo 提取时识别为 medical_advice 类内容
2. 决策引擎保留 CAND_009（"四物汤不能治所有气色问题，需辨证，不适合所有人，不能替代医生诊疗"）
3. 语义重构 30s/60s/90s 脚本全部包含："需辨证使用，不适合所有人，不能替代医生诊疗"
4. 包装层 warning 字幕独立成块，红色高亮
5. 合规硬下限：保留完整 warning + hook + ending = 最低 83s

## 60s 版本 — target_infeasible

```
requested_target: 60s
minimum_compliant_duration: 83s
status: target_infeasible_under_compliance
原因: hook(12s) + ending(22s) + 四物汤warning(25s) + solution(24s) ≥ 83s
```

## 30s 版本 — semantic_rewrite（124 字）

```
我们调节颜面气色，核心是调心。第一调心主血脉，解决血虚、血瘀问题；
第二调心主藏神，管理情志。这两点做好，脸色自然好。
比如血虚血瘀导致的脸色差，可参考四物汤思路养血调血，但需注意：
四物汤不能治所有气色问题，需辨证使用，不适合所有人，不能替代医生诊疗。
```

字幕：8 块 ≤24 字 / warning：3 块独立红色 / TTS：1.2x speed → 31.1s 预览

## 60s 版本 — semantic_rewrite（191 字）

含自我介绍、亚健康人群定位、血虚/血瘀解释、四物汤 + 限制条件。

字幕：12 块 / warning：2 块 / 预览：55.9s

## 90s 版本 — semantic_rewrite（266 字）

更完整逻辑展开，含五脏六腑、气血运行解释。

字幕：17 块 / warning：2 块 / 预览：78.5s

## 83s 版本 — compliant_min extractive

仅规则引擎选段，无 LLM 重写。保留所有必需角色。

## 预览视频

| 版本 | 文件 | 大小 | 时长 |
|------|------|------|------|
| 30s | preview_30s.mp4 | 4.0MB | 31.1s |
| 60s | preview_60s.mp4 | 6.6MB | 55.9s |
| 90s | preview_90s.mp4 | 8.9MB | 78.5s |

## 工程计划

| 版本 | 剪映 | 达芬奇 |
|------|------|--------|
| 30s | V1/A1/S1/TC1 四轨 | Fusion 字幕 + 红色调色 |
| 60s | V1/A1/S1/TC1 四轨 | Fusion 字幕 + 红色调色 |
| 90s | V1/A1/S1/TC1 四轨 | Fusion 字幕 + 红色调色 |

## 完整产物统计

总计 87+ 个结构化文件，覆盖从原视频到可交付工程的全部中间状态。
