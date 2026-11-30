---
id: L0011
title: 旧终端不会加载新写的 shell 配置
date: "2026-11-30"
kind: tool
tags: [shell, env]
source: 实习中的思考与整理（开发环境搭建）
---

## 背景

装好工具、写好 PATH 之后，在之前打开的终端窗口里执行命令，全部 `command not found`。

## 要点

- 写入 `~/.zshrc`、`~/.zprofile` 的配置只对**之后打开**的 shell 生效
- 验证方式：开新窗口，或 `exec zsh -l`；脚本里用 `zsh -lc 'command -v xxx'` 模拟登录 shell
- `~/.zshenv` 对所有 zsh（包括非交互）生效，适合放 PATH；`~/.zshrc` 只在交互式 shell 生效
- 多个版本管理器（nvm、自建软链）同时改 PATH 时，后加载的会覆盖先加载的；脚本里要用确定版本时直接用绝对路径的二进制
- GUI 应用（IDE、Agent 客户端）通常不继承 shell 配置：它们的 git hook 找不到 `~/.local/bin` 里的工具，需要链到系统路径或在应用里单独配置

## 证据

- 新登录 shell 模拟验证所有命令都能解析；旧窗口里不能

## 怎么用

- 改完环境配置后，告诉用户「开一个新终端再试」，并用 `zsh -lc` 自己先验一遍
