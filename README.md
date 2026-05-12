# 🎓 AI Agent 文献学习助手

一个基于 AI Agent 的文献学习辅助平台，帮你追踪 AI 领域前沿文献、管理学习计划、生成学习总结，并自动评估知识薄弱点。

![Python](https://img.shields.io/badge/Python-3.9+-blue)
![Flask](https://img.shields.io/badge/Flask-3.0+-green)

## ✨ 功能特性

- **📊 仪表盘** — 本周学习统计、趋势图表、热门文献推荐
- **📄 文献浏览** — 自动获取 Semantic Scholar / arXiv 文献，AI 解读论文核心内容
- **🧠 知识测评** — 问答测评 & 对话测评两种模式，定位知识薄弱点
- **📅 学习管理** — 热力图 + 日历 + 计划管理 + 学习总结
- **📤 博客园同步** — 一键将学习总结发布到 cnblogs 博客
- **📋 周报生成** — 5 个 AI Agent 协同生成综合分析报告

## 🏗️ 技术架构

```
前端: 原生 HTML/CSS/JS（单页应用）
后端: Flask (Python)
AI:   OpenAI 兼容 API（支持智谱/通义千问/Ollama 等）
数据: 文件系统存储（JSON + Markdown）
```

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/你的用户名/weekly-literature-agent.git
cd weekly-literature-agent
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置

```bash
cp config.yaml.example config.yaml
```

编辑 `config.yaml`，填入你的 LLM API Key（支持智谱 GLM、通义千问等 OpenAI 兼容接口）。

或者通过环境变量：

```bash
export DASHSCOPE_API_KEY="your-api-key"
```

### 4. 启动

```bash
python run.py
```

打开浏览器访问 `http://localhost:5000`，注册账户即可使用。

## ⚙️ 配置说明

| 配置项 | 说明 | 必填 |
|--------|------|------|
| `llm.api_key` | LLM API 密钥 | ✅ |
| `llm.base_url` | LLM API 地址 | ✅ |
| `llm.model` | 模型名称 | ✅ |
| `serpapi.key` | SerpAPI Key（解锁 Google Scholar 搜索） | ❌ |

支持的 LLM 提供商：
- 智谱 GLM: `base_url: https://open.bigmodel.cn/api/paas/v4`
- 通义千问: `base_url: https://dashscope.aliyuncs.com/compatible-mode/v1`
- Ollama 本地: `base_url: http://localhost:11434/v1`

## 📸 功能截图

<!-- 可以添加截图 -->
> 首页仪表盘、文献浏览、知识测评、学习管理

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

MIT License
