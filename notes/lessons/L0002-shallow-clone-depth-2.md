---
id: L0002
title: 浅克隆至少用 depth 2
date: "2026-11-30"
kind: pitfall
tags: [git, clone, build]
source: 实习中的思考与整理
---

## 背景

客户端大仓几个 GB，环境初始化时用浅克隆省时间。

## 要点

- 用 `git clone --depth 2 --single-branch --branch <branch>`，不用 `--depth 1`
- 原因：一些远程编译、增量构建工具会读 HEAD 的父提交做比较，depth 1 时没有父提交，工具在同步前就失败
- 浅仓里 `git rev-list --count` 算出的 ahead/behind 不可信；先 `git rev-parse --is-shallow-repository`
- 需要更多历史时按需 `git fetch --deepen=N`，不要一开始就全量
- 大仓的基线分支往往不是 master/main（比如 `develop/<版本>`），先 `git ls-remote --symref origin HEAD` 查

## 证据

- 环境文档明确要求 depth 2，并写明 depth 1 会让远程编译失败【原理已理解，未亲自复现失败】

## 怎么用

- 克隆任何大仓前先查基线分支，再用 depth 2 浅克隆
