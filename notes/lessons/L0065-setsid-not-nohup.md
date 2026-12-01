---
id: L0065
title: nohup 挡不住 SIGINT：远程起长任务要 setsid 脱离进程组
date: "2026-12-01"
kind: tool
tags: [shell, remote, long-running]
source: 实习中的思考与整理（远程终端起后台任务的排障笔记）
---

## 背景

通过远程终端工具在服务器上用 `nohup ... &` 起后台任务，调用方因等不到完成标记超时；
回头看进程已消失，日志末尾是一个没有任何业务异常铺垫的裸 `KeyboardInterrupt`。

## 要点

- `nohup` 只忽略 SIGHUP；远程终端超时后的清理会向**整个进程组**发 Ctrl-C，`nohup` 起的子进程仍在同一进程组，被连带杀掉。
- 正确写法：`setsid nohup bash run.sh > logs/x.log 2>&1 & disown`，让任务自成一个会话和进程组。
- **判据**：裸 `KeyboardInterrupt` + 完成标记缺失 → 先怀疑被外部信号杀，不要按代码 bug 去读栈、查数据。
- 配套坑：`cd $T && ... &` 会把整条 `&&` 链放进后台子 shell，`cd` 只在那里生效，下一行的相对路径会找不到；用绝对路径。
- 起完后台任务立刻 `pgrep` 可能因终端抖动返回 0；多查一次并看日志实际内容，不信单次结果。

## 证据

- 排障笔记中的现场症状、信号机制说明与修正命令。

## 怎么用

- 远程起任何可能超过一次调用时长的任务，一律 `setsid nohup ... & disown`，并写完成标记文件。
