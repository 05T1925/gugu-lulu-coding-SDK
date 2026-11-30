---
id: L0013
title: zsh 里 path 是绑定 PATH 的特殊变量
date: "2026-11-30"
kind: pitfall
tags: [shell, zsh, script]
source: 实习中的思考与整理（写批量克隆脚本）
---

## 背景

写了一个 zsh 脚本批量克隆参考仓库，`while read -r name path; do ... done`。31 个仓库全部失败，日志里是 `command not found: timeout`，而 `timeout` 明明装了。

## 要点

- zsh 里小写 `path` 是一个**特殊数组**，和 `PATH` 双向绑定；给 `path` 赋值就是在改 `PATH`。
- 循环第一轮 `read` 把仓库路径写进 `path`，之后 `PATH` 只剩这一个值，所有外部命令都找不到。
- 第一次排查时以为是 `timeout` 不在 PATH，改成绝对路径后 `git` 也会出同样的问题——要找到根因，而不是逐个补绝对路径。
- 同类特殊变量：`path`、`PATH`、`cdpath`、`fpath`、`manpath`、`status`、`home` 不要当普通变量名用。

## 证据

- 手动单独执行同一条 clone 命令成功；把循环变量改名为 `repo_path` 后 31 个仓库全部克隆成功。

## 怎么用

- shell 脚本里给变量起带前缀的名字（`repo_path`、`file_path`）。
- 「脚本里命令找不到，手动执行却可以」→ 先怀疑脚本改了 PATH。
