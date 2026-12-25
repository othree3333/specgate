# SpecGate · 建站代理收件门户 — STATE.md

> 最后更新：2026-12-25（✅ **v1 确定性核心 MVP + 公开个性化 Demo + 25 家代理商外联草稿包全部交付并通过测试/无头 E2E/代码体检**）

## 1. 当前状态与待办
- [x] **公开交互 Demo 上线**：`https://othree3333.github.io/specgate/`（GitHub Pages `main:/docs`），支持 `?agency=...&domain=...` 动态白标个性化预览，已通过 1440×900 桌面端 + 390×844 移动端实测与截图目视验收。
- [x] **确定性核心 MVP 交付**（FastAPI + SQLite + Pillow，零 LLM、零明文密钥）：
  - 白标门户与 `Host` 头自定义域名路由（`/app` 代理商控制台、`/p/{slug}` 客户免登录门户、自定义域名直出 `/`）
  - 确定性软预检引擎（`specgate/preflight.py`：SVG/PNG 尺寸与透明通道、Hero 横图比例、WOFF2/OTF/TTF 字体魔数、Shopify/Webflow CSV 表头与价格校验、文案字数与 Lorem Ipsum/PDF 警告），永不硬拦截，支持「Submit Flagged」
  - 一键转交设计师代传（`/d/{delegate_token}` 单槽位免登录代传页，设计师上传达标后自动回写主门户 `passed`）
  - 缺件自动催件队列（`specgate/reminders.py`：仅催未达标槽位，达标即停；默认本地 outbox 模式，填 `.env` SMTP 即可实发）+ 干净重命名 ZIP 导出（`/api/portals/{slug}/export.zip`）
  - 测试与体检：10/10 `pytest` 通过 + 无头 Chromium 桌面/移动端 0 Console/HTTP 错误 + `code-review` 两阶段审查并修复 5 项安全/稳定性细节。
- [x] **25 家代理商个性化外联包**：`outreach/outreach_batch_25/OUTREACH_TRACKER.csv` + `PERSONALIZED_DRAFTS.md`（每家附带专属白标 Demo 链接）。
- [ ] **外部阻塞（仅用户本人可拍板）**：① 配置真实 `$19/月` 可退 Stripe Payment Link（填入 `SPECGATE_STRIPE_CHECKOUT_URL` 或 `docs/index.html`）；② 使用真实发信邮箱 / LinkedIn 账号发出首批 25 家外联并统计 7 天转化（≥5 家预付 GO，<2 家 KILL）。

## 2. 运行、部署与验收速查
- 代码仓库：`https://github.com/othree3333/specgate`（公开 Demo：`https://othree3333.github.io/specgate/`）
- 本机目录：`/Users/polo/projects/specgate`（云端目录：`/home/azureuser/projects/specgate`）
- 启动本地 MVP：`.venv/bin/uvicorn specgate.app:app --host 127.0.0.1 --port 8895`
- 运行测试与 E2E：`.venv/bin/pytest -v && .venv/bin/python tests/e2e_verify.py`

## 3. 架构决策与红线
- 100% 确定性预检、无外部付费 LLM 依赖；上传文件统一 UUID 落盘、大小受 `SPECGATE_MAX_UPLOAD_MB` 限制；开启 `SPECGATE_ADMIN_TOKEN` 后管理接口走恒定时间比对鉴权。
- 严禁在代码、日志或 `STATE.md` 中写入明文密钥；飞书回复遵循纯文本简洁规范。

## 4. 踩坑备忘
- Mac 上 Playwright 缓存浏览器版本可能与新版 Python 包差一个小版本号（如 `1259` vs `1260`），`tests/e2e_verify.py` 已内置自动回退本地缓存 `chrome-headless-shell`。
