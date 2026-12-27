# 乡音拾句 · 成都话短句采集与发音标注原型

基于个人开题报告《地方方言短句收集与发音标注小程序原型设计——以成都话为例》做的 Streamlit Web 原型。它不是要替代微信小程序，而是先把“场景任务卡 → 录音 → 自动质检 → 释义/标音 → 双人复核 → 数据浏览 → 评估 → 声音卡片”这条数据闭环跑通，方便课程演示、用户测试和后续迁移。

## 功能

- **首页**：项目定位、演示数据指标、调研证据、四类应用价值场景。
- **采集一条**：8 类生活场景任务卡、浏览器录音/上传、自动质检、拼音/声调候选、说话人元数据、知情同意、贡献凭证。
- **复核队列**：双人复核模拟（累计 2 次通过才入库）、通过/退回、复核意见、音频回听。
- **数据浏览**：场景/状态/关键词筛选、场景与状态分布、CSV 导出、数据字典。
- **评估看板**：条目完整度、有效录音率、复核通过率、场景覆盖、声调标注率；可录入 κ、SUS、成本、复用率、推荐意愿，自动对照目标值。
- **声音卡片**：把已通过记录生成文字 + 拼音 + 释义 + 二维码卡片，可下载 HTML/PNG，对应“家庭声音档案 / 城市声音名片”价值场景。
- **关于项目**：设计逻辑、成本与价值、密钥与部署说明。

## 本地运行

```bash
py -3.13 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

打开 `http://localhost:8501`。

没有 API Key 也能完整使用：AI 候选会自动降级为本地词典。想启用 DeepSeek 候选：

```bash
copy .env.example .env
# 在 .env 里填 DEEPSEEK_API_KEY=sk-...
```

## 部署到 Streamlit Cloud

1. 把本文件夹推到 GitHub（`.env` 不会进仓库，`.gitignore` 已处理）。
2. 打开 <https://share.streamlit.io/>，用 GitHub 登录。
3. New app → 选仓库 → Branch `main` → Main file path `app.py` → Deploy。
4. 如需 AI：应用右下角 Manage app → Settings → Secrets，填：

```toml
DEEPSEEK_API_KEY = "sk-..."
```

5. 保存后 Reboot。侧边栏“🔧 密钥体检”应显示“已配置”。

## 数据与限制

- `data/seed_records.csv` 是 18 条演示种子数据，用于展示不同完整度、状态和场景。
- 新提交记录保存在 `st.session_state`，刷新/重启会回到种子数据；正式版应接云数据库（CloudBase / Supabase / PostgreSQL）。
- 音频只在新采集的会话内保存；种子数据不含音频文件，保持仓库轻量。
- 当前只给拼音/声调候选，不自动生成 IPA，也不把模型输出直接入库——这是刻意的质量边界。
- 真实采集需要补知情同意、撤回通道、匿名化和专家复核；不要把演示数据当作正式方言档案。

## 文件结构

```text
.
├─ app.py                     # Streamlit 应用（入口）
├─ requirements.txt           # 云端依赖清单
├─ data/seed_records.csv      # 演示种子数据
├─ .env.example               # 本地密钥模板
├─ .gitignore                 # 排除 .env / .venv / secrets
├─ .streamlit/config.toml     # 主题
└─ README.md
```
