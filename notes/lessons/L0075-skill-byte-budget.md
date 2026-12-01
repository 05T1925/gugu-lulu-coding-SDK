---
id: L0075
title: Skill 正文有字节上限，行数检查拦不住
date: "2026-12-01"
kind: pitfall
tags: [skill, harness, tooling]
source: 实习中的思考与整理（一个 Agent 服务的发现记录）
---

## 背景

一个服务端 Agent 的某个 Skill 启动失败。根因是 Skill 正文 18039 字节，超过了加载器 16384 字节的上限；
而仓库的行数规范、通用规范检查和编译都没有字节维度的检查，所以一路没人发现。

## 要点

- 中文一个字 3 字节，几百行的 Skill 就可能超过 16 KiB；行数上限拦不住。
- 修法是精简正文、细节拆到 references，而不是放宽加载器的保护。
- 本地「字符预算」只是规模保护，不等于精确的 tokenizer 计数。

## 证据

- 发现记录里的字节数与加载器上限。

## 怎么用

- `wskill check` 已加 `SKILL_TOO_LARGE`：SKILL.md 超过 16384 字节给出提示。
