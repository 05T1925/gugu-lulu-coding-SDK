---
id: no-secrets-in-git
level: must
description: 暂存、提交、推送任何内容，或往日志、报告、Issue 里贴输出时适用：哪些东西绝不能进 Git 和公开渠道，提交前怎么查。
defaultVisibility: visible
when:
  operations: [code-change, commit, write-config, write-postmortem, export-data, query-log]
phases: [implement, release]
verification: [staged-scan-clean, no-local-paths, per-commit-scan-clean]
metadata:
  activity: [submit, document]
  platform: [any]
  stack: [any]
  concern: [security]
  env: [any]
  purpose: [general]
---

# 凭证、隐私和本机路径不外泄

**违反的后果**：凭证进了 Git 历史就等于泄露，删提交也收不回来，只能吊销重发；本机路径和私有名词会暴露个人和所在项目的信息。

## 不能进 Git、日志和公开报告的

- 凭证：token、API key、密码、Cookie、私钥、`.env`、带签名的 URL
- 本机绝对路径（`/Users/<名字>/...`、`C:\Users\<名字>\...`），用相对路径或 `<repo>/`、`~` 代替
- 个人隐私：手机号、身份证、真实用户数据
- 非公开信息：私有系统名、私有域名、未公开的业务数据和指标（公开仓库里尤其注意）

## 怎么查

- 提交前：`wskill scan --staged`（`wskill init` 装的 pre-commit hook 会自动跑）；推送前：`wskill init` 装的 pre-push hook 自动跑 `wskill scan --push`，逐提交扫要推上去的提交
- 提 MR、推送前：`wskill scan --since origin/main`。它逐个提交扫新增的行和提交说明：推上去的是每一个提交，中间提交带进来、后面又删掉的词，净 diff 里看不到，历史里照样在。
- 敏感词清单放 `.wskill/denylist.local.txt`，这个文件本身不进 Git。清单里新加了词，对已经推送的历史从第一个提交起跑一次 `wskill scan --since <首个提交>`，确认历史里有没有。

## 命中了怎么办

- 还没提交：删掉或改成占位符（`<token>`、`<username>`）
- 已经提交但没推送：修改后 `git commit --amend` 或新提交覆盖，并确认历史里不再有（需要改写历史时先问）
- 已经推送：**先吊销凭证**，再处理历史
- 已经推送的私有名、内部代号（不是凭证，吊销不了）：改当前文件只让最新版本干净，含它的每个历史快照照样能打开；改写历史后强推也不删服务器上的旧对象，按提交号仍能访问（本仓一次改写后留下的孤立提交实测仍可打开；托管平台的官方说明只对凭证类敏感数据做服务器端清理）。先列出命中的提交快照，再查下游（fork、PR、tag、CI、克隆量），由仓库所有者在「保持现状 / 改写后强推 / 删库重建」中选；已被克隆走的副本哪种都收不回。Agent 不自行强推或删库。
- 确实需要保留的行（比如测试里的假数据）：行尾加注释 `wskill-scan: ignore`，并在提交说明里写原因
