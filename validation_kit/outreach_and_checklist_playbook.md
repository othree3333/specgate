# SpecGate 7 天零代码验证作战手册：社群诱饵清单 + 冷触达脚本 + Go/Kill 判停计分表

> **目标**：在不写一行后端代码的前提下，用 7 天时间验证 2–15 人欧美 Shopify / Webflow 建站代理商是否愿意为 **「$29/月（早鸟 $19/月）白标自定义域名 + 跨周清单自动催件 + 软预检（含一键转交设计师代传链接）」** 真金白银买单，并正面检验红队提出的两个生死假设：① 相对 FileDrop（$19/月）的真实溢价理由；② 代理商到底要「软警告 + 设计师代传」还是「硬拦截」。

---

## 第一部分：可直接复制发帖/赠礼的社群引流钩子

> **使用方式**：直接复制下方英文清单发布到 Notion（开 Public Duplicate）或 Google Doc，作为 `r/shopifypartners`、`r/webflow`、`r/agency` 发帖的免费赠品；文末附 SpecGate 交互 Demo 链接（托管后的 `index.html`）。

### The Zero-Back-and-Forth Shopify & Webflow Client Asset Onboarding Checklist (Copy-Paste Template)

**Why most store & site launches slip by 2–3 weeks:** Clients don't miss deadlines because they're lazy—they upload 640×480 screenshots, Word docs with embedded logos, and broken product CSVs, then vanish for 5 days when you email them asking for fixes.

Use this 5-section checklist at kickoff. **Golden rule:** Never hard-block a non-technical client on upload. Flag bad specs with a plain-English warning + give them a 1-click link to forward that exact slot to their designer or supplier.

#### 1. Brand Identity Pack (For Header, Checkout & Favicons)
- [ ] **Primary Logo (Horizontal & Stacked)** — `SVG` or transparent `PNG` (min `800px` wide). *Soft Pre-Flight tip: If client only has a JPG or Word doc, forward this slot directly to their original brand designer.*
- [ ] **Favicon / Social Share Image (OG Image)** — Favicon `512×512px PNG`; OG Image `1200×630px JPG/PNG` (`< 2MB`).
- [ ] **Brand Colors & Fonts** — Hex codes + font license files (`.woff2` / `.otf`) or Google Fonts / Adobe Fonts link.

#### 2. Homepage & Key Page Visuals (Shopify & Webflow)
- [ ] **Desktop Hero Banner** — Landscape `16:9` or `3:2`, min `1600px` wide (ideal `2400px`), `JPG/WebP`, `< 10MB`.
- [ ] **Mobile Hero Crop (Optional)** — Vertical `4:5` or `9:16`, min `1080px` wide.
- [ ] **About / Founder / Lifestyle Photos (3–6 images)** — Min `1400px` wide, no heavy watermarks or compressed Instagram screenshots.

#### 3. Shopify Product Catalog & Migration Assets *(Skip for pure Webflow builds)*
- [ ] **Shopify Product Import CSV (UTF-8)** — Must include `Handle`, `Title`, `Variant Price` (recommended: `Body (HTML)`, `Variant SKU`, `Image Src`).
- [ ] **Product Photography** — Consistent aspect ratio (`1:1` or `4:5`), min `1200×1200px`, named by SKU (e.g., `SKU104_front.jpg`).
- [ ] **Shipping, Tax & Refund Policy Text** — Plain text or Google Doc (no scanned PDFs).

#### 4. Webflow CMS & Page Copy *(Skip for pure Shopify builds)*
- [ ] **Core Page Copy** — Approved Headline, Subhead, CTA, and 3–5 bullet sections per page.
- [ ] **CMS Collection CSV (Blog / Case Studies / Team)** — Clean UTF-8 CSV with image URLs or matching filenames.
- [ ] **Testimonials & Client Logos** — Quote, author name/title, company logo (`SVG`/`PNG`).

#### 5. Access & Launch Logistics
- [ ] **Domain Registrar Access** (Cloudflare / GoDaddy / Namecheap — delegate access, never plaintext passwords).
- [ ] **Analytics & Pixels** — GA4 Measurement ID, Meta Pixel ID, Klaviyo/Mailchimp account invite.
- [ ] **Auto-Reminder Cadence Agreed at Kickoff** — Automatic missing-items-only nudges on **Day 2, Day 5, and Day 8** (stops the moment the slot is filled).

---

## 第二部分：3 套极短高转化冷消息 & Reddit 发帖脚本

### 脚本 A：冷邮件 / LinkedIn 私信（给 25 家代理商创始人 · < 85 词）

**Subject:** Quick question on {{AgencyName}}'s Shopify/Webflow onboarding

> Hey {{FirstName}},
>
> Saw your work at {{AgencyName}} — love how clean your {{Shopify/Webflow}} builds are.
>
> Quick question: how are you collecting logos, hero photos, and product CSVs from clients right now? (Drive folders, Content Snare, or Notion?)
>
> I built a lightweight white-label portal (`assets.{{agencydomain}}`) that runs **soft pre-flight checks** on client uploads (low-res images / missing Shopify CSV columns) — and instead of hard-blocking them, lets them either submit flagged or **generate a 1-click no-login link for their designer**.
>
> Want me to turn your current onboarding checklist into a live white-label demo for free? Takes 60 seconds to try here: {{DemoURL}}
>
> Best,  
> {{YourName}}

*(操作贴士：若发给前 10 家第一梯队，附带 1 条 45 秒 Loom，画面直接拖一张 640×480 烂图进 `index.html` Demo，点出「软警告 → 一键生成设计师代传链接」，转化率可翻倍。)*

---

### 脚本 B：Reddit 价值前置发帖（适用 `r/shopifypartners` / `r/webflow` / `r/agency`）

**Title:** How do you stop clients from uploading 640×480 screenshots & broken CSVs without making them rage-quit back to email?

> Running a small audit on how 2–15 person Shopify & Webflow studios handle client asset collection.
>
> The pattern I keep seeing:
> - **Google Drive / Tally** = zero guardrails, clients dump `IMG_4829.jpg` and broken CSVs, and you spend 2 weeks chasing missing items.
> - **Content Snare** = great reminders, but white-label custom domain jumps to $88/mo and it doesn't inspect image dimensions or Shopify CSV headers.
> - **Hard-blocking bad uploads** = disaster. Non-technical store owners don't *have* the SVG logo, so they close the portal and WhatsApp you the blurry screenshot anyway.
>
> I put together a copy-paste **Shopify/Webflow Client Asset Onboarding Checklist** (with exact pixel/CSV specs) that we're testing alongside a "Soft Pre-Flight" flow: it warns the client in plain English, lets them submit anyway with a `Needs Review` flag, OR gives them a **1-click no-login link to forward that single slot to their designer/supplier**.
>
> Curious what actually hurts more in your agency right now:
> 1. Clients forgetting to upload at all (chasing), or
> 2. Clients uploading unusable files (wrong resolution / broken CSVs)?
>
> Happy to share the Notion checklist + the interactive browser pre-flight demo in the comments if anyone wants to poke at it.

---

### 脚本 C：回复跟进 + 15 分钟访谈 / $19/月早鸟锁价收单话术

**场景 1：对方回复“我目前在用 Google Drive / Notion / Content Snare / FileDrop”**
> Totally makes sense — most small studios I spoke with are in the exact same boat.
>
> Two quick questions (no pitch, genuinely validating what to build first):
> 1. If a client uploads a blurry 640×480 logo, would you rather the portal **hard-block** them or show a **soft warning + 1-click "forward to your designer" link**?
> 2. Compared to paying $88/mo for Content Snare white-label (or $19/mo for FileDrop without checklists/spec checks), would a **$19/mo lifetime founding rate** (custom domain + missing-item reminders + soft pre-flight + auto-rename to Drive) be a no-brainer switch for your next client build?
>
> If you're open to a 10-min chat—or want to lock one of the 10 founding $19/mo spots (100% refundable)—here's the link: {{DemoURL}}

---

## 第三部分：7 天 Go / Kill 判停计分表

### 1. 7 天执行排期表

| 天数 | 核心动作 | 当日最低验收指标 |
|---|---|---|
| **Day 1** | 将 `index.html` 托管到 Cloudflare Pages / Vercel，替换 `STRIPE_CHECKOUT_URL` 为真实 `$19/月` 可退 Stripe Payment Link；准备好 Notion 免费清单页 | 落地页 + 交互 Demo + Stripe 链接全链路实测通过 |
| **Day 2** | 触达名单第一梯队 **10 家**（含 45 秒定制 Loom）；在 `r/shopifypartners` 与 `r/webflow` 发脚本 B | 发出 10 封定制触达 + 2 篇社群贴 |
| **Day 3** | 触达名单第二梯队 **15 家**；回复所有 Reddit 评论并私信互动者 | 累计触达 ≥ 25 家，收集首批反馈 |
| **Day 4** | 按第一批高回复画像，从 Shopify Partners / Webflow Directory 补挖并触达 **额外 25 家**（凑满红队要求的 50 家基线） | 累计触达 50 家创始人 |
| **Day 5** | 对所有已读未回的 50 家发送 1 次极短 Follow-up（脚本 C）；密集执行 15 分钟创始人访谈，索取对方真实 Onboarding 清单 | 完成 ≥ 6 场访谈或 10+ 深度文本往来 |
| **Day 6** | 向表达明确兴趣的创始人定向推送 `$19/月` 终身早鸟锁价 Stripe 链接（限 10 席，承诺免费代迁其现有清单） | 集中促单，记录真实拒绝理由 |
| **Day 7** | 汇总全部数据填入下方计分表，**严格按硬红线执行 `GO` 或 `KILL`**，绝不自欺欺人延期 | 输出最终裁决（写进项目 `STATE.md`） |

### 2. 7 天定量计分表（每日更新）

| 指标 | 目标基线 (GO 线) | 实际完成 | 达标? |
|---|---:|---:|:---:|
| 精准触达 2–15 人代理商创始人数量 | 50 家 | ___ | [ ] |
| 有效回复数（回复率） | ≥ 12 家 (24%+) | ___ | [ ] |
| 交互 Demo 访问 / 试拖文件人数 | ≥ 30 人 | ___ | [ ] |
| 深度访谈完成数（含交出真实 Onboarding 清单） | ≥ 15 家（若走访谈达标线） | ___ | [ ] |
| **$19/月真金白银 Stripe 早鸟预付家数** | **≥ 5 家（核心一票通过线）** | ___ | [ ] |
| 偏好「软警告 + 设计师代传」vs「硬拦截」比例 | 记录真实偏好 | Soft ___ : Hard ___ | [ ] |
| 提及「FileDrop $19/月 或现有工具已够用」的拒绝次数 | < 50% 有效回复 | ___ | [ ] |

### 3. 终审 Go / Kill 硬红线（严格对齐红队裁决）

- **✅ 升级 `GO`（立即启动 v1 开发）**：满足以下任一条件即可启动——
  1. 7 天内获得 **≥ 5 家** 2–15 人 Shopify/Webflow 建站代理商完成 **`$19/月` 真金白银 Stripe 早鸟预付**；或
  2. 获得 **≥ 15 家**代理商老板完成 15 分钟深度访谈、交出真实客户素材清单、明确确认愿付 `$29/月` 白标+软预检+自动催件，且至少 **2–3 家**已付定金。
- **⚠️ 窄幅调整（仅限 1 次 72h 复测）**：预付 2–4 家，且访谈高度一致指向某个可快速微调的定位偏差（例如客户更想直接内嵌在 Webflow/Shopify 交接模板里，或明确只需「白标+自动催件+改名」而不需要 CSV 预检）。
- **❌ 立刻 `KILL`（永久归档止损，不写一行后端代码）**：
  - 7 天内真金白银预付 **< 2 家**，且多数代理商明确反馈「FileDrop `$19/月`、Motion.io 或现有 Notion/ClickUp/Tally 已够用，不想为收素材再多买一个单点 SaaS」。
