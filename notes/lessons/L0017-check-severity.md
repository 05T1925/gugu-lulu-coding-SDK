---
id: L0017
title: 检查分级：不漏不误伤的进 error，要靠判断的只做 warning
date: "2026-11-30"
kind: pattern
tags: [ci, verification]
source: 实习中的思考与整理（工作台 CLI 规约）
---

## 背景

检查一多，误报就会让人学会无视它们；而该拦的又不能放过。

## 要点

- **能做到不漏、不误伤**的规则才进 error（影响 ok 和退出码，CI 拦合入）。
- 会漏、或要靠判断的（比如「description 太短」「跨目录引用」）只做 warning：提示，不拦。
- 检查要**查全**：词表、schema、检查代码一改，没动的旧物料也要重过；按改动筛会漏掉它们。
- 一份物料不合规只跳过它自己并报诊断，其他照常处理；结果不完整时 `diagnostics` 不为空，调用方必须看。
- 一个包出了重名，check 报 error，但投影「不断供」：按包 ID 取第一份 + warning，不让别的包里正在用的那份消失。

## 证据

- 本仓 `wskill check` 按这个分级实现，见 `wskill/materials.py`。

## 怎么用

- 新增检查时先问：它会不会误伤？会就先做 warning，观察一段时间再升级。
