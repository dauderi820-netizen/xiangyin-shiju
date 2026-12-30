# -*- coding: utf-8 -*-
"""
乡音拾句 · 成都话短句采集与发音标注原型
================================================
一个可直接部署到 Streamlit Cloud 的 Web 原型。

核心闭环：
    场景任务卡 → 录音 → 自动质检 → 释义/标音 → 双人复核 → 数据浏览 → 评估 → 声音卡片

设计约束（对应两份 Streamlit 实验 md）：
- 入口文件固定为 app.py；
- 依赖写全在 requirements.txt；
- 本地密钥读 .env，云端密钥读 st.secrets，代码只维护一份；
- 数据文件使用相对路径，不使用 C:\\ 绝对路径；
- 没有 API Key 也能完整演示，AI 只是可选增强。
"""

from __future__ import annotations

import base64
import html
import io
import json
import os
import random
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

# 本地开发：读取 .env；云端没有 .env 时自动跳过，不报错
load_dotenv(override=True)

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "seed_records.csv"

# 可选依赖：没有 qrcode / openai 时，应用仍可运行
try:
    import qrcode
except Exception:  # pragma: no cover
    qrcode = None

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None


# ---------------------------------------------------------------------------
# 0. 页面配置与全局样式
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="乡音拾句 · 成都话采集原型",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS = """
<style>
:root {
  --ink: #1F3864;
  --blue: #2E5C8A;
  --orange: #C55A11;
  --paper: #F6F8FC;
  --line: #DCE4F0;
  --muted: #5B6575;
}
.stApp { background: var(--paper); }
.block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; max-width: 1180px; }
h1, h2, h3 { color: var(--ink); letter-spacing: .01em; }
.hero {
  background: linear-gradient(120deg, #1F3864 0%, #2E5C8A 62%, #3D74A6 100%);
  color: #fff; padding: 2.1rem 2.4rem; border-radius: 18px;
  box-shadow: 0 10px 28px rgba(31,56,100,.18); margin-bottom: 1.25rem;
}
.hero .kicker { font-size: .82rem; letter-spacing: .18em; opacity: .78; text-transform: uppercase; }
.hero h1 { color: #fff; font-size: 2.25rem; line-height: 1.25; margin: .35rem 0 .55rem; }
.hero p { color: #EAF1FA; font-size: 1.02rem; max-width: 820px; margin: 0; }
.hero .tag {
  display: inline-block; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.22);
  color: #fff; padding: .25rem .65rem; border-radius: 999px; font-size: .78rem; margin-right: .45rem;
}
.muted { color: var(--muted); }
.section-kicker {
  color: var(--orange); font-size: .78rem; font-weight: 700; letter-spacing: .16em;
  text-transform: uppercase; margin-bottom: .15rem;
}
.card {
  background: #fff; border: 1px solid var(--line); border-radius: 14px;
  padding: 1rem 1.1rem; box-shadow: 0 2px 10px rgba(31,56,100,.04); height: 100%;
}
.card h3 { margin: .1rem 0 .35rem; font-size: 1.05rem; }
.card p { color: var(--muted); font-size: .88rem; margin: 0; }
.badge {
  display: inline-block; padding: .2rem .55rem; border-radius: 999px;
  font-size: .75rem; font-weight: 600; border: 1px solid transparent;
}
.badge.ok { background: #E8F5ED; color: #1E6B3A; border-color: #BFE3CC; }
.badge.warn { background: #FFF3E6; color: #A34E0B; border-color: #F5D4B5; }
.badge.bad { background: #FDECEC; color: #9B1C1C; border-color: #F3C4C4; }
.badge.info { background: #EAF0F8; color: #2E5C8A; border-color: #C9D8EA; }
.quality-track { background: #E8EDF5; border-radius: 999px; height: 10px; overflow: hidden; }
.quality-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg,#2E5C8A,#C55A11); }
.cert {
  background: linear-gradient(135deg, #FFF9F2 0%, #F4F8FF 100%);
  border: 1px solid #E8D5BF; border-radius: 16px; padding: 1.2rem 1.4rem;
}
.cert .id { color: var(--orange); font-weight: 700; letter-spacing: .08em; }
.sound-card {
  background: #FFFDF8; border: 1px solid #E8D5BF; border-radius: 20px;
  padding: 1.6rem 1.8rem; box-shadow: 0 12px 30px rgba(31,56,100,.10);
  position: relative; overflow: hidden;
}
.sound-card:before {
  content: ""; position: absolute; right: -40px; top: -40px; width: 160px; height: 160px;
  background: radial-gradient(circle, rgba(197,90,17,.16), rgba(197,90,17,0)); border-radius: 50%;
}
.sound-scene { color: var(--orange); font-size: .78rem; letter-spacing: .16em; text-transform: uppercase; font-weight: 700; }
.sound-dialect { color: var(--ink); font-size: 2.2rem; font-weight: 800; margin: .35rem 0 .2rem; }
.sound-pinyin { color: var(--blue); font-size: .95rem; letter-spacing: .04em; }
.sound-gloss { color: #333; font-size: 1.02rem; margin-top: .75rem; }
.sound-meta { color: var(--muted); font-size: .78rem; margin-top: 1rem; }
.step {
  display: flex; gap: .8rem; align-items: flex-start; padding: .55rem 0;
  border-bottom: 1px dashed var(--line);
}
.step:last-child { border-bottom: 0; }
.step .num {
  flex: 0 0 26px; height: 26px; border-radius: 50%; background: var(--ink); color: #fff;
  font-size: .78rem; display: flex; align-items: center; justify-content: center; font-weight: 700;
}
.step .txt { color: var(--muted); font-size: .9rem; line-height: 1.5; }
.small { font-size: .8rem; color: var(--muted); }
hr { border-color: var(--line); }
[data-testid="stMetricValue"] { color: var(--ink); }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid var(--line); }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 1. 密钥：本地 .env + 云端 Secrets 双通道
# ---------------------------------------------------------------------------
def get_key(name: str) -> str | None:
    """本地优先读环境变量，云端回退到 st.secrets；两处都没有则返回 None。"""
    value = os.getenv(name)
    if value:
        return str(value).strip()
    try:
        value = st.secrets[name]
    except Exception:
        return None
    return str(value).strip() if value else None


DEEPSEEK_API_KEY = get_key("DEEPSEEK_API_KEY")


# ---------------------------------------------------------------------------
# 2. 业务常量
# ---------------------------------------------------------------------------
SCENES: dict[str, dict[str, Any]] = {
    "餐饮": {"icon": "🍜", "prompts": ["这个好好吃", "老板，结账", "我吃莽莽了", "下馆子去不去？"]},
    "问候": {"icon": "👋", "prompts": ["最近怎么样？", "好久不见", "谢谢你", "慢点走"]},
    "天气": {"icon": "🌦️", "prompts": ["今天好热", "要下雨了", "冷得很", "太阳好大"]},
    "交通": {"icon": "🚌", "prompts": ["到哪里去？", "慢点走", "好久到哦", "赶不到车了"]},
    "购物": {"icon": "🛒", "prompts": ["这个多少钱？", "太贵了", "相因点嘛", "我就要这个"]},
    "家庭": {"icon": "🏠", "prompts": ["吃饭了没有？", "早点回来", "把门关好", "莫耍手机了"]},
    "工作": {"icon": "💻", "prompts": ["快一点", "我马上到", "搞不赢了", "明天再说"]},
    "情绪": {"icon": "💬", "prompts": ["别生气了", "好开心", "我有点慌", "安逸得很"]},
}

STATUSES = ["待复核", "已通过", "需修改"]
TONE_OPTIONS = ["不确定", "阴平/55", "阳平/21", "上声/53", "去声/213"]
AGE_GROUPS = ["18-30", "30-45", "45-55", "55-70", "70+"]
GENDERS = ["女", "男", "不便透露"]
PROFICIENCY = ["熟练", "一般", "听得懂但说得少"]

REQUIRED_FIELDS = ["scene", "mandarin_prompt", "dialect_text", "gloss", "pinyin", "tone", "speaker_id", "consent"]

PAGES = ["首页", "采集一条", "复核队列", "数据浏览", "评估看板", "声音卡片", "练习", "关于项目"]


# ---------------------------------------------------------------------------
# 3. 数据读写与工具函数
# ---------------------------------------------------------------------------
def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(str(value).strip()))
    except Exception:
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).strip())
    except Exception:
        return default


def load_seed_records() -> list[dict[str, Any]]:
    if not DATA_PATH.exists():
        return []
    df = pd.read_csv(DATA_PATH, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    records: list[dict[str, Any]] = []
    for row in df.to_dict("records"):
        row = {k: ("" if v is None else str(v)) for k, v in row.items()}
        row["duration_sec"] = _as_float(row.get("duration_sec"))
        row["quality_score"] = _as_int(row.get("quality_score"))
        row["reviews"] = _as_int(row.get("reviews"))
        records.append(row)
    return records


def normalize_record(rec: dict[str, Any]) -> dict[str, Any]:
    rec = dict(rec)
    rec["duration_sec"] = _as_float(rec.get("duration_sec"))
    rec["quality_score"] = _as_int(rec.get("quality_score"))
    rec["reviews"] = _as_int(rec.get("reviews"))
    for key in ["id", "scene", "mandarin_prompt", "dialect_text", "homophone", "gloss",
                "pinyin", "tone", "speaker_id", "age_group", "gender", "hometown",
                "proficiency", "status", "reviewer", "note", "consent", "created_at"]:
        rec[key] = str(rec.get(key, "") or "")
    return rec


def records_df(records: list[dict[str, Any]]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=[
            "id", "scene", "mandarin_prompt", "dialect_text", "homophone", "gloss",
            "pinyin", "tone", "speaker_id", "age_group", "gender", "hometown",
            "proficiency", "duration_sec", "quality_score", "status", "reviews",
            "reviewer", "note", "consent", "created_at",
        ])
    return pd.DataFrame(records)


def completeness(rec: dict[str, Any]) -> float:
    filled = 0
    for key in REQUIRED_FIELDS:
        value = str(rec.get(key, "") or "").strip()
        if key == "tone" and value == "不确定":
            value = ""
        if value:
            filled += 1
    return filled / len(REQUIRED_FIELDS)


def audio_duration(audio_bytes: bytes | None) -> float:
    if not audio_bytes:
        return 0.0
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            return wf.getnframes() / float(wf.getframerate())
    except Exception:
        return 0.0


def quality_check(
    audio_bytes: bytes | None,
    duration: float,
    dialect_text: str,
    gloss: str,
    pinyin: str,
    tone: str,
    consent: bool,
) -> tuple[int, list[str]]:
    score = 0
    issues: list[str] = []

    if audio_bytes:
        score += 30
        if 1 <= duration <= 60:
            score += 15
        elif duration > 0:
            issues.append("录音时长不在 1—60 秒范围内，建议重录。")
        else:
            issues.append("无法自动读取时长（可能是上传格式），请人工抽听确认。")
    else:
        issues.append("还没有录音。")

    if dialect_text.strip():
        score += 15
    else:
        issues.append("缺少方言用字或谐音。")

    if gloss.strip():
        score += 15
    else:
        issues.append("缺少普通话释义。")

    if pinyin.strip():
        score += 10
    else:
        issues.append("缺少拼音候选。")

    if tone and tone != "不确定":
        score += 10
    else:
        issues.append("声调还未确认，可交给复核。")

    if consent:
        score += 5
    else:
        issues.append("需要勾选知情同意。")

    return min(score, 100), issues


def quality_badge(score: int) -> str:
    if score >= 80:
        return '<span class="badge ok">质量较好</span>'
    if score >= 60:
        return '<span class="badge warn">可复核</span>'
    return '<span class="badge bad">需补充</span>'


def status_badge(status: str) -> str:
    cls = {"已通过": "ok", "待复核": "info", "需修改": "warn"}.get(status, "info")
    return f'<span class="badge {cls}">{html.escape(status)}</span>'


def esc(value: Any) -> str:
    return html.escape(str(value or ""))


# 初始化状态
if "records" not in st.session_state:
    st.session_state.records = [normalize_record(r) for r in load_seed_records()]
if "audio_bank" not in st.session_state:
    st.session_state.audio_bank = {}
if "page" not in st.session_state:
    st.session_state.page = "首页"
if "collect_scene" not in st.session_state:
    st.session_state.collect_scene = "餐饮"
if "last_submission" not in st.session_state:
    st.session_state.last_submission = None

RECORDS: list[dict[str, Any]] = st.session_state.records


def go(page: str) -> None:
    st.session_state.page = page
    st.rerun()


def reset_demo() -> None:
    st.session_state.records = [normalize_record(r) for r in load_seed_records()]
    st.session_state.audio_bank = {}
    st.session_state.last_submission = None
    st.session_state.page = "首页"


# 本地点词典：没有 API Key 时也能给出候选
SEED_LOOKUP: dict[str, dict[str, Any]] = {}
for _rec in st.session_state.records:
    _key = _rec.get("dialect_text", "").strip()
    if _key and _key not in SEED_LOOKUP:
        SEED_LOOKUP[_key] = _rec


def ai_suggest(prompt: str, dialect_text: str) -> tuple[dict[str, Any] | None, str]:
    """优先用本地词典；没有命中时，如果配置了 Key 才调用大模型。"""
    local = SEED_LOOKUP.get(dialect_text.strip())
    if local:
        return {
            "gloss": local.get("gloss", ""),
            "scene": local.get("scene", ""),
            "pinyin": local.get("pinyin", ""),
            "tone": local.get("tone", "不确定"),
            "confidence": "local-dictionary",
            "note": "命中本地已标注词典，可直接作为候选，仍需人工确认。",
        }, "本地词典"

    if not DEEPSEEK_API_KEY or OpenAI is None:
        return None, "未配置 DEEPSEEK_API_KEY，且本地词典未命中"

    prompt_text = f"""你是成都方言记录助手。请根据普通话提示句和用户写下的方言文字，给出保守的释义与标音候选。
要求：
1. 只输出 JSON 对象，不要输出 Markdown；
2. 字段：gloss（普通话释义）、scene（从餐饮/问候/天气/交通/购物/家庭/工作/情绪中选一个）、pinyin（成都话拼音候选）、tone（阴平/55、阳平/21、上声/53、去声/213 或“不确定”）、confidence（high/medium/low）、note（不确定之处）；
3. 不确定的拼音或声调必须写“不确定”或低置信度，不要猜。
普通话提示句：{prompt}
方言文字：{dialect_text}
"""
    try:
        client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt_text}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
        return data, "DeepSeek"
    except Exception as exc:  # 不把密钥或完整异常堆栈暴露给页面
        return None, f"模型调用失败（{exc.__class__.__name__}），已保留人工填写"


# ---------------------------------------------------------------------------
# 4. 侧边栏
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div style="font-size:1.28rem;font-weight:800;color:#1F3864;">🎙️ 乡音拾句</div>'
        '<div class="small" style="margin-bottom:.8rem;">成都话短句采集与发音标注 · 原型 v0.4</div>',
        unsafe_allow_html=True,
    )

    current = st.radio(
        "导航",
        PAGES,
        index=PAGES.index(st.session_state.page),
        label_visibility="collapsed",
    )
    st.session_state.page = current

    st.divider()
    total = len(RECORDS)
    approved = sum(1 for r in RECORDS if r.get("status") == "已通过")
    pending = sum(1 for r in RECORDS if r.get("status") == "待复核")
    speakers = len({r.get("speaker_id") for r in RECORDS if r.get("speaker_id")})
    st.caption("演示数据概览")
    st.metric("已收录", f"{total} 条")
    c1, c2 = st.columns(2)
    c1.metric("已通过", f"{approved}")
    c2.metric("待复核", f"{pending}")
    st.caption(f"发音人 {speakers} 位 · 场景 {len({r.get('scene') for r in RECORDS})}/8")

    with st.expander("🔧 密钥体检（部署排障）"):
        st.write("DEEPSEEK_API_KEY：", "已配置" if DEEPSEEK_API_KEY else "❌ 缺失")
        st.caption("只显示是否配置，不显示密钥值。未配置时，AI 候选自动降级为本地词典。")

    st.divider()
    csv_bytes = records_df(RECORDS).to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "⬇️ 下载当前数据 CSV",
        data=csv_bytes,
        file_name="xiangyin_records.csv",
        mime="text/csv",
        width="stretch",
    )
    if st.button("↺ 重置演示数据", width="stretch"):
        reset_demo()
        st.rerun()
    st.caption("演示数据保存在当前会话；刷新/重启后回到种子数据。正式版可接云数据库。")


# ---------------------------------------------------------------------------
# 5. 页面组件
# ---------------------------------------------------------------------------
def page_home() -> None:
    st.markdown(
        """
        <div class="hero">
          <div class="kicker">XIANGYIN · CHENGDU DIALECT</div>
          <h1>三分钟，留一句成都话。</h1>
          <p>面向本地年轻人的方言短句采集与发音标注工具：先录音，再写释义，标音由系统给候选、人工来确认。不是一本大词典，而是一条能持续运转的采集流水线。</p>
          <div style="margin-top:1rem;">
            <span class="tag">场景任务卡</span><span class="tag">自动质检</span>
            <span class="tag">双人复核</span><span class="tag">声音卡片</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    total = len(RECORDS)
    approved = sum(1 for r in RECORDS if r.get("status") == "已通过")
    speakers = len({r.get("speaker_id") for r in RECORDS if r.get("speaker_id")})
    scenes = len({r.get("scene") for r in RECORDS if r.get("scene")})
    avg_complete = sum(completeness(r) for r in RECORDS) / max(total, 1)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("已收录短句", f"{total}", help="演示数据 + 本次会话新提交")
    m2.metric("复核通过", f"{approved}", help="双人复核通过后才计入")
    m3.metric("参与发音人", f"{speakers}", help="匿名 ID 去重")
    m4.metric("条目完整度", f"{avg_complete:.0%}", help="8 个必填字段的平均完整度")
    st.caption(f"场景覆盖 {scenes}/8 · 当前为演示数据，正式采集目标为 300 条短句、约 600 条录音。")

    st.markdown('<div class="section-kicker">START HERE</div><h2 style="margin:.1rem 0 .7rem;">今天录哪一句？</h2>', unsafe_allow_html=True)
    cols = st.columns(4)
    for idx, (scene, meta) in enumerate(list(SCENES.items())[:4]):
        with cols[idx]:
            with st.container(border=True):
                st.markdown(f"### {meta['icon']} {scene}")
                st.caption(meta["prompts"][0])
                if st.button(f"录 {scene}", key=f"home_scene_{scene}", width="stretch"):
                    st.session_state.collect_scene = scene
                    go("采集一条")

    st.markdown('<div class="section-kicker">WHY IT MATTERS</div><h2 style="margin:.1rem 0 .7rem;">调研证据，不是拍脑袋</h2>', unsafe_allow_html=True)
    e1, e2, e3 = st.columns(3)
    with e1:
        st.markdown('<div class="card"><h3>8 人 · 半结构化访谈</h3><p>年轻人“会说不会写、标音靠猜”；专家愿意抽检，但不愿填长表。</p></div>', unsafe_allow_html=True)
    with e2:
        st.markdown('<div class="card"><h3>3 人 · 现场任务观察</h3><p>3 人都能录音，只有 1 人说清声调怎么标；平均 7.5 分钟/条，必填字段仅完成 2.1/6。</p></div>', unsafe_allow_html=True)
    with e3:
        st.markdown('<div class="card"><h3>30 条 · 模型小样本测试</h3><p>释义候选可用率 73.3%，声调候选仅 56.7%——所以模型只做“副驾驶”。</p></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-kicker">VALUE</div><h2 style="margin:.1rem 0 .7rem;">同一批数据，四个使用场景</h2>', unsafe_allow_html=True)
    v1, v2, v3, v4 = st.columns(4)
    values = [
        ("🏠 家庭声音档案", "邀请长辈录一句，生成家庭贡献页与声音明信片。"),
        ("🏫 校园/社区方言课", "8 场景 × 10 句教学卡，一键导出 PDF + 二维码音频。"),
        ("📍 城市声音名片", "餐饮、景点、文创扫码听地道表达。"),
        ("📊 研究与创作数据包", "CSV/JSON + 数据字典 + 署名规则。"),
    ]
    for col, (title, desc) in zip([v1, v2, v3, v4], values):
        with col:
            st.markdown(f'<div class="card"><h3>{title}</h3><p>{desc}</p></div>', unsafe_allow_html=True)

    st.info("先完成一条：选场景 → 录音 → 写释义 → 确认标音 → 提交复核。3 分钟就能走完。", icon="🎯")
    if st.button("开始采集第一条 →", type="primary"):
        go("采集一条")


def page_collect() -> None:
    st.markdown('<div class="section-kicker">COLLECT</div><h1 style="margin:.1rem 0 .2rem;">采集一条</h1>', unsafe_allow_html=True)
    st.caption("不需要先学国际音标。先录下来，能选就选，不会就交给复核。")

    # AI 候选回填：必须在 widget 实例化之前写入 session_state，
    # 否则 Streamlit 会报“cannot be modified after widget is instantiated”。
    pending = st.session_state.pop("pending_fill", None)
    if pending:
        for key, value in pending.items():
            st.session_state[key] = value

    left, right = st.columns([1.55, 1], gap="large")

    with left:
        st.markdown("#### 1. 选一个生活场景")
        scene_names = list(SCENES.keys())
        default_scene = st.session_state.collect_scene if st.session_state.collect_scene in scene_names else "餐饮"
        scene = st.selectbox("场景", scene_names, index=scene_names.index(default_scene), key="collect_scene_widget")
        st.session_state.collect_scene = scene
        prompts = SCENES[scene]["prompts"]
        prompt = st.selectbox("普通话提示句", prompts, key=f"collect_prompt_{scene}")

        st.markdown("#### 2. 录下来")
        st.caption("建议 1—15 秒，安静环境，手机离嘴 20—30 厘米。默认只录声音，不调用摄像头。")
        audio = st.audio_input("按住录音", sample_rate=16000, key="collect_audio")
        upload = st.file_uploader("或者上传已有录音（wav / mp3 / m4a）", type=["wav", "mp3", "m4a"], key="collect_upload")
        audio_bytes = None
        if audio is not None:
            audio_bytes = audio.getvalue()
        elif upload is not None:
            audio_bytes = upload.getvalue()
        duration = audio_duration(audio_bytes)
        if audio_bytes:
            st.audio(audio_bytes)
            st.caption(f"已获取音频 · 自动读取时长：{duration:.1f} 秒" if duration else "已获取音频 · 非 WAV 格式，时长需人工抽听")

        st.markdown("#### 3. 写下意思和读法")
        dialect_text = st.text_input("方言用字 / 谐音", key="collect_dialect", placeholder="例：巴适得板")
        homophone = st.text_input("普通话谐音（可选）", key="collect_homophone", placeholder="例：巴适得板")
        gloss = st.text_area("普通话释义 / 使用场景", key="collect_gloss", height=80,
                             placeholder="例：非常好、很舒服；常用于吃到好吃的、遇到舒服的事。")
        c1, c2 = st.columns(2)
        with c1:
            pinyin = st.text_input("成都话拼音（可后补）", key="collect_pinyin", placeholder="例：ba1 si4 de2 ban3")
        with c2:
            tone = st.selectbox("声调（可交给复核）", TONE_OPTIONS, key="collect_tone")

        ai_col, _ = st.columns([1, 1.4])
        with ai_col:
            ai_clicked = st.button("✨ 生成释义/标音候选", width="stretch")
        if ai_clicked:
            if not dialect_text.strip():
                st.warning("先写一下方言用字或谐音，再让 AI 给候选。")
            else:
                with st.spinner("正在查本地词典 / 请求模型…"):
                    result, source = ai_suggest(prompt, dialect_text)
                st.session_state.ai_result = result
                st.session_state.ai_source = source
                st.session_state.ai_for = f"{scene}|{prompt}|{dialect_text.strip()}"

        if st.session_state.get("ai_result") and st.session_state.get("ai_for") == f"{scene}|{prompt}|{dialect_text.strip()}":
            result = st.session_state.ai_result
            source = st.session_state.get("ai_source", "")
            st.info(f"候选来源：{source}。这是候选，不是标准答案；请人工确认后再提交。")
            st.json(result)
            if st.button("把候选填入表单", key="fill_ai"):
                ai_scene = result.get("scene", "")
                pending = {
                    "collect_gloss": result.get("gloss", "") or st.session_state.get("collect_gloss", ""),
                    "collect_pinyin": result.get("pinyin", "") or st.session_state.get("collect_pinyin", ""),
                    "collect_tone": result.get("tone", "不确定") if result.get("tone", "不确定") in TONE_OPTIONS else "不确定",
                }
                if ai_scene in SCENES:
                    pending["collect_scene"] = ai_scene
                    pending["collect_scene_widget"] = ai_scene
                st.session_state.pending_fill = pending
                st.rerun()

        st.markdown("#### 4. 说话人信息")
        s1, s2, s3 = st.columns(3)
        with s1:
            age_group = st.selectbox("年龄组", AGE_GROUPS, index=0)
        with s2:
            gender = st.selectbox("性别", GENDERS, index=0)
        with s3:
            hometown = st.text_input("籍贯 / 成长地", value="成都", placeholder="例：成都青羊")
        proficiency = st.select_slider("方言熟练度（自评）", options=PROFICIENCY, value="熟练")
        consent = st.checkbox("我同意这段录音用于方言研究与教学展示；可选择匿名。", value=False)
        anonymous = st.checkbox("匿名展示（推荐）", value=True)
        st.caption("不收集身份证号、精确住址和联系方式；提交后可在复核意见中申请撤回。")

    with right:
        score, issues = quality_check(audio_bytes, duration, dialect_text, gloss, pinyin, tone, consent)
        st.markdown("#### 提交前质检")
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:.3rem;">'
            f'<span class="muted">完整度 / 质量分</span>{quality_badge(score)}</div>'
            f'<div class="quality-track"><div class="quality-fill" style="width:{score}%;"></div></div>'
            f'<div style="font-size:1.8rem;font-weight:800;color:#1F3864;margin-top:.35rem;">{score}<span style="font-size:.85rem;color:#5B6575;"> / 100</span></div>',
            unsafe_allow_html=True,
        )
        if issues:
            st.warning("还需要：\n" + "\n".join(f"- {x}" for x in issues))
        else:
            st.success("质检通过，可以提交。")

        st.markdown("#### 这条记录会进入哪里？")
        st.markdown(
            '<div class="step"><div class="num">1</div><div class="txt">提交后进入“待复核”队列，不直接公开。</div></div>'
            '<div class="step"><div class="num">2</div><div class="txt">两名复核者独立确认；分歧由第三人/专家仲裁。</div></div>'
            '<div class="step"><div class="num">3</div><div class="txt">通过后生成唯一编号，可用于教学卡、声音卡片或研究导出。</div></div>',
            unsafe_allow_html=True,
        )

        ready = bool(audio_bytes and dialect_text.strip() and gloss.strip() and consent)
        if st.button("提交到待复核队列", type="primary", disabled=not ready, width="stretch"):
            next_num = len(RECORDS) + 1
            rid = f"CD-{next_num:04d}"
            speaker_id = f"SP-{next_num:03d}"
            rec = normalize_record({
                "id": rid,
                "scene": scene,
                "mandarin_prompt": prompt,
                "dialect_text": dialect_text.strip(),
                "homophone": homophone.strip(),
                "gloss": gloss.strip(),
                "pinyin": pinyin.strip(),
                "tone": tone,
                "speaker_id": speaker_id,
                "age_group": age_group,
                "gender": gender if not anonymous else "不便透露",
                "hometown": hometown.strip(),
                "proficiency": proficiency,
                "duration_sec": round(duration, 1),
                "quality_score": score,
                "status": "待复核",
                "reviews": 0,
                "reviewer": "",
                "note": "",
                "consent": "是",
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            st.session_state.records.append(rec)
            if audio_bytes:
                st.session_state.audio_bank[rid] = audio_bytes
            st.session_state.last_submission = rec
            st.success(f"已提交：{rid}。已进入待复核队列。")
            st.toast("提交成功，去试试复核或声音卡片吧。")
            st.rerun()

        if st.session_state.get("last_submission"):
            rec = st.session_state.last_submission
            st.markdown(
                f'<div class="cert"><div class="id">CONTRIBUTION · {esc(rec["id"])}</div>'
                f'<div style="font-size:1.15rem;font-weight:700;color:#1F3864;margin:.35rem 0;">“{esc(rec["dialect_text"])}”</div>'
                f'<div class="muted">已收录为待复核记录 · {esc(rec["created_at"])} · 场景：{esc(rec["scene"])}</div>'
                f'<div class="small" style="margin-top:.5rem;">贡献凭证：你的声音将被匿名归档，复核通过后可用于教学与展示。</div></div>',
                unsafe_allow_html=True,
            )


def page_review() -> None:
    st.markdown('<div class="section-kicker">REVIEW</div><h1 style="margin:.1rem 0 .2rem;">复核队列</h1>', unsafe_allow_html=True)
    st.caption("模拟“双人独立复核”：同一记录累计 2 次通过才进入已通过；有分歧则打回修改。")

    queue = [r for r in RECORDS if r.get("status") in ("待复核", "需修改")]
    if not queue:
        st.success("当前没有待复核记录。")
        return

    status_filter = st.radio("筛选", ["全部待处理", "待复核", "需修改"], horizontal=True)
    filtered = queue if status_filter == "全部待处理" else [r for r in queue if r.get("status") == status_filter]
    if not filtered:
        st.info("这个筛选下没有记录。")
        return

    options = {f"{r['id']} · {r['scene']} · {r['dialect_text']}（{r['status']}）": r for r in filtered}
    selected_label = st.selectbox("选择一条记录", list(options.keys()))
    rec = options[selected_label]

    left, right = st.columns([1.6, 1], gap="large")
    with left:
        st.markdown(
            f'<div class="card"><h3>{esc(rec["dialect_text"])}</h3>'
            f'<p><b>普通话提示：</b>{esc(rec["mandarin_prompt"])}</p>'
            f'<p><b>释义：</b>{esc(rec["gloss"]) or "（缺失）"}</p>'
            f'<p><b>拼音：</b>{esc(rec["pinyin"]) or "（缺失）"} &nbsp;·&nbsp; <b>声调：</b>{esc(rec["tone"]) or "（缺失）"}</p>'
            f'<p><b>发音人：</b>{esc(rec["speaker_id"])} · {esc(rec["age_group"])} · {esc(rec["hometown"])} · {esc(rec["proficiency"])}</p>'
            f'<p><b>场景：</b>{esc(rec["scene"])} &nbsp;·&nbsp; <b>质量分：</b>{rec["quality_score"]} &nbsp;·&nbsp; {status_badge(rec["status"])}</p></div>',
            unsafe_allow_html=True,
        )
        audio_data = st.session_state.audio_bank.get(rec["id"])
        if audio_data:
            st.audio(audio_data)
        else:
            st.info("种子数据没有音频文件；新采集的记录在这里可以回听。")
        if rec.get("note"):
            st.caption(f"上一轮意见：{rec['note']}")

        st.markdown("#### AI / 词典候选")
        if st.button("生成候选（本地词典优先）", key="review_ai"):
            result, source = ai_suggest(rec["mandarin_prompt"], rec["dialect_text"])
            if result:
                st.info(f"来源：{source}")
                st.json(result)
            else:
                st.warning(source)

    with right:
        st.markdown("#### 复核结论")
        reviewer = st.selectbox("复核人", ["复核员 A", "复核员 B", "专家仲裁"])
        decision = st.radio("结论", ["通过", "需修改"], horizontal=True)
        note = st.text_area("复核意见", placeholder="例：释义可接受；声调建议改为 213。")
        st.caption(f"双人复核进度：{rec['reviews']}/2")
        st.progress(min(rec["reviews"] / 2, 1.0))
        if st.button("提交复核", type="primary", width="stretch"):
            if decision == "通过":
                rec["reviews"] = _as_int(rec.get("reviews")) + 1
                rec["status"] = "已通过" if rec["reviews"] >= 2 else "待复核"
            else:
                rec["status"] = "需修改"
                # 退回后重新累计，避免“1 次旧通过 + 1 次新通过”被误判为双人通过
                rec["reviews"] = 0
            rec["reviewer"] = reviewer
            rec["note"] = note.strip()
            st.toast(f"{rec['id']} 已更新为：{rec['status']}")
            st.rerun()


def page_explore() -> None:
    st.markdown('<div class="section-kicker">EXPLORE</div><h1 style="margin:.1rem 0 .2rem;">数据浏览</h1>', unsafe_allow_html=True)
    st.caption("按场景、状态和关键词筛选；所有字段都可以导出为 CSV，供进一步分析。")

    df = records_df(RECORDS)
    if df.empty:
        st.info("还没有数据。")
        return

    c1, c2, c3 = st.columns([1.3, 1.3, 1.6])
    with c1:
        scene_filter = st.multiselect("场景", sorted(df["scene"].unique()), default=sorted(df["scene"].unique()))
    with c2:
        status_filter = st.multiselect("状态", STATUSES, default=STATUSES)
    with c3:
        keyword = st.text_input("搜索方言 / 释义 / 拼音", placeholder="例：巴适")

    view = df[df["scene"].isin(scene_filter) & df["status"].isin(status_filter)].copy()
    if keyword.strip():
        kw = keyword.strip()
        mask = (
            view["dialect_text"].str.contains(kw, na=False)
            | view["gloss"].str.contains(kw, na=False)
            | view["pinyin"].str.contains(kw, na=False)
        )
        view = view[mask]

    m1, m2, m3 = st.columns(3)
    m1.metric("筛选结果", len(view))
    m2.metric("平均质量分", f"{view['quality_score'].mean():.0f}" if len(view) else "—")
    m3.metric("平均完整度", f"{sum(completeness(r) for r in view.to_dict('records')) / max(len(view), 1):.0%}")

    show_cols = ["id", "scene", "dialect_text", "gloss", "pinyin", "tone", "speaker_id", "quality_score", "status", "reviews", "created_at"]
    st.dataframe(view[show_cols], hide_index=True, width="stretch", height=420)

    c4, c5 = st.columns(2)
    with c4:
        st.markdown("##### 场景分布")
        st.bar_chart(view["scene"].value_counts())
    with c5:
        st.markdown("##### 状态分布")
        st.bar_chart(view["status"].value_counts())

    st.download_button(
        "⬇️ 导出筛选结果 CSV",
        data=view.to_csv(index=False).encode("utf-8-sig"),
        file_name="xiangyin_filtered.csv",
        mime="text/csv",
    )

    with st.expander("数据字典（关键字段）"):
        schema = pd.DataFrame([
            ["sentence_id / id", "唯一编号", "CD-0001"],
            ["scene", "场景", "餐饮 / 问候 / 天气…"],
            ["mandarin_prompt", "普通话提示句", "这个好好吃"],
            ["dialect_text", "方言用字或俗字", "巴适得板"],
            ["homophone", "普通话谐音", "巴适得板"],
            ["gloss", "普通话释义", "非常好、很舒服"],
            ["pinyin", "成都话拼音候选", "ba1 si4 de2 ban3"],
            ["tone", "调类/调值", "阴平/55"],
            ["speaker_id", "匿名说话人 ID", "SP-003"],
            ["quality_score", "自动质检分", "0—100"],
            ["status", "复核状态", "待复核 / 已通过 / 需修改"],
            ["reviews", "已通过复核次数", "0—2"],
            ["consent", "知情同意", "是 / 否"],
        ], columns=["字段", "说明", "示例"])
        st.dataframe(schema, hide_index=True, width="stretch")


def page_eval() -> None:
    st.markdown('<div class="section-kicker">EVALUATE</div><h1 style="margin:.1rem 0 .2rem;">评估看板</h1>', unsafe_allow_html=True)
    st.caption("把“数据能不能用、标注可不可信、用户用不用得下去、值不值得继续投入”放在同一页。")

    total = len(RECORDS)
    if total == 0:
        st.info("还没有数据。")
        return
    complete_avg = sum(completeness(r) for r in RECORDS) / total
    valid_rate = sum(1 for r in RECORDS if r["quality_score"] >= 60) / total
    approved_rate = sum(1 for r in RECORDS if r["status"] == "已通过") / total
    tone_rate = sum(1 for r in RECORDS if r["tone"] and r["tone"] != "不确定") / total
    scene_cov = len({r["scene"] for r in RECORDS if r["scene"]}) / 8

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("条目完整度", f"{complete_avg:.0%}", help="8 个必填字段")
    m2.metric("有效录音率", f"{valid_rate:.0%}", help="质量分≥60 视为有效")
    m3.metric("复核通过率", f"{approved_rate:.0%}")
    m4.metric("场景覆盖", f"{scene_cov:.0%}", help="目标 8 类")

    st.markdown("#### 实验指标录入")
    st.caption("κ、SUS、成本、复用率需要你在真实测试后填写；下面默认值是演示占位，答辩时请替换。")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kappa = st.slider("声调一致性 κ", 0.0, 1.0, 0.78, 0.01)
    with c2:
        sus = st.slider("SUS 可用性", 0, 100, 78)
    with c3:
        budget = st.number_input("现金成本（元）", 0, 5000, 500, 50)
    with c4:
        reuse = st.slider("数据复用率（%）", 0, 100, 32)

    recommend = st.slider("发音人推荐意愿（%）", 0, 100, 65)
    cost_per = budget / max(total, 1)

    rows = [
        ["数据质量", "条目完整度", f"{complete_avg:.0%}", "≥90%", "通过" if complete_avg >= .9 else "未达标"],
        ["数据质量", "有效录音率", f"{valid_rate:.0%}", "≥85%", "通过" if valid_rate >= .85 else "未达标"],
        ["数据质量", "场景覆盖", f"{scene_cov:.0%}", "100%", "通过" if scene_cov >= 1 else "未达标"],
        ["标注质量", "声调一致性 κ", f"{kappa:.2f}", "≥0.75", "通过" if kappa >= .75 else "未达标"],
        ["标注质量", "声调标注率", f"{tone_rate:.0%}", "≥80%", "通过" if tone_rate >= .8 else "未达标"],
        ["体验效率", "SUS", f"{sus:.0f}", "≥75", "通过" if sus >= 75 else "未达标"],
        ["应用价值", "单条有效数据成本", f"¥{cost_per:.2f}", "≤¥1.5", "通过" if cost_per <= 1.5 else "未达标"],
        ["应用价值", "数据复用率", f"{reuse}%", "≥30%", "通过" if reuse >= 30 else "未达标"],
        ["应用价值", "推荐意愿", f"{recommend}%", "≥60%", "通过" if recommend >= 60 else "未达标"],
    ]
    result_df = pd.DataFrame(rows, columns=["类别", "指标", "当前值", "目标", "结论"])

    def _paint(v: str) -> str:
        return "color: #1E6B3A; font-weight: 700;" if v == "通过" else "color: #A34E0B; font-weight: 700;"

    st.dataframe(
        result_df.style.map(_paint, subset=["结论"]),
        hide_index=True,
        width="stretch",
    )

    c5, c6 = st.columns(2)
    with c5:
        st.markdown("##### 质量分分布")
        bins = pd.cut([r["quality_score"] for r in RECORDS], bins=[0, 59, 79, 100], labels=["<60", "60—79", "80—100"])
        st.bar_chart(pd.Series(bins).value_counts().sort_index())
    with c6:
        st.markdown("##### 复核状态")
        st.bar_chart(pd.Series([r["status"] for r in RECORDS]).value_counts())

    st.warning("注意：本页的 κ、SUS、成本、复用率是演示输入，不是系统真实测量值；正式报告请用标注实验、SUS 问卷和财务记录替换。")


def page_card() -> None:
    st.markdown('<div class="section-kicker">SOUND CARD</div><h1 style="margin:.1rem 0 .2rem;">声音卡片</h1>', unsafe_allow_html=True)
    st.caption("把一条已复核的方言短句变成可分享的卡片：文字、拼音、释义、二维码，一次采集，多处使用。")

    candidates = [r for r in RECORDS if r.get("status") == "已通过"] or RECORDS
    if not candidates:
        st.info("还没有可用的记录。")
        return
    options = {f"{r['id']} · {r['dialect_text']}（{r['scene']}）": r for r in candidates}
    selected = st.selectbox("选择一条已通过记录", list(options.keys()))
    rec = options[selected]
    dedication = st.text_input("赠言 / 署名（可选）", placeholder="例：给外婆的声音明信片")

    card_text = f"乡音拾句｜{rec['dialect_text']}｜{rec['gloss']}｜{rec['pinyin']}"
    qr_bytes = None
    if qrcode is not None:
        qr = qrcode.QRCode(box_size=4, border=2)
        qr.add_data(card_text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#1F3864", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        qr_bytes = buf.getvalue()

    left, right = st.columns([1.7, 1], gap="large")
    with left:
        st.markdown(
            f'<div class="sound-card">'
            f'<div class="sound-scene">{esc(rec["scene"])} · 成都话</div>'
            f'<div class="sound-dialect">{esc(rec["dialect_text"])}</div>'
            f'<div class="sound-pinyin">{esc(rec["pinyin"])}　{esc(rec["tone"])}</div>'
            f'<div class="sound-gloss">{esc(rec["gloss"])}</div>'
            f'<div class="sound-meta">发音人 {esc(rec["speaker_id"])} · {esc(rec["hometown"])} · 已复核</div>'
            f'<div class="sound-meta">{esc(dedication)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        audio_data = st.session_state.audio_bank.get(rec["id"])
        if audio_data:
            st.audio(audio_data)
        else:
            st.caption("种子记录没有音频；新采集并复核的记录会在这里播放。")

    with right:
        if qr_bytes:
            st.image(qr_bytes, caption="扫码查看这条方言记录", width=200)
            st.download_button("⬇️ 下载二维码 PNG", data=qr_bytes, file_name=f"{rec['id']}_qr.png", mime="image/png")
        else:
            st.info("未安装 qrcode，二维码不可用。")

        html_doc = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{esc(rec['dialect_text'])} · 乡音拾句</title>
<style>
body{{margin:0;background:#F6F8FC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Microsoft YaHei',sans-serif;display:flex;justify-content:center;padding:40px;}}
.card{{background:#FFFDF8;border:1px solid #E8D5BF;border-radius:24px;padding:40px;max-width:520px;box-shadow:0 18px 50px rgba(31,56,100,.12);}}
.scene{{color:#C55A11;font-size:12px;letter-spacing:2px;font-weight:700;}}
.dialect{{color:#1F3864;font-size:42px;font-weight:800;margin:12px 0 6px;}}
.pinyin{{color:#2E5C8A;font-size:16px;}}
.gloss{{color:#333;font-size:17px;margin-top:18px;line-height:1.6;}}
.meta{{color:#5B6575;font-size:12px;margin-top:24px;}}
img{{margin-top:22px;width:180px;height:180px;}}
</style></head><body><div class="card">
<div class="scene">{esc(rec['scene'])} · 成都话</div>
<div class="dialect">{esc(rec['dialect_text'])}</div>
<div class="pinyin">{esc(rec['pinyin'])}　{esc(rec['tone'])}</div>
<div class="gloss">{esc(rec['gloss'])}</div>
<div class="meta">发音人 {esc(rec['speaker_id'])} · {esc(rec['hometown'])} · 已复核</div>
<div class="meta">{esc(dedication)}</div>
{'<img src="data:image/png;base64,' + base64.b64encode(qr_bytes).decode() + '" alt="QR">' if qr_bytes else ''}
</div></body></html>"""
        st.download_button("⬇️ 下载卡片 HTML", data=html_doc.encode("utf-8"), file_name=f"{rec['id']}_card.html", mime="text/html")


def page_practice() -> None:
    st.markdown('<div class="section-kicker">PRACTICE</div><h1 style="margin:.1rem 0 .2rem;">方言练习</h1>', unsafe_allow_html=True)
    st.caption("用「已通过」的记录出题：看方言选意思，或看意思猜方言。答对计分，看看你能连对几道。")

    bank = [r for r in RECORDS if r.get("status") == "已通过"
            and str(r.get("dialect_text", "")).strip()
            and str(r.get("gloss", "")).strip()]
    if len(bank) < 4:
        st.info("练习需要至少 4 条「已通过」且方言、释义都齐全的记录。先在「复核队列」里多通过几条吧。")
        return

    mode = st.radio("练习模式", ["看方言选意思", "看意思猜方言"], horizontal=True)

    key = "practice_state"
    if key not in st.session_state or st.session_state[key].get("mode") != mode:
        st.session_state[key] = {"mode": mode, "score": 0, "total": 0, "q": None, "answered": False}
    state = st.session_state[key]

    def new_question() -> dict[str, Any]:
        correct = random.choice(bank)
        others = [r for r in bank if r.get("id") != correct.get("id")]
        distractors = random.sample(others, min(3, len(others)))
        if mode == "看方言选意思":
            label = "这句成都话是什么意思？"
            hint = f"提示：场景「{correct['scene']}」"
            prompt = correct["dialect_text"]
            answer = correct["gloss"]
            wrongs = [r["gloss"] for r in distractors]
        else:
            label = "这个意思，成都话怎么说？"
            hint = ""
            prompt = correct["gloss"]
            answer = correct["dialect_text"]
            wrongs = [r["dialect_text"] for r in distractors]
        wrongs = [w for w in wrongs if w and w != answer]
        options = [answer] + wrongs[:3]
        random.shuffle(options)
        return {"label": label, "hint": hint, "prompt": prompt,
                "answer": answer, "options": options, "record": correct}

    if state["q"] is None:
        state["q"] = new_question()

    q = state["q"]

    c1, c2, c3 = st.columns(3)
    c1.metric("已答", f"{state['total']} 题")
    c2.metric("答对", f"{state['score']} 题")
    c3.metric("正确率", f"{state['score'] / state['total']:.0%}" if state["total"] else "—")

    st.markdown(f"#### {q['label']}")
    st.markdown(
        f'<div style="font-size:1.7rem;font-weight:800;color:#1F3864;margin:.2rem 0 .6rem;">「{esc(q["prompt"])}」</div>',
        unsafe_allow_html=True,
    )
    if q["hint"]:
        st.caption(q["hint"])

    if not state["answered"]:
        choice = st.radio("选择答案", q["options"], key=f"practice_choice_{state['total']}",
                          index=None, label_visibility="collapsed")
        if st.button("提交答案", type="primary", width="stretch", disabled=choice is None):
            state["total"] += 1
            state["last_correct"] = (choice == q["answer"])
            if state["last_correct"]:
                state["score"] += 1
            state["answered"] = True
            st.rerun()
    else:
        rec = q["record"]
        if state.get("last_correct"):
            st.success("✅ 答对了！")
        else:
            st.error(f"❌ 正确答案是「{q['answer']}」")
        st.markdown(
            f'<div class="card"><h3>{esc(rec["dialect_text"])}</h3>'
            f'<p><b>释义：</b>{esc(rec["gloss"])}</p>'
            f'<p><b>拼音：</b>{esc(rec["pinyin"])} &nbsp;·&nbsp; <b>声调：</b>{esc(rec["tone"])}</p>'
            f'<p><b>场景：</b>{esc(rec["scene"])}</p></div>',
            unsafe_allow_html=True,
        )
        b1, b2 = st.columns(2)
        with b1:
            if st.button("下一题 →", type="primary", width="stretch"):
                state["q"] = None
                state["answered"] = False
                st.rerun()
        with b2:
            if st.button("重新开始", width="stretch"):
                state.update({"score": 0, "total": 0, "q": None, "answered": False})
                st.rerun()


def page_about() -> None:
    st.markdown('<div class="section-kicker">ABOUT</div><h1 style="margin:.1rem 0 .2rem;">关于项目</h1>', unsafe_allow_html=True)
    st.caption("“乡音拾句”是开题报告的产品原型：不是大词典，而是面向普通年轻人的轻量采集入口。")

    c1, c2 = st.columns([1.4, 1], gap="large")
    with c1:
        st.markdown("#### 设计逻辑")
        st.markdown(
            '<div class="step"><div class="num">1</div><div class="txt"><b>先录后写：</b>录音是低门槛动作，先让用户把声音留下来。</div></div>'
            '<div class="step"><div class="num">2</div><div class="txt"><b>能选不填：</b>拼音、IPA、声调都给候选，不会就点“交给复核”。</div></div>'
            '<div class="step"><div class="num">3</div><div class="txt"><b>双人复核：</b>同一记录累计 2 次通过才算“已通过”，降低单人主观性。</div></div>'
            '<div class="step"><div class="num">4</div><div class="txt"><b>一次采集，多处使用：</b>教学卡、声音卡片、研究数据包共享同一套字段。</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown("#### 成本与价值")
        cost = pd.DataFrame([
            ["采集规模", "150 核心句 × 3 人 + 150 社区句 = 600 条"],
            ["核心发音人", "20 人（远程为主）"],
            ["现金预算", "330—640 元；单条约 0.55—1.07 元"],
            ["价值场景", "家庭声音档案 / 方言课 / 城市名片 / 数据包"],
        ], columns=["项目", "低成本方案"])
        st.dataframe(cost, hide_index=True, width="stretch")

    with c2:
        st.markdown("#### 密钥与部署")
        st.code(
            "# 本地 .env\nDEEPSEEK_API_KEY=sk-...\n\n"
            "# 云端 Secrets\nDEEPSEEK_API_KEY = \"sk-...\"",
            language="bash",
        )
        st.caption("同一份代码：本地读 .env，云端读 st.secrets；未配置时 AI 自动降级为本地词典。")
        st.markdown("#### 部署三步")
        st.code(
            "pip install -r requirements.txt\n"
            "streamlit run app.py\n"
            "# push 到 GitHub 后，在 share.streamlit.io 选 app.py",
            language="bash",
        )
        st.caption("Streamlit Cloud 免费版闲置会休眠，演示前先预热。")

    with st.expander("数据字段与限制"):
        st.markdown(
            "- 演示数据保存在当前会话，刷新/重启会回到 `data/seed_records.csv`；正式版应接云数据库。\n"
            "- 音频只在新采集的会话内保存；种子数据没有音频文件，便于仓库轻量。\n"
            "- 语音识别、IPA 自动标注没有接入，当前只给拼音/声调候选；这是有意的边界。\n"
            "- 不收集身份证号、精确住址和联系方式；真实采集需补知情同意与撤回流程。"
        )

    st.warning("这是一份课程原型，不是正式上线的方言档案系统；引用数据前请确认同意书与复核状态。")


# ---------------------------------------------------------------------------
# 6. 路由
# ---------------------------------------------------------------------------
PAGE_FUNCS = {
    "首页": page_home,
    "采集一条": page_collect,
    "复核队列": page_review,
    "数据浏览": page_explore,
    "评估看板": page_eval,
    "声音卡片": page_card,
    "练习": page_practice,
    "关于项目": page_about,
}
PAGE_FUNCS[st.session_state.page]()
