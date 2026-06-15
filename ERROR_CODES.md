# 错误码参考 (ERROR_CODES.md)

所有模块抛出或返回的错误码统一使用以下枚举。

## 输入错误 (INPUT_*)

| 错误码 | 说明 | 触发条件 |
|--------|------|---------|
| `INPUT_MISSING_VIDEO` | 未找到 video.mp4 | 任务目录下无视频文件 |
| `INPUT_MISSING_REPORT` | 未找到 understanding_report.md | 内容理解阶段未完成 |
| `INPUT_MISSING_VISION_FACTS` | 未找到 vision_facts.json | MiMo 视觉提取未完成 |
| `INPUT_MISSING_SRT` | 未找到 corrected_srt.json | SRT 修正未完成 |
| `INPUT_MISSING_PACKAGING_PLAN` | 未找到 final_packaging_plan | 包装层未运行 |

## 时长/时序错误 (SRT/DURATION_*)

| 错误码 | 说明 | 触发条件 |
|--------|------|---------|
| `SRT_DURATION_OVERFLOW` | SRT 条目超出视频边界 | SRT 结束时间 > 视频总长 |
| `SEG_GAP_DETECTED` | 事件覆盖存在间隙 | 两个相邻 EVT/SEG 之间有时间空档 |
| `DURATION_MISMATCH` | ffprobe 时长与计划不一致 | 剪辑产物时长 ≠ 预期 |
| `PREVIEW_DURATION_MISMATCH` | 预览视频时长偏离旁白计划 >7s | FFmpeg 渲染异常或计划错误 |
| `FFMPEG_EXECUTION_FAILED` | FFmpeg 返回非零退出码 | 命令执行失败、文件不存在、参数错误 |

## 合规错误 (MEDICAL/COMPLIANCE_*)

| 错误码 | 说明 | 触发条件 |
|--------|------|---------|
| `MEDICAL_WARNING_MISSING` | 保留方剂/治疗但缺少 warning | CAND_009 被错误删除 |
| `TARGET_INFEASIBLE_UNDER_COMPLIANCE` | 目标时长在合规约束下不可达 | 请求 60s 但合规下限 ≥72s |
| `MEDICAL_ADVICE_WITHOUT_DISCLAIMER` | 语义重写含医疗建议无免责声明 | 重写脚本提到四物汤/方剂但无"需辨证/不替代" |

## 工程错误 (PROJECT/TRACK/BLOCK_*)

| 错误码 | 说明 | 触发条件 |
|--------|------|---------|
| `PROJECT_SCHEMA_INVALID` | 工程计划缺少必需字段 | final_packaging_plan 或 jianying_project_plan schema 不完整 |
| `BLOCK_ID_TRACE_BROKEN` | block_id 在字幕/视觉/音频轨之间不可追溯 | packaging_plan 的 block_id 无法映射到 S1/V1/TC1 |
| `TRACK_STRUCTURE_INCOMPLETE` | 工程计划缺少必需轨道 | 剪映计划缺失 V1/A1/S1/TC1 中任一条 |

## 流水线错误 (PIPELINE_*)

| 错误码 | 说明 | 触发条件 |
|--------|------|---------|
| `PIPELINE_STAGE_FAILED` | 流水线阶段返回失敗 | run_pipeline 中某个 stage 抛出异常 |
| `PIPELINE_TIMEOUT` | 流水线阶段超时 | 单阶段运行超过时限 |

## 质量错误 (QUALITY_*)

| 错误码 | 说明 | 触发条件 |
|--------|------|---------|
| `QUALITY_SCORE_BELOW_THRESHOLD` | 质量分低于最低阈值 | overall_score < 0.6 |
| `FACTUAL_CONSISTENCY_FAILED` | 语义重写包含原视频不存在的内容 | 事实一致性校验失败 |
| `SUBTITLE_OVERFLOW` | 字幕块超过 24 字限制 | subtitle_packager 产出的块超过 MAX_CHARS_PER_LINE |

## 使用示例

```python
from app.core.editing.error_codes import ErrorCode, ERROR_DESCRIPTIONS

if not video_path.exists():
    return {
        "status": "error",
        "code": ErrorCode.INPUT_MISSING_VIDEO.value,
        "description": ERROR_DESCRIPTIONS[ErrorCode.INPUT_MISSING_VIDEO],
    }
```
