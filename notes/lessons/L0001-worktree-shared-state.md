---
id: L0001
title: worktree 只隔离工作目录，refs/config/hooks 是共享的
date: "2026-11-30"
kind: pitfall
tags: [git, worktree]
source: 实习中的思考与整理
---

## 背景

多个任务（或多个 Agent）并行改同一个仓库时，常用 `git worktree` 隔离。容易误以为每个 worktree 是完全独立的仓库。

## 要点

- worktree 只隔离**工作目录、HEAD 和 index**；refs、objects、`.git/config`、hooks 是共享的
- 并行的 worktree 必须用**不同分支**；同一个 ref 的更新、`git worktree` 管理、`gc` 这类维护操作要串行
- 在一个 worktree 里改 `git config` 或 hooks，会影响所有 worktree
- `git worktree lock` 只防止 prune/move/remove，**不是并发锁**
- 清理用 `git worktree remove <path>`，不用 `rm -rf`；只在改动已进入远端目标分支后清理

## 证据

- `git help worktree`：除 HEAD、index 等每个 worktree 自己的文件外，其余仓库数据由所有 worktree 共享

## 怎么用

- 开第二个并行任务时：`git worktree add ../<repo>-<slug> -b <新分支> origin/<base>`
- 遇到 Git lock 错误时，先查是不是另一个 worktree 的操作正在进行，不删锁文件
