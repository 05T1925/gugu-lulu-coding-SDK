# 大仓、浅克隆与子模块

## 浅克隆

```bash
git clone --depth 2 --single-branch --branch <branch> <url> <dir>
```

- `--depth 2` 而不是 1：一些构建或增量工具会读父提交，depth 1 会让它们失败。
- 需要更多历史时再加深（`git fetch --deepen=50`），不要一上来就拉全量。
- 浅仓算不准 ahead/behind：`git rev-parse --is-shallow-repository` 为 true 时，不要信 rev-list 的计数，在报告里说明。

## 只要部分目录

```bash
git clone --filter=blob:none --sparse <url> <dir>
cd <dir> && git sparse-checkout set path/a path/b
```

适合「只读参考」的场景；不能用来构建整个项目。

## 分支不是 master/main 的仓库

很多客户端大仓用 `develop/<版本>`、`release/<版本>` 当基线。开工前查远端实际的 ref：
```bash
git ls-remote --symref origin HEAD
git ls-remote --heads origin 'develop/*'
```
不要猜 `master` 或 `main`。

## 子模块

- fetch 时加 `--recurse-submodules=no`，避免意外更新子模块
- 改子模块的代码要在子模块仓库里单独 commit 和 push，再在父仓更新指针

## Git LFS

GUI 或 Agent 的 hook 找不到 `git-lfs` 时，通常是 PATH 只包含了用户 shell 的配置；把 git-lfs 链到 `/usr/local/bin` 之类的系统路径，或者在 hook 里写绝对路径。
