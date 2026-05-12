# 📊 项目汇报 PPT 大纲

## 每周文献 Agent 系统 —— 从 PTDB RAG 系统迁移到 AI Agent 文献学习助手

---

## 一、项目背景与动机（为什么做）

### 1.1 原始项目：PTDB RAG Agent（植物转运蛋白问答系统）

PTDB（Plant Transporter Database）是一个植物转运蛋白知识库，原始项目围绕它构建了一个 **RAG（检索增强生成）问答系统**：

```
用户输入蛋白 symbol（如 OsAAP3）
    ↓
PTDB API 获取该蛋白的 DOI 文献列表
    ↓
向量库 (ChromaDB) 中按 DOI 检索文献片段
    ↓
BM25 关键词检索 + BGE Reranker 重排序
    ↓
LLM (Qwen3-32B) 基于检索结果生成学术回答
    ↓
流式输出回答 + References 来源 + 引导问题
```

**核心文件对应：**

| PTDB 项目文件 | 功能 |
|---|---|
| `app.py` | Flask 主服务，路由编排（symbol_chat / index_chat / tccode_chat / normal_chat） |
| `src/service/rag.py` | 核心检索逻辑：`rewrite_queries()` → `fetch_dois_by_symbol()` → 向量检索 → BM25 → `reranker` → `generate_final_answer()` |
| `src/service/normal_rag.py` | 通用问答：实体抽取 `extract_query_entities()` + RAG + 缓存 |
| `relationship.json` | 知识图谱存储（蛋白关系数据） |
| `database/vdb/` | ChromaDB 向量数据库 |
| `front/` | 前端问答页面 |

### 1.2 为什么迁移到"每周文献 Agent"？

PTDB 项目的模式非常好，但有两个局限：
1. **领域固定**——只能查植物转运蛋白文献，无法泛化
2. **被动回答**——用户提问才能回答，不能主动推荐和学习

**迁移目标：** 把 PTDB 的多 Agent 协作模式复用到 **AI Agent / LLM 领域**，构建一个 **主动推荐 + 智能解读 + 知识测评** 的研究生学习助手。

---

## 二、项目目标（要做什么）

构建一个 **6 Agent 协作的每周文献学习系统**，为 AI/Agent 方向的研究生提供：

1. **📰 自动文献获取** —— 每周从 Semantic Scholar、arXiv 抓取最新论文
2. **🧠 智能文献解读** —— LLM 逐篇解读，提取方法、架构、创新点
3. **🔍 知识薄弱点分析** —— 分析用户的知识体系，识别盲区
4. **📋 个性化学习建议** —— 推荐课程、项目、阅读计划
5. **📊 报告生成** —— 汇总为完整周报
6. **📝 真实知识测评** —— 通过问答/对话真实评估水平，生成可编辑可下载的薄弱点清单

---

## 三、实现过程（核心重点：PTDB → 文献 Agent 的技术映射）

### 3.1 系统架构总览

```
┌─────────────────────────────────────────────────────────────┐
│                   每周文献 Agent 系统                          │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ Agent 1  │→ │ Agent 2  │→ │ Agent 3  │→ │ Agent 4  │   │
│  │ 文献获取  │  │ 文献解读  │  │ 知识分析  │  │ 学习建议  │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
│       │                            ↑              │         │
│       │              ┌──────────┐  │              ↓         │
│       │              │ Agent 6  │  │       ┌──────────┐    │
│       │              │ 知识测评  │──┘       │ Agent 5  │    │
│       │              └──────────┘          │ 报告生成  │    │
│       │                                    └──────────┘    │
│       ↓                                                    │
│  Semantic Scholar    对应 PTDB 项目：                        │
│  arXiv API           PTDB REST API                         │
│                      (fetch_tc_symbol_doi_info)             │
│                                                             │
│  Flask + 前端         对应 PTDB 项目：                        │
│  (白底清晰界面)        Flask + front/ HTML 页面               │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 逐 Agent 的技术映射（PTDB → 文献 Agent）

---

#### Agent 1：文献获取 Agent

| | PTDB 原始项目 | 文献 Agent 系统 |
|---|---|---|
| **数据源** | PTDB REST API<br>`fetch_tc_symbol_doi_info(symbol)`<br>`fetch_dois_by_symbol(symbol)` | Semantic Scholar API<br>arXiv API |
| **检索方式** | 根据 protein symbol 获取 DOI 列表 | 根据 research interests 关键词搜索论文 |
| **降级策略** | 无 DOI 时返回错误提示 | 无新文献时 fallback 到经典高引论文 |
| **去重** | `dedupe_preserve_order()` | `dedupe_papers()` (相同逻辑) |

**核心代码映射：**
```python
# PTDB: rag.py
def fetch_dois_by_symbol(symbol):
    resp = requests.get("PTDB_API/get_doi_by_symbol", params={"insymbol": symbol})
    return dedupe_preserve_order(dois)

# 文献 Agent: academic_api.py
def fetch_semantic_scholar(topic):
    resp = requests.get("SemanticScholar_API/paper/search", params={"query": topic})
    return papers
```

---

#### Agent 2：文献解读 Agent

| | PTDB 原始项目 | 文献 Agent 系统 |
|---|---|---|
| **核心功能** | `docRetrieval()` → 向量检索 + Reranker + `generate_final_answer()` | LLM 逐篇解读，输出结构化 JSON |
| **RAG 检索** | 向量检索 + BM25 + BGE Reranker 三路召回 | 不做 RAG，直接让 LLM 解读摘要 |
| **LLM 调用** | `_call_qwen()` / Qwen3-32B 生成学术回答 | `call_llm_json()` / GLM-4-flash 解读论文 |
| **输出格式** | 流式文本 + References + 引导问题 | 结构化 JSON（summary, methods, findings...） |

**核心代码映射：**
```python
# PTDB: rag.py — generate_final_answer()
resp = client.chat.completions.create(model="qwen3-32b", messages=[...])
return resp.choices[0].message.content

# 文献 Agent: interpret_agent.py — interpret_paper()
result = call_llm_json([
    {"role": "system", "content": "你是AI Agent和LLM领域资深研究专家"},
    {"role": "user", "content": prompt}  # prompt 包含论文标题+摘要
])
# 返回: {summary, methods, architecture, key_findings, difficulty, prerequisites...}
```

**解读维度（新增字段，针对 AI/Agent 方向）：**
- `methods`：核心技术方法（ReAct、CoT、RAG、Fine-tuning 等）
- `architecture`：系统架构设计（Multi-Agent、Tool-Use 流程等）
- `datasets_benchmarks`：使用的数据集（HotpotQA、HumanEval 等）
- `hot_topics`：相关热门研究方向
- `prerequisites`：前置知识要求

---

#### Agent 3：知识分析 Agent

| | PTDB 原始项目 | 文献 Agent 系统 |
|---|---|---|
| **实体抽取** | `extract_query_entities()`<br>从问题中抽取 symbol、TC code | 从文献解读中收集 methods、prerequisites |
| **知识存储** | `relationship.json`<br>蛋白关系图谱 | `knowledge_profile.json`<br>知识掌握档案（按周存储） |
| **分析维度** | 蛋白结构、底物、定位、家族 | LLM 基础、Agent 技术、工程实践 三大维度 |

**知识维度覆盖（15 项）：**

| 类别 | 维度 |
|---|---|
| LLM 基础 | Transformer 架构、注意力机制、LLM 微调与训练、RLHF/对齐 |
| Agent 技术 | RAG、Agent 框架设计、工具调用、多 Agent 协作、推理能力 |
| 工程实践 | Prompt Engineering、向量数据库、LangChain/LlamaIndex、模型部署、代码生成、LLM 评测 |

---

#### Agent 4：学习建议 Agent

| | PTDB 原始项目 | 文献 Agent 系统 |
|---|---|---|
| **建议生成** | `generate_guiding_suggestions()`<br>生成后续追问建议 | 生成完整学习路线 |
| **链接生成** | `_build_reference_summary_suggestions()`<br>PTDB 页面跳转链接 | 课程资源库（15 个分类） |

**课程资源库示例：**
- Transformer → Stanford CS224N、HuggingFace NLP Course
- Agent 框架 → LangChain、LlamaIndex、AutoGen、CrewAI 文档
- Prompt Engineering → DAIR.AI Prompt Engineering Guide
- 微调 → HuggingFace PEFT/LoRA、Unsloth
- 部署 → vLLM、Ollama、TGI

---

#### Agent 5：报告生成 Agent

| | PTDB 原始项目 | 文献 Agent 系统 |
|---|---|---|
| **输出格式** | 流式文本回答 + References Source | Markdown 格式完整周报 |
| **结果保存** | `normal_cache.json` / `index_cache.json` | `data/reports/week_YYYY_WNN.md` |
| **前端展示** | 流式逐字输出 | 按 Agent 分区展示 + 报告弹窗 |

---

#### Agent 6：知识测评 Agent（新增，PTDB 无对应）

这是文献 Agent 系统的创新点——**通过真实测评获取薄弱点，而不是让 LLM 猜测**。

**两种测评模式：**

**模式一：问答测评**
```
系统生成 12 道题（覆盖 12 个知识维度）
    ↓
用户逐题回答
    ↓
LLM 评分（0-100 分），标记 熟练/一般/薄弱/不会
    ↓
汇总生成薄弱点清单
```

**模式二：对话测评**
```
用户和 AI 导师自由对话
    ↓
LLM 从对话中实时识别知识盲区
    ↓
自动记录薄弱点
    ↓
随时生成清单
```

**清单功能：**
- 📊 维度总览：15 个知识维度颜色标记
- ✏️ 在线编辑：遗漏要点、学习建议、备注可修改
- 💾 保存到服务器
- ⬇️ 下载 Markdown / JSON 到本地

---

### 3.3 主编排流程（对应 PTDB 的 `app.py` 路由编排）

**PTDB 的编排方式：**
```python
# app.py — 用户提问 → 路由分发 → 检索 → 生成
@app.route('/api/symbol/chat', methods=['POST'])
def symbol_chat():
    answer = docRetrieval(question, relationship, symbol)  # 单次调用
    return stream(answer)
```

**文献 Agent 的编排方式：**
```python
# pipeline.py — 5 步流水线串联
def run_weekly_pipeline(user_profile):
    papers = fetch_weekly_papers(topics)           # Agent 1
    interpretations = batch_interpret(papers)       # Agent 2
    knowledge_gaps = analyze_knowledge_gaps(...)    # Agent 3
    advice = generate_advice(knowledge_gaps)        # Agent 4
    report = generate_report(papers, interpretations, knowledge_gaps, advice)  # Agent 5
    return report
```

---

### 3.4 技术栈对比

| | PTDB 项目 | 文献 Agent 项目 |
|---|---|---|
| **后端框架** | Flask | Flask |
| **LLM** | Qwen3-32B (阿里通义) | GLM-4-flash (智谱) |
| **向量数据库** | ChromaDB (本地持久化) | 无（直接用摘要） |
| **Embedding** | BGE-large (本地 GPU) | 无 |
| **Reranker** | BGE-reranker-large (本地 GPU) | 无（LLM 直接排序） |
| **学术 API** | PTDB REST API | Semantic Scholar + arXiv |
| **前端** | 原生 HTML/JS/CSS | 原生 HTML/JS/CSS |
| **知识存储** | relationship.json | knowledge_profile.json + checklist JSON |
| **缓存** | normal_cache / index_cache / symbol_cache | 报告文件 (Markdown) |

---

## 四、系统界面与结果展示

### 4.1 首页 — 5 Agent 角色展示

首页清晰展示 5 个 Agent 的角色、功能和产出：

```
📰 Agent 1 文献获取  →  🧠 Agent 2 文献解读  →  🔍 Agent 3 知识分析  →  📋 Agent 4 学习建议  →  📊 Agent 5 报告生成
```

点击「开始本周分析」后，结果按 Agent 分区显示：
- **Agent 1 区域**：获取到的论文列表（标题、来源、引用数、摘要）
- **Agent 2 区域**：每篇论文的解读（方法、架构、难度、关键发现、前置知识）
- **Agent 3 区域**：知识掌握度标签 + 三类薄弱点（LLM基础/Agent技术/工程实践）
- **Agent 4 区域**：阅读节奏、推荐课程、阅读计划表、练手项目
- **Agent 5 区域**：完整 Markdown 周报

### 4.2 知识测评页

- **模式一**：12 道题逐题作答 → 实时评分 → 生成薄弱点清单
- **模式二**：和 AI 导师对话 → 自动识别盲区 → 生成清单
- **清单**：可编辑、可保存、可下载（Markdown/JSON）

### 4.3 文献浏览页

- 支持自定义关键词搜索
- 每篇论文可点击「解读」查看 Agent 2 的深度分析

### 4.4 历史报告页

- 查看所有历史周报
- 弹窗展示完整 Markdown 报告

---

## 五、项目总结

### 5.1 核心创新点

1. **多 Agent 协作模式迁移**：将 PTDB 的 RAG Agent 架构成功迁移到通用文献学习领域
2. **真实知识测评**：不只是"猜"薄弱点，而是通过问答和对话真实评估
3. **用户可控的薄弱点管理**：清单可编辑、可下载、可持久化
4. **每个 Agent 的结果透明展示**：用户清楚知道每个 Agent 做了什么、产出了什么

### 5.2 项目文件清单

```
weekly-literature-agent/
├── config.yaml                          # 用户配置（研究兴趣、LLM 模型）
├── run.py                               # 启动入口
├── requirements.txt                     # 依赖
├── backend/
│   ├── app.py                           # Flask 应用工厂
│   ├── config.py                        # 配置管理
│   ├── agents/
│   │   ├── fetch_agent.py               # Agent 1: 文献获取
│   │   ├── interpret_agent.py           # Agent 2: 文献解读
│   │   ├── knowledge_agent.py           # Agent 3: 知识分析
│   │   ├── advisor_agent.py             # Agent 4: 学习建议
│   │   ├── report_agent.py              # Agent 5: 报告生成
│   │   ├── assessment_agent.py          # Agent 6: 知识测评（新增）
│   │   └── pipeline.py                  # 主编排器
│   ├── services/
│   │   ├── academic_api.py              # 学术 API 封装
│   │   └── llm_service.py               # LLM 调用封装
│   ├── routes/
│   │   └── api.py                       # API 路由（含测评 API）
│   └── models/
│       └── data_models.py               # 数据模型
├── frontend/
│   ├── index.html                       # 主页面
│   ├── css/style.css                    # 白底主题样式
│   └── js/app.js                        # 前端交互逻辑
└── data/
    ├── knowledge_profile.json           # 知识档案
    ├── checklist_latest.json            # 测评清单
    └── reports/                         # 周报文件
```
