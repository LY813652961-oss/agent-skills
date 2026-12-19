# agent-skills

个人通用 Agent Skills 合集。

## 已收录 Skills

### `commercial-webnovel-writer`
面向中文商业网文（尤其是历史、抗战、职场/智斗与长篇连载小说）的写作、规划、精修与质检 Skill，重点解决长篇写作中的**注水、剧情同质化、跨卷透支剧透、弱断章钩子、AI 味说教与重复句子**问题。

目录结构：
```text
skills/commercial-webnovel-writer/
├── SKILL.md                             # 五步强制写作工作流与十问自检
├── references/
│   ├── anti-ai-style-guide.md           # 去 AI 味文风铁律与改写对照
│   └── series-lock-template.md          # 解锁锁定表、实时台账与四拍子章纲模板
└── scripts/
    └── check_chapter.py                 # 纯 Python 零依赖自动质检脚本
```

#### 安装方式
将 `skills/commercial-webnovel-writer/` 整个目录复制到你的 Agent Skills 目录（例如 `~/.agents/skills/` 或项目内的 `.agents/skills/`）即可按需触发。

#### 自动质检脚本用法
```bash
# 检查单章
python skills/commercial-webnovel-writer/scripts/check_chapter.py chapter01.md --forbidden "未解锁人物,禁用剧透词"

# 按 "## 第X章" 自动拆章检查整卷并检测跨章重复句
python skills/commercial-webnovel-writer/scripts/check_chapter.py volume01.md --split --forbidden "未解锁人物,禁用剧透词"
```
支持自动识别 `UTF-8`、`UTF-8-SIG`、`UTF-16`、`GB18030` 编码，零第三方依赖。
