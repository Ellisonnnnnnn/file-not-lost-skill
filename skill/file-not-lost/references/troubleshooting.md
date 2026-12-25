# 同步异常
先看退出码和首条错误。1 表示同步或链接错误，2 表示预览或路由未完成。需要时按项读取 .file-map/issues.json 的 errors、previews、notes，启动失败看 stderr。修复后重跑，仍有问题说明原因和受影响入口。不得假报成功。
- 重命名同时改内容时可补 --move 旧路径 新路径。没有实际文件的旧入口不要伪造。
- 预览需 Node.js、Playwright 和浏览器。按需查 sync.md 的预览配置。
- 旧项目不认识 --quiet 时先用旧命令 sync .，再从新版 Skill 目录执行 init 升级。
