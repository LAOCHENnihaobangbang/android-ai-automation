# v1.0.0 发布检查清单 (RELEASE_CHECKLIST.md)

## 代码质量

- [x] 所有测试通过（96 passed, 2 skipped）
- [x] 无已知崩溃 Bug
- [x] 错误码完整（10 大类）
- [x] CLI 工具可运行（validate_task.py / run_stage.py / run_pipeline.py）

## 示例任务验证

- [x] task_24 可完整跑通
- [x] 三个预览视频存在（preview_30s/60s/90s.mp4）
- [x] 三个剪映工程计划存在（jianying_project_plan_30s/60s/90s.json）
- [x] 三个达芬奇工程计划存在（davinci_project_plan_30s/60s/90s.json）
- [x] 医疗 warning 不丢（CAND_009 三个版本全部保留）
- [x] block_id 全链路可追溯
- [x] 30s TTS 1.2x speed 验证通过

## 文档完整性

- [x] README.md — 项目简介、能力、工作流、快速开始
- [x] TASK_STRUCTURE.md — 87+ 文件目录结构
- [x] ERROR_CODES.md — 10 大类错误码 + 说明
- [x] VERSION_HISTORY.md — v0.1 到 v1.0 完整路线
- [x] EXAMPLE_TASK_24.md — 完整示例任务说明
- [x] RELEASE_CHECKLIST.md — 本文件

## 验收报告

- [x] v0.6.1_acceptance_report.md
- [x] v0.6.2_acceptance_report.md
- [x] v0.6.3_acceptance_report.md
- [x] v0.7.1_acceptance_report.md
- [x] v0.8.0_acceptance_report.md
- [x] v0.8.1_acceptance_report.md
- [x] v0.9.0_acceptance_report.md
- [x] v0.9.1_acceptance_report.md
- [x] v1.0.0_acceptance_report.md

## 回归测试

- [x] test_task_structure — task_24 必需文件
- [x] test_medical_warning_preserved — CAND_009 保留
- [x] test_preview_outputs_exist — 三个预览
- [x] test_project_plan_schema — 四轨完整
- [x] test_block_id_traceability — 全链路可追溯
- [x] test_error_codes — 错误码完整
- [x] test_cli — CLI 可运行

## 打包交付

- [x] ai_video_pipeline_v1.0.0.zip 已生成

## 已知限制

1. **L3 直链 403**：douyinvod CDN IP 限制
2. **TTS 为占位**：无真实语音合成
3. **60s extractive 不可达**：医疗合规硬下限 83s
4. **剪映工程为 JSON**：非 .jianying 原生格式，需手动导入

## 封版签核

```
v1.0.0 首个稳定版本
封版日期: 2026-06-13
状态: ✅ 通过
```
