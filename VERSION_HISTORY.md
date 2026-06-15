# 版本历史 (VERSION_HISTORY.md)

## v1.0.0 — 稳定封版 (2026-06-13)

首个稳定可交付版本。包含 CLI 工具、回归测试、完整文档、ZIP 打包。

**新增**：README.md, TASK_STRUCTURE.md, ERROR_CODES.md, VERSION_HISTORY.md, EXAMPLE_TASK_24.md, RELEASE_CHECKLIST.md, CLI (run_pipeline.py, run_stage.py, validate_task.py), regression tests, ai_video_pipeline_v1.0.0.zip

---

## v0.9.1 — 真实工程与预览质量验收 (2026-06-13)

三个版本全部 5 层（preview/subtitle/audio/project_plan/editability）通过验证。block_id 全链路可追溯。30s TTS 1.2x speed 验证通过。

**新增**：production_quality_validator.py, preview_quality_report, project_plan_validation

---

## v0.9.0 — 剪映/达芬奇工程生成层 (2026-06-13)

FFmpeg drawtext 预览渲染成功。剪映 4 轨（V1/A1/S1/TC1）工程计划生成。达芬奇 Fusion 字幕 + 调色工程生成。TTS 占位音频生成。

**新增**：project_schema.py, ffmpeg_preview_renderer.py, jianying_project_builder.py, davinci_project_builder.py, asset_manager.py, tts_placeholder_generator.py

---

## v0.8.1 — 包装层质量验收 (2026-06-13)

5层（subtitle/voiceover/visual/highlight/schema）全面验收。60s/90s 全部通过，30s voiceover requires_adjustment（调速 1.2x 解决）。

**新增**：packaging_quality_validator.py, packaging_quality_report, acceptance_report

---

## v0.8.0 — 成片包装层 (2026-06-13)

字幕封装（≤24字）、视觉匹配（doctor_talking/text_card/blackboard）、高亮识别（调心/四物汤/需辨证模糊匹配）、TTS 旁白计划。

**新增**：packaging_schema.py, subtitle_packager.py, visual_matcher.py, highlight_engine.py, voiceover_plan.py, export_plan_generator.py

---

## v0.7.1 — 语义重构质量验收 (2026-06-13)

事实一致性、医疗合规、脚本质量三项目验收通过。source_mapping 实现每句→原视频追溯。30s/60s/90s 全部通过。

**新增**：rewrite_quality_validator.py, rewrite_quality_report, source_mapping, acceptance_report

---

## v0.7.0 — LLM 语义重构决策层 (2026-06-13)

三种输出模式：extractive / compliant_min / semantic_rewrite。DeepSeek 生成 30s/60s/90s 压缩脚本。医疗合规：保留"需辨证/不适合所有人/不能替代医生诊疗"。

**新增**：semantic_rewrite_schema.py, rewrite_prompt_builder.py, semantic_rewrite_engine.py, rewrite_validation.py

---

## v0.6.3 — 目标时长可行性判断 (2026-06-13)

feasible_duration_analyzer。60s 标记为 target_infeasible_under_compliance（合规下限 83s）。不再假装失败。

**新增**：feasible_duration_analyzer.py, duration_feasibility_report.json

---

## v0.6.2 — 时长修复 + 医疗合规修复 (2026-06-13)

budget_converge（收敛超预算） + diverge_fill（补齐欠预算）。CAND_009 医疗 warning 强制保留。90s 误差从 20.4s 降至 7.0s。

**修复**：decision_engine.py（_medical_dependency, _budget_converge, _diverge_fill）

---

## v0.6.1 — 目标时长贴合修复 (2026-06-13)

二次填充逻辑 + quality_scores。60s/90s/180s 时长误差优化。增加 structure_requirements。

**修复**：decision_engine.py（_duration_fit, _compression_relax, quality_scores）

---

## v0.6.0 — 智能剪辑决策层 (2026-06-13)

规则评分 + 贪婪填充 + 医疗合规 + 4 版本生成。每个 cut 包含 decision_reason/must_keep_together/speed 等 14 个字段。医疗合规：方剂建议必须绑定风险说明。

**新增**：decision_schema.py, decision_engine.py, smart_pipeline.py

---

## v0.5.1 — FFmpeg 执行层修复 (2026-06-13)

-c copy → libx264 + aac 重编码。concat 路径修正。cut_plan end 时间 clamp。duration_report.json 自动生成。

**修复**：ffmpeg_cutter.py, cut_planner.py

---

## v0.5.0 — 剪辑引擎 11 步 (2026-06-13)

ffprobe → SRT 修正 → 句子拆分 → 事件覆盖 → 候选片段 → cut_plan → edit_timeline → cutpoint_review → FFmpeg 计划 → FFmpeg 执行。

**新增**：editing/ （duration.py, srt_correction.py, sentence_split.py, event_coverage.py, cut_planner.py, ffmpeg_cutter.py, pipeline.py）

---

## v0.4.1 — 两段式 Prompt 分离 (2026-06-12)

MiMo 事实提取 + DeepSeek 报告渲染。prompt 模板从硬编码迁移到 .md 文件。report 质量检测（SRT/EVT/SEG/索引强制保留）。

**新增**：mimo_fact_extraction_v4.md, report_composer_v4.md, _validate_report_quality

---

## v0.4.0 — MiMo + DeepSeek 两阶段架构 (2026-06-12)

MiMo 负责视觉事实提取（compact JSON），DeepSeek 负责报告渲染（V3.2 格式）。Provider 抽象层。

**新增**：providers/ (base.py, xiaomi_mimo_provider.py, deepseek_report_provider.py)

---

## v0.3.0 — 直链优先 + 三层降级 (2026-06-11)

DouyinResolver 提取直链。VideoURLValidator（HEAD+Range GET 双验证）。L3→L2.5→L2 降级链。

**新增**：douyin_resolver.py, video_url_validator.py, report_renderer.py

---

## v0.2.0 — 基础管线 (2026-06-10)

内容理解流水线。60 帧 base64 方案。豆包 Doubao 模型集成。

---

## v0.1.0 — 项目初始化 (2026-06-09)

ADB 连接、抖音 UI 自动化、基础后端前端。
