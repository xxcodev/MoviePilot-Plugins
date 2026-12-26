# AutoRemove 版本发布

在本项目中，每完成一个正式版本并验证通过后，自动推送至 GitHub 并发布安装包，无需再次询问。用户明确要求仅预览、暂不发布或只做本地修改时，遵照当次要求。

1. 同步 `package.v3.json`、插件版本、更新记录和两份 README。构建前端，运行后端测试、接口检查、前端类型检查和浏览器测试。
2. 从 `plugins.v3/autoremove` 生成 `autoremove_v<版本>.zip`，保留顶层 `autoremove/`，排除缓存、凭据和本地配置。检查安装包与待发布文件一致。
3. 只提交本次版本相关改动。确认 origin 指向 `xxcodev/MoviePilot-Plugins`，将 main 和 `AutoRemove_v<版本>` 标签原子推送到 GitHub。不要强推或覆盖已发布的版本。
4. 创建对应的 GitHub Release，附中文更新说明和 ZIP。发布后核对远端分支、标签和附件校验值，向用户返回发布页与下载链接。若发布失败，说明已完成的步骤与具体阻碍。
