# AI Video Pipeline v1.0.0

基于 AI 的短视频理解、剪辑决策、工程生成的完整流水线。

## 系统能力

| 阶段 | 版本 | 能力 |
|------|------|------|
| 内容理解 | v0.4 | MiMo-v2-omni 视觉提取 → DeepSeek 报告生成 |
| 素材解构 | v0.5 | ffprobe 时长 → SRT 修正 → 句子拆分 → 事件覆盖 |
| 剪辑决策 | v0.6 | 规则引擎 → 智能选段 → 60s/90s/180s 多版本 |
| 语义重构 | v0.7 | DeepSeek 30s/60s/90s 压缩脚本 + 医疗合规 |
| 包装计划 | v0.8 | 字幕块 → 视觉匹配 → 高亮 → TTS 旁白计划 |
| 工程生成 | v0.9 | FFmpeg 预览 → 剪映 4 轨工程 → 达芬奇工程计划 |

## 完整工作流

```
抖音链接 → DouyinResolver 提取直链
  → VideoURLValidator 校验
  → video_downloader 下载
  → ffmpeg 抽关键帧
  → MiMo 视觉事实提取 (vision_facts.json)
  → DeepSeek 报告生成 (understanding_report.md)
  → ffprobe 获取精确时长
  → SRT 修正 + 句子拆分
  → 事件覆盖 + 候选片段
  → 决策引擎 (60s/90s/180s/83s compliant_min)
  → 语义重构 (30s/60s/90s 压缩脚本)
  → 字幕封装 (≤24字/块)
  → 视觉匹配 (doctor_talking/text_card/blackboard)
  → 高亮识别 (调心/四物汤/需辨证)
  → TTS 旁白计划
  → FFmpeg 预览渲染
  → 剪映 4 轨工程 (V1/A1/S1/TC1)
  → 达芬奇 Fusion 工程
```

## 支持的输入

- 抖音分享链接 (v.douyin.com/*)
- 已有视频文件 (video.mp4)
- 已有 vision_facts.json + understanding_report.md（跳过内容理解阶段）

## 支持的输出

### 视频
- `preview_30s.mp4` / `preview_60s.mp4` / `preview_90s.mp4`（FFmpeg 烧录字幕预览）
- `final_cut.mp4`（FFmpeg 直剪版）

### 工程文件
- `jianying_project_plan_{version}.json`（剪映 V1/A1/S1/TC1 四轨）
- `davinci_project_plan_{version}.json`（达芬奇 Fusion 字幕 + 调色）

### 中间产物
- `vision_facts.json` — MiMo 视觉事实
- `understanding_report.md` — DeepSeek 结构化报告
- `corrected_srt.json` — 毫秒级 SRT
- `sentence_timeline.json` — 句子级时间码
- `cut_candidates.json` — 候选剪辑片段
- `decision_report_{version}.json` — 剪辑决策
- `rewrite_script_{version}.md` — 语义重构脚本
- `final_packaging_plan_{version}.json` — 字幕+视觉+高亮+旁白

## 版本路线

| 版本 | 里程碑 |
|------|--------|
| v0.1-v0.2 | 基础管线 |
| v0.3 | 直链优先 + input_video |
| v0.4 | MiMo + DeepSeek 两阶段 |
| v0.5 | 剪辑引擎 11 步 |
| v0.6 | 智能决策 + 预算收敛 |
| v0.7 | 语义重构 + 医疗合规 |
| v0.8 | 成片包装层 |
| v0.9 | 剪映/达芬奇工程生成 |
| v1.0 | **稳定封版** |

## 快速开始

### 1. 安装依赖

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
```

### 2. 配置 API Key

编辑 `backend/.env`：

```env
UNDERSTANDING_AI_PROVIDER=mimo
UNDERSTANDING_AI_BASE_URL=https://api.xiaomimimo.com/v1
UNDERSTANDING_AI_API_KEY=sk-xxx
UNDERSTANDING_AI_MODEL=mimo-v2-omni

REPORT_AI_BASE_URL=https://api.deepseek.com
REPORT_AI_API_KEY=sk-xxx
REPORT_AI_MODEL=deepseek-chat
```

### 3. 运行流水线

```bash
cd backend

# 验证任务目录
python validate_task.py --task data/content_tasks/content_task_24

# 运行单个阶段
python run_stage.py --task data/content_tasks/content_task_24 --stage v0.5

# 一键全流水线
python run_pipeline.py --task data/content_tasks/content_task_24 --mode full
```

### 4. 启动后端（API 模式）

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 测试

```bash
pytest tests/ --ignore=tests/test_douyin_browser.py
# 96 passed, 2 skipped
```

## 常见问题

**Q: L3 直链一直 403？**
A: douyinvod CDN 有 IP 限制，当前环境走 L2（关键帧）为主。配置代理或将视频上传到 OSS 可启用 L3。

**Q: 60s 版本为何 target_infeasible？**
A: 医疗合规要求保留四物汤 warning（~25s）+ hook（~12s）+ ending（~22s）= 最小 ~83s。这是合规约束，不是代码 bug。

**Q: 如何切换 AI 模型？**
A: 编辑 `.env` 中的 `UNDERSTANDING_AI_PROVIDER` 和 `REPORT_AI_PROVIDER` 字段。

**Q: 预览视频无音频？**
A: TTS 需要接入真实语音合成 API。当前占位音频为静音 + beep 标记。将 `tts_placeholder.mp3` 替换为真实 TTS 输出即可。
