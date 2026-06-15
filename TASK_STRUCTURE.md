# 任务目录结构 (TASK_STRUCTURE.md)

标准任务目录位于 `data/content_tasks/content_task_<N>/`，包含以下文件：

## 必需输入

```
video.mp4                       # 原始视频文件
understanding_report.md         # DeepSeek 生成的 V3.2 标准报告
vision_facts.json               # MiMo 视觉模型提取的事实 JSON
```

## 理解层产物

```
raw_mimo_response.txt           # MiMo 原始 API 响应
raw_report_response.txt         # DeepSeek 原始 API 响应
task_meta.json                  # 任务元数据（fallback_chain、quality）
```

## 解构层产物 (v0.5)

```
video_duration.json             # ffprobe 精确时长（毫秒级）
corrected_srt.json              # 修正后的 SRT（47 条，含 warning）
sentence_timeline.json          # 句子级时间码（45 句）
full_coverage_events.json       # 0→417s 连续事件覆盖（16 个事件）
segment_map.json                # SEG ↔ SRT ↔ EVT 对齐映射
cut_candidates.json             # 候选剪辑片段（16 个候选）
```

## 决策层产物 (v0.6)

```
decision_report_60s.json        # 60s 版剪辑决策
decision_report_90s.json        # 90s 版剪辑决策
decision_report_180s.json       # 180s 版剪辑决策
smart_cut_plan_60s.json         # 60s FFmpeg 可执行计划
smart_cut_plan_90s.json         # 90s FFmpeg 可执行计划
smart_cut_plan_180s.json        # 180s FFmpeg 可执行计划
smart_edit_timeline_60s.json    # 60s 新时间线映射
smart_edit_timeline_90s.json    # 90s 新时间线映射
smart_edit_timeline_180s.json   # 180s 新时间线映射
duration_feasibility_report.json # 时长可行性报告（合规硬下限）
```

## 重构层产物 (v0.7)

```
rewrite_script_30s.md           # 30s 语义重构脚本（124 字）
rewrite_script_60s.md           # 60s 语义重构脚本（191 字）
rewrite_script_90s.md           # 90s 语义重构脚本（266 字）
semantic_rewrite_report_30s.json # 30s 重构报告
semantic_rewrite_report_60s.json
semantic_rewrite_report_90s.json
compliance_check_30s.json       # 30s 医疗合规校验
compliance_check_60s.json
compliance_check_90s.json
rewrite_validation_report.json  # 汇总验证报告
source_mapping_30s.json         # 每句→原视频追溯
source_mapping_60s.json
source_mapping_90s.json
rewrite_quality_report_30s.json # 质量验收报告
rewrite_quality_report_60s.json
rewrite_quality_report_90s.json
```

## 包装层产物 (v0.8)

```
subtitle_blocks_30s.json        # 字幕块（8 块，≤24 字）
subtitle_blocks_60s.json        # 字幕块（12 块）
subtitle_blocks_90s.json        # 字幕块（17 块）
visual_plan_30s.json            # 视觉匹配计划
visual_plan_60s.json
visual_plan_90s.json
highlight_plan_30s.json         # 高亮词计划（16 个）
highlight_plan_60s.json         # 高亮词计划（18 个）
highlight_plan_90s.json         # 高亮词计划（19 个）
voiceover_plan_30s.json         # TTS 旁白计划
voiceover_plan_60s.json
voiceover_plan_90s.json
final_packaging_plan_30s.json   # 总装包装计划
final_packaging_plan_60s.json
final_packaging_plan_90s.json
packaging_quality_report_30s.json
packaging_quality_report_60s.json
packaging_quality_report_90s.json
```

## 工程层产物 (v0.9)

```
preview_30s.mp4                 # FFmpeg drawtext 预览（31.1s）
preview_60s.mp4                 # FFmpeg drawtext 预览（55.9s）
preview_90s.mp4                 # FFmpeg drawtext 预览（78.5s）
jianying_project_plan_30s.json  # 剪映 V1/A1/S1/TC1 四轨
jianying_project_plan_60s.json
jianying_project_plan_90s.json
davinci_project_plan_30s.json   # 达芬奇 Fusion 工程
davinci_project_plan_60s.json
davinci_project_plan_90s.json
tts_placeholder_30s.mp3         # TTS 占位音频
tts_placeholder_60s.mp3
tts_placeholder_90s.mp3
preview_quality_report_30s.json # 预览质量报告
preview_quality_report_60s.json
preview_quality_report_90s.json
project_plan_validation_30s.json
project_plan_validation_60s.json
project_plan_validation_90s.json
```

## 执行层产物

```
clips/CUT_001.mp4 ... CUT_016.mp4  # FFmpeg 剪辑片段
concat_list.txt                     # 拼接列表
final_cut.mp4                       # 拼接最终版
duration_report.json                # 时长校验报告
ffmpeg_plan.json                    # FFmpeg 执行计划
```

## 验收报告

```
v0.6.1_acceptance_report.md
v0.6.2_acceptance_report.md
v0.6.3_acceptance_report.md
v0.7.1_acceptance_report.md
v0.8.0_acceptance_report.md
v0.8.1_acceptance_report.md
v0.9.0_acceptance_report.md
v0.9.1_acceptance_report.md
v1.0.0_acceptance_report.md
```

## 文件数量统计

| 层 | 必需输入 | 理解层 | 解构层 | 决策层 | 重构层 | 包装层 | 工程层 | 执行层 | 验收 |
|---|---------|--------|--------|--------|--------|--------|--------|--------|------|
| 文件数 | 3 | 3 | 6 | 13 | 15 | 15 | 18 | 5 | 9 |

**总计**: 87+ 个标准化的结构化产物文件。
