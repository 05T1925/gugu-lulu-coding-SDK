---
id: L0020
title: 大文件进了 Git 历史就删不掉
date: "2026-11-30"
kind: pitfall
tags: [git, ci]
source: 实习中的思考与整理（工作台的 CI 规约）
---

## 背景

有人往仓库提交了几 MB 到几十 MB 的图片、压缩包，后来又在下一个提交里删掉，以为没事了。

## 要点

- Git 历史里每个提交带进来的 blob 都会一直留着，以后每次 clone 都要下载；**只加一个删除提交不够**。
- 合并时不压扁提交的话，中间提交里的大文件一样进历史。
- CI 应该检查 MR 范围内**每一个提交**带进来的 blob 大小（`git rev-list --objects base..HEAD` + `git cat-file --batch-check`），而不只看最终状态。
- 走 Git LFS 的文件在 Git 里只是几百字节的指针，不会被拦。
- 发现后的修法：没推送的分支重写历史（interactive rebase 去掉那个文件）；已推送的要和协作者商量，或者接受历史里留着。

## 证据

- 本仓 `wskill scan --since <base>` 实现了这个检查，测试覆盖了「加了又删也照报」。

## 怎么用

- 二进制资源（图片、视频、模型、压缩包）一开始就走 LFS 或外部存储。
- 提交前 `wskill scan --staged`（pre-commit 已自动跑）会检查超过 10MB 的暂存文件。
