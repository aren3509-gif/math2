# 给 GPT / Codex 的入口

本仓库是用户的数学二带学系统（私有）。任何 AI 助手（Claude、GPT、Codex）接手时规则相同：

1. 先完整读根目录 `CLAUDE.md`（续接、日常入口、日末保存流程都在里面，不只适用于 Claude），再按它读 `系统原件/AGENTS.md`、`系统原件/方案/课堂执行/正式教学新会话交接.md` 和规定的现行文件。
2. 用户约定见 `进度/进度说明.md`（全程简体中文、排版、日末统一更新、小改直接做大改先问等）。
3. 接手先跑：`python3 -I 工具/仓库续接核验.py`、`python3 -B 接收核验.py --resume --out 续接运行回执.json`、`python3 -B phone_runtime.py ready`；日末跑 `python3 -I 工具/日结.py "提交说明"`（会提交并推送 main；若平台只能开 PR，则开 PR 并提醒用户合并）。
4. 同一天只能有一个助手推进教学；接手前先拉取最新 main，避免两边记录冲突。
5. 原件中“日常主讲默认 GPT-6.1 Sol/High”属于 Codex 端约定；在 GPT/Codex 端接手时按实际所用模型如实说明，不冒称。
