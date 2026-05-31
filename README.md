# AI 赋能的智能简历分析系统

> 上传 PDF 简历，自动提取关键信息，并与岗位需求进行智能匹配评分，帮助招聘者快速筛选候选人。

## 项目架构

```
resume-analyzer/
├── backend/                    # FastAPI 后端服务
│   ├── src/
│   │   ├── main.py            # 应用入口 & FastAPI app
│   │   ├── config.py          # 配置管理
│   │   ├── routers/
│   │   │   └── resume.py      # API 路由（上传/解析/匹配）
│   │   ├── services/
│   │   │   ├── pdf_parser.py   # PDF 文本提取（PyMuPDF）
│   │   │   ├── text_processor.py # 文本清洗 & 分段
│   │   │   ├── ai_service.py   # AI 大模型调用（信息提取 & 评分）
│   │   │   ├── matcher.py      # 关键词 + AI 混合匹配引擎
│   │   │   └── cache.py        # Redis 缓存（可选）
│   │   └── models/
│   │       └── schemas.py      # Pydantic 数据模型
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── template.yml            # 阿里云 FC 部署配置
│   └── .env.example
├── frontend/                   # Vue 3 前端页面
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
├── .github/workflows/          # GitHub Actions
└── README.md
```

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 后端框架 | FastAPI (Python 3.12) | 高性能异步 Web 框架 |
| PDF 解析 | PyMuPDF (fitz) | 支持多页 PDF 文本提取 |
| AI 模型 | 通义千问 (qwen-plus) / OpenAI 兼容 | 信息提取 & 匹配评分 |
| 缓存 | Redis (可选) | 避免重复解析和匹配计算 |
| 前端 | Vue 3 (CDN) + 原生 CSS | 零构建步骤，直接部署 |
| 部署 | 阿里云 FC + GitHub Pages | Serverless 后端，静态前端 |

## 快速开始

### 1. 后端本地运行

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 配置环境变量（复制并填写 API Key）
cp .env.example .env
# 编辑 .env，填入 AI_API_KEY

# 启动服务
uvicorn src.main:app --reload --port 8080
```

### 2. 前端本地运行

前端为纯静态页面，直接用浏览器打开 `frontend/index.html` 即可。

如后端运行在非 8080 端口，修改 `frontend/js/app.js` 中的 `API_BASE` 变量。

### 3. 访问服务

- API 文档：http://localhost:8080/docs
- 前端页面：`frontend/index.html`

## API 接口

### POST /api/resume/parse

上传 PDF 简历并解析为结构化信息。

**参数：** `file` (multipart/form-data)

**响应示例：**
```json
{
  "resume_id": "abc123...",
  "filename": "张三_简历.pdf",
  "parsed": {
    "basic_info": {
      "name": "张三",
      "phone": "13800138000",
      "email": "zhangsan@example.com",
      "address": "北京市朝阳区"
    },
    "job_intent": {
      "expected_position": "Python 后端开发工程师",
      "expected_salary": "25K-35K"
    },
    "background_info": {
      "work_years": "5年",
      "education": "北京大学 计算机科学与技术 本科",
      "project_experience": ["..."]
    }
  }
}
```

### POST /api/resume/match

上传简历并匹配岗位需求，返回匹配评分。

**参数：**
- `file` (multipart/form-data) — PDF 简历
- `job_description` (form-data) — 岗位需求描述文本

**响应示例：**
```json
{
  "resume_id": "abc123...",
  "match": {
    "overall_score": 85.0,
    "skill_match_rate": 80.0,
    "experience_relevance": 90.0,
    "skill_match_details": [...],
    "analysis": "候选人的技术栈与岗位要求高度匹配..."
  }
}
```

## 部署

### 后端 — 阿里云函数计算 (FC)

方式一：通过 Serverless Devs 部署

```bash
# 安装 Serverless Devs
npm install -g @serverless-devs/s

# 配置阿里云密钥
s config add

# 部署
cd backend
s deploy
```

方式二：使用 Docker 部署到 FC 容器实例

```bash
docker build -t resume-analyzer backend/
docker tag resume-analyzer registry.cn-hangzhou.aliyuncs.com/xxx/resume-analyzer
docker push registry.cn-hangzhou.aliyuncs.com/xxx/resume-analyzer
```

### 前端 — GitHub  Pages

推送后自动触发 GitHub Actions 部署（参考 `.github/workflows/deploy-frontend.yml`），或手动将 `frontend/` 目录部署到 GitHub Pages。

## 设计要点

- **混合匹配策略**：先基于关键词表做初步技能匹配，再调用 AI 大模型进行深度语义评分，AI 失败时自动降级到纯关键词匹配
- **缓存机制**：基于文件内容哈希的 Redis 缓存，相同简历解析或匹配直接命中缓存
- **错误回退**：PDF 解析失败、AI 调用超时等均有降级方案，保证服务可用性
- **纯静态前端**：Vue 3 通过 CDN 引入，无需构建步骤，可直接部署到任何静态托管平台
