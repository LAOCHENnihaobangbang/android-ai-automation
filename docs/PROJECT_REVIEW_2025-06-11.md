# Android AI Automation — 项目审查报告 (v0.2.0)

> **审查日期**：2025-06-11  
> **审查范围**：全项目（backend + frontend + data + docs + scripts + tests）  
> **当前版本**：v0.2.0（提交 `2a667cb`，2026-06-10 02:30）  
> **覆盖时段**：首次审查 (06-09) → 第二次审查 (06-11)

---

## 一、版本演进速览

| 维度 | v0.1.0 (06-09 审查) | v0.2.0 (当前) | 变化 |
|------|---------------------|---------------|------|
| 提交数 | 1 | 2 | +1 |
| 后端源文件 | ~60 | ~70 | +10 |
| 测试文件 | 14 | 23 | +9 (21个新测试) |
| 组件  | 核心流水线两条 | 增加: 调度器+管线+磁盘管理+浏览器+豆包控制器 | +5 |
| 脚本 | 0 | 7 | +7 (全平台部署) |
| 已知问题 | P0-1: AI Provider 未配置 | 未变 | — |
| 项目健康度 | 7.0/10 | **8.0/10** | **+1.0** |

---

## 二、架构总览 (v0.2.0)

```
┌──────────────────────────────────────────────────────────────┐
│  Frontend (React 19 + Vite 8 + TypeScript 6)                │
│  Port 5173 / VITE_API_BASE                                   │
└──────────┬───────────────────────────────────────────────────┘
           │ HTTP REST + WebSocket
           ▼
┌──────────────────────────────────────────────────────────────┐
│  Backend (FastAPI + Python 3.11+ + SQLite)                  │
│  Port 8000                                                   │
├──────────────────────────────────────────────────────────────┤
│  ┌─── 生命周期 (main.py lifespan) ─────────────────────┐   │
│  │  ① 初始化 DB → ② DeviceManager → ③ TaskEngine       │   │
│  │  ④ DiskManager → ⑤ PipelineBridge → ⑥ Scheduler    │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                            │
│  ┌─── 流水线 A: UI 自动化 ──────────────────────────────┐  │
│  │  ADB → uiautomator2 → 截图+UI树 → AI决定 → 执行动作  │  │
│  │  app: task_engine, ai_agent, action_executor, loop    │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                            │
│  ┌─── 流水线 B: 内容理解 ──────────────────────────────┐  │
│  │  抖音链接 → Download API → 视频下载 → ffmpeg 帧提取   │  │
│  │  → 封面+60帧base64 → 豆包 Responses API → 报告        │  │
│  │  app: content_task_engine, content_source,             │  │
│  │       understanding_providers, video_downloader         │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                            │
│  ┌─── 流水线 C: 规则驱动全自动 (全新) ──────────────────┐ │
│  │  data/rules/*.json → Scheduler → DouyinBrowser(搜索+   │ │
│  │  浏览+筛选+复制链接) → Pipeline → DoubaoController     │ │
│  │  (手机豆包App分析) → DiskManager(清理+归档)            │ │
│  │  app: scheduler, pipeline, disk_manager,               │ │
│  │       douyin_browser, doubao_controller                │ │
│  └─────────────────────────────────────────────────────┘  │
│                                                            │
│  ┌─── 部署 ────────────────────────────────────────────┐  │
│  │  scripts/deploy.py → Windows 计划任务 / macOS launchd │  │
│  │  + setup.ps1/sh 一键安装                              │  │
│  └─────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## 三、新功能详解 (v0.2.0 新增)

### 3.1 规则驱动调度器 — `scheduler.py` (NEW)

| 属性 | 值 |
|------|-----|
| 文件 | `backend/app/core/scheduler.py` |
| 测试 | `tests/test_scheduler.py` (6个) |
| 监视目录 | `data/rules/` |
| 扫描间隔 | 5秒 |
| 并发 | 互斥锁，同一时刻仅一个浏览会话 |

**规则文件格式** (JSON)：
```json
{
  "search_keywords": ["中医夏季养生"],
  "min_likes": 10000,
  "max_videos": 10,
  "content_hints": ["中医", "养生", "健康"]
}
```

**工作流**：
1. 扫描 `data/rules/` 下新的 `.json` 文件
2. 反序列化为 `VideoRule` 对象
3. 调度 `DouyinBrowser.browse()` 执行浏览会话
4. 发现视频 → `on_discovered` 回调 → `PipelineBridge`
5. 处理完成 → 规则文件移入 `data/rules/processed/`

**关键设计**：
- 通过 `on_discovered` 回调桥接至 `PipelineBridge`，实现调度器与管线解耦
- `DiscoveredVideo` dataclass：author, desc, likes, link, captured_at

### 3.2 管线桥接 — `pipeline.py` (NEW)

| 属性 | 值 |
|------|-----|
| 文件 | `backend/app/core/pipeline.py` |
| 测试 | `tests/test_pipeline.py` (9个) |
| 队列 | `asyncio.Queue` |
| 并发数 | 1 (Semaphore 控制) |

**工作流**：
1. 接收 `DiscoveredVideo` 链接
2. 压入异步队列
3. 消费者通过 `DoubaoController` 逐条分析
4. 报告写入输出目录
5. 自动从 `device_manager` 获取在线设备序列号

### 3.3 磁盘管理器 — `disk_manager.py` (NEW)

| 属性 | 值 |
|------|-----|
| 文件 | `backend/app/core/disk_manager.py` |
| 测试 | `tests/test_disk_manager.py` (6个) |
| 保留任务数 | 20 (可配置) |

**功能**：
- 启动时：保留最近 N 个任务目录，删除旧的
- 任务完成后：删除 `frame_*.jpg` 帧文件，保留 `video.mp4` 和报告
- 可配置报告复制到独立输出目录（如 `D:\douyin-reports\`）

### 3.4 抖音浏览器 — `douyin_browser.py` (NEW, 待提交)

| 属性 | 值 |
|------|-----|
| 文件 | `backend/app/core/douyin_browser.py` |
| 测试 | `tests/test_douyin_browser.py` (12个) |
| 类 | `DouyinBrowser` |

**核心能力**：
1. **深度链接搜索**：`snssdk1128://search?keyword=<urlencoded>`
2. **单视频详情页浏览**：配合 `UltraDetailActivity` 检测
3. **UI 树提取**：作者、描述、点赞数、评论数、收藏数、分享数
4. **匹配规则过滤**：点赞数 ≥ min_likes + 内容关键词匹配
5. **分享面板操作**：通过坐标/资源ID触发，miui 剪贴板读取链接
6. **人类模拟延迟**：1.2-2.8s 随机间隔

### 3.5 豆包 App 控制器 — `doubao_controller.py` (NEW, 待提交)

| 属性 | 值 |
|------|-----|
| 文件 | `backend/app/core/doubao_controller.py` |
| 包名 | `com.larus.nova` |
| 超时 | 300 秒 |

**核心能力**：
1. **冷启动/热启动**：通过 app_current 检测
2. **创建新对话**：自动进入对话界面
3. **发送内容**：分享链接 + 分析提示词
4. **轮询响应**：每 3 秒检查 UI 树，最长等 300 秒
5. **提取结果**：从 XML 层次结构获取响应文本

### 3.6 部署脚本 — `scripts/` (NEW)

| 脚本 | 平台 | 功能 |
|------|------|------|
| `setup.ps1` | Windows | 一键安装：检测 ADB + Python + Node + Git + FFmpeg |
| `setup.sh` | macOS | 一键安装：brew 安装依赖 |
| `deploy.py` | 跨平台 | 安装为系统服务：Windows 计划任务 / macOS launchd |
| `install_tasks.ps1` | Windows | 注册定时启动任务 |
| `uninstall_tasks.ps1` | Windows | 移除定时任务 |
| `check_tasks.ps1` | Windows | 检查任务状态 |

---

## 四、功能完成度矩阵

### 流水线 B：内容理解 (核心)

| 模块 | 状态 | 测试覆盖 |
|------|------|---------|
| Download API 集成 | ✅ 完成（Cookie 配置生效） | 5 tests |
| 视频下载 | ✅ 完成 | 集成测试通过 |
| ffmpeg 帧提取 (动态60帧) | ✅ 完成 | 通过 |
| 豆包 input_image (base64) | ✅ 完成 | 5 tests |
| V3.2 提示词 | ✅ 完成 (649行) | 2 tests |
| 多视频时长自适应 | ✅ 完成 | — |
| 100% 覆盖产出 | ✅ 验证通过 (任务14) | — |

### 流水线 C：规则驱动全自动 (新增)

| 模块 | 状态 | 测试覆盖 |
|------|------|---------|
| 规则调度器 | ✅ 完成 | 6 tests |
| 管线桥接 | ✅ 完成 | 9 tests |
| 磁盘管理 | ✅ 完成 | 6 tests |
| 抖音浏览器 | ⚠️ 代码完成，**未提交** | 12 tests (未提交) |
| 豆包控制器 | ⚠️ 代码完成，**未提交** | — |
| 端到端全链路 | ❌ **Clipboard 读取挂起** | 调查中 |

### 已知未修复问题

| 问题 | 类型 | 状态 |
|------|------|------|
| P0-1: UI 自动化 AI Provider 未配置 | 阻塞 | 🔴 未变 |
| P0-2: 豆包 web_search 不可靠 | 已规避 | ✅ 已改用 base64 帧方案 |
| **P1-新**: `_read_miui_clipboard` 返回 ShellResponse | 功能 | 🟡 待修复 |
| **P1-新**: `doubao_controller.py` 未提交 | 代码 | 🟡 待提交 |
| **P1-新**: `douyin_browser.py` 未提交 | 代码 | 🟡 待提交 |
| P1-1: 前端构建产出缺失 | 改进 | 🟡 未变 |
| P1-4: 缺少 API 鉴权 | 改进 | 🟢 可接受 |

---

## 五、测试覆盖率

```
test content  source  .py ......... 5 passed    (不变)
test content task engine .py ..... 3 passed    (不变)
test understanding providers.py ... 5 passed    (不变)
test disk manager.py ............. 6 passed    (新增)
test scheduler.py ................ 6 passed    (新增)
test pipeline.py ................. 9 passed    (新增)
test douyin browser.py ........... 12 tests    (新增, 未提交)
+ 原有 29 个测试
─────────────────────────────────────────
总计: 63+ 测试，23 个新增
```

### 当前测试分布

| 类别 | 文件数 | 测试数 |
|------|--------|-------|
| 核心模块 (原有) | 14 | 40 |
| 规则驱动 (新增) | 3 | 21 |
| 抖音浏览器 (新增, 未提交) | 1 | 12+ |
| **合计** | **18** | **~73** |

---

## 六、风险矩阵更新

| 风险 | 概率 | 影响 | 等级 | v0.1.0 → v0.2.0 |
|------|------|------|------|-----------------|
| UI 自动化 AI Provider 未配置 | 确定 | 高 | 🔴 | 未变 |
| 豆包 web_search 不可靠 | 已规避 | — | —— | 🔴 → ✅ |
| MIUI Clipboard 读取失败 | 中 | 中 | 🟡 | **新发现** |
| `doubao_controller`/`douyin_browser` 未提交 | 确定 | 中 | 🟡 | **新发现** |
| E2E 全链路未验证 | 中 | 高 | 🟡 | **新发现** |
| Dougain/App 反作弊检测 | 中 | 高 | 🟡 | 未变 |
| USB 断连导致任务中断 | 中 | 中 | 🟡 | 未变 |
| 前端无 production build | 确定 | 低 | 🟢 | 未变 |
| 60帧 base64 API 请求大小 | 低 | 中 | 🟢 | 已验证通过 |

---

## 七、分阶段推进方案 (更新版)

### 阶段 0.5：立即修复 (今天，2-3h)

| 序号 | 任务 | 优先级 | 说明 |
|------|------|--------|------|
| 0.1 | 提交 `douyin_browser.py` + `doubao_controller.py` | P1 | 两个已完成但未提交的关键文件 |
| 0.2 | 修复 `_read_miui_clipboard` ShellResponse bug | P1 | `device.shell()` 返回的是对象而非字符串 |
| 0.3 | 验证端到端全链路：scheduler → browser → pipeline → controller | P1 | 运行 `final_test.py` 确认 |
| 0.4 | 删除 `data/rules/sample_rule.json` (已从 git rm) | P2 | 清理跟踪状态 |

### 阶段 1：功能完善 (当前进度 60%)

| 序号 | 任务 | 状态 | 说明 |
|------|------|------|------|
| 1.1 | 前端 API 地址改为环境变量 | ✅ 已完成 | `VITE_API_BASE` |
| 1.2 | 前端 production build | 🟡 待做 | — |
| 1.3 | 集成测试 | 🟡 部分完成 | 21个新增，但 e2e 未通 |
| 1.4 | 屏幕坐标百分比自适应 | 🟡 待做 | — |
| 1.5 | 设备断连重试 | 🟡 待做 | — |
| 1.6 | 日志轮转 | 🟡 待做 | — |
| 1.7 | 前端 ErrorBoundary | 🟡 待做 | — |

### 阶段 2：能力扩展 (已启动，未完成)

| 序号 | 任务 | 状态 |
|------|------|------|
| 2.1 | 规则驱动调度器 | ✅ 完成 |
| 2.2 | 管线桥接 | ✅ 完成 |
| 2.3 | 磁盘管理 | ✅ 完成 |
| 2.4 | 全自动浏览+分析 | ⚠️ 代码完成，e2e 阻塞 |
| 2.5 | 跨平台部署脚本 | ✅ 完成 |
| 2.6 | 多平台内容源扩展 | 🟡 待做 |
| 2.7 | 任务模板/预设 | 🟡 待做 |

---

## 八、文件变更清单 (自 v0.1.0)

### 新增文件

| 文件路径 | 说明 |
|---------|------|
| `backend/app/core/scheduler.py` | 规则驱动调度器 |
| `backend/app/core/pipeline.py` | 管线桥接 |
| `backend/app/core/disk_manager.py` | 磁盘管理 |
| `backend/app/core/douyin_browser.py` | 抖音物理手机浏览器 *(未提交)* |
| `backend/app/core/doubao_controller.py` | 豆包手机 App 控制器 *(未提交)* |
| `backend/tests/test_disk_manager.py` | 磁盘管理测试 (6个) |
| `backend/tests/test_scheduler.py` | 调度器测试 (6个) |
| `backend/tests/test_pipeline.py` | 管线测试 (9个) |
| `backend/tests/test_douyin_browser.py` | 浏览器测试 (12个) *(未提交)* |
| `scripts/setup.ps1` | Windows 一键安装 |
| `scripts/setup.sh` | macOS 一键安装 |
| `scripts/deploy.py` | 跨平台部署 |
| `scripts/install_tasks.ps1` | Windows 计划任务安装 |
| `scripts/uninstall_tasks.ps1` | Windows 计划任务卸载 |
| `scripts/check_tasks.ps1` | 计划任务检查 |
| `GETTING_STARTED.md` | 入门指南 |
| `docs/PROJECT_REVIEW_2025-06-09.md` | v0.1.0 审查报告 |
| `backend/app/core/video_downloader.py` | 视频下载 + ffmpeg 帧提取 |
| `backend/ffmpeg.exe` | FFmpeg 二进制 (gitignored) |
| `backend/ffprobe.exe` | FFprobe 二进制 (gitignored) |

### 修改文件

| 文件路径 | 变更内容 |
|---------|---------|
| `backend/app/main.py` | lifespan 初始化 scheduler + pipeline + disk_manager |
| `backend/app/config.py` | 新增 `report_output_dir`/`content_task_retention`/`rules_dir` |
| `backend/app/core/content_source.py` | 集成 Download API + 帧提取 |
| `backend/app/core/video_downloader.py` | 跨平台 ffmpeg 检测 + 动态帧计算 |
| `backend/app/core/content_task_engine.py` | 完成后磁盘清理 + 帧提取流程 |
| `backend/app/core/understanding_providers.py` | 完善 base64 多帧支持 |
| `frontend/src/services/api.ts` | BASE 改为 `VITE_API_BASE` |
| `frontend/src/pages/ContentTaskCreate.tsx` | 提示文本 |
| `.env.example` | Download API + 内容理解配置 |
| `.gitignore` | 保护 cookies, 允许 rules/ |

---

## 九、健康度评分 (v0.2.0)

| 维度 | v0.1.0 | v0.2.0 | 变化 |
|------|--------|--------|------|
| 功能完整性 | 7/10 | 8/10 | +1 |
| 代码质量 | 8/10 | 8/10 | — |
| 可运行性 | 4/10 | 6/10 | +2 (内容理解可运行，全自动 e2e 阻塞) |
| 文档质量 | 9/10 | 9/10 | — |
| 可扩展性 | 7/10 | 8/10 | +1 |
| 测试覆盖率 | 7/10 | 8/10 | +1 |
| **综合** | **7.0/10** | **8.0/10** | **+1.0** |

### 关键提升
- 视频解析链路：从 无法运行 → **100% 覆盖** ✅
- 前端 API 地址：从 硬编码 → **环境变量** ✅
- 测试：从 40 → **~73** ✅
- 部署：从 无 → **跨平台一键部署** ✅
- 全自动流水线：从 无 → **代码完成，e2e 阻塞中** ⚠️

---

## 十、总结

> **v0.2.0 是一次重大的架构升级**。项目从"两条核心流水线的 MVP"进化为"具备全自动调度、物理手机浏览器、豆包 App 控制、磁盘管理、跨平台部署的端到端系统"。

### 已就绪
- **内容理解流水线**：链接 → 下载 → 帧提取 → 豆包分析 → 结构化报告，全链路可运行，已在任务14验证 100% 覆盖
- **规则驱动调度**：放入规则 JSON 文件即可自动触发
- **部署就绪**：Windows / macOS 一键安装

### 需收尾
1. 🔴 **`_read_miui_clipboard` 修复** — `device.shell()` 返回值类型问题，阻塞 e2e
2. 🔴 **提交两个未跟踪的关键文件** — `douyin_browser.py` 和 `doubao_controller.py`
3. 🟡 **配置 UI 自动化 AI Provider** — 让流水线 A 也可运行
4. 🟡 **前端 production build 验证**

---

*本报告基于 2025-06-11 的代码快照生成。提交 `2a667cb` (v0.2.0) + 当前未提交的文件变更。*
