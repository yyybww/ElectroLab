# 安全维护与发布流程 / Maintainer checklist

## 工作目录

1. 只从 `https://github.com/yyybww/ElectroLab.git` 完整克隆到新的工作目录。保留原始私人仓库作为离线档案，不给它添加公开远端。不要把旧仓库的分支、标签或历史合入公开仓库。迁移必要的修改时只复制审查过的源文件差异。
2. 检查 `git remote -v` 和 `git status -sb`，确认只连接预期仓库。在当前克隆配置 GitHub 提供的 noreply 邮箱，分别检查作者和提交者。不要在远端 URL、日志、截图或问题报告中写入口令、个人路径或存档。
3. 阅读 [.githooks/pre-push](../.githooks/pre-push) 与 [检查脚本](../tools/check_release.py)，再在本克隆执行 `git config --local core.hooksPath .githooks` 和 `git config --local push.default nothing`。新克隆不会自动启用 Git 钩子。正式发布克隆仅允许同名 main 和版本标签，使用完整引用逐项列出，禁止镜像、批量推送所有标签、强推或覆盖标签。
4. `python tools/check_release.py` 扫描完整祖先链、文件名、身份字段、常见密钥特征及截图元数据。根提交不一致或出现第二条来源不明的历史时会停止。遇到告警，先定位对应对象，回到干净的公开克隆重新整理修改。不要关闭检查绕过告警。自动规则不能证明所有内容均可公开。

## 候选版与正式版

- 候选 ZIP 用已审查的候选提交生成，文件名和顶层目录带 `-rc.1`。界面版本号为 0.4.3。记录完整 SHA 和 ZIP 校验和，候选包不作为正式附件。
- [跨平台方案](validation.md) 使用 `fix/v0.4.3-numerical-reliability`。当前正式发布钩子拒绝候选分支。取得单独授权后，先审查候选推送规则，限指定仓库、同名分支及获批提交，保留完整历史检查和禁止删除、强推的限制。不得跳过钩子。推送候选分支不代表同意合并或发布。
- 核对同一 SHA 的六项 CI 结果和 [Windows 桌面验收](windows-v0.4.3.md)。如需调整内容，重新生成候选包并验证。取得正式发布授权后再处理 main、附注标签和 Release。正式 ZIP 由正式标签重新归档。

## 版本验收

- 逐文件暂存。核对 `git diff --cached --check`、`git diff --cached`、`git ls-files`、`git log --all --format=fuller`、`git for-each-ref`。手动检查二进制、截图和发布附件。检查依赖与素材来源，更新 [第三方声明](../THIRD_PARTY_NOTICES.md)。
- 同步版本号、双语首页、变更日志和发布说明。执行 [本地验证](validation.md)，用干净目录重新安装。浏览器实测和托管环境测试分别记录，注明未覆盖的平台。GitHub Actions 的 Windows 作业不等同于 Windows 桌面交互验收。
- 在待发布提交创建附注标签。确认 `git rev-parse HEAD` 与 `git rev-parse 'v0.4.3^{}'` 一致。下例用于本版，可替换为后续版本。在仓库之外保存产物。ZIP 只来自已审查标签的 Git 树。

```sh
git archive --format=zip --prefix=ElectroLab-v0.4.3/ -o ../ElectroLab-v0.4.3.zip v0.4.3
(cd .. && shasum -a 256 ElectroLab-v0.4.3.zip > SHA256SUMS && shasum -a 256 -c SHA256SUMS)
git push --dry-run origin refs/heads/main:refs/heads/main refs/tags/v0.4.3:refs/tags/v0.4.3
```

- 推送前核实目标仓库与可见性。推送后比对远端提交、标签和工作流的实际 SHA。首次发布在私有阶段完成全部六项测试，再切换可见性。后续发布需等待对应提交测试通过。修复后重新检查、归档和校验，已发布标签保持不变。
- Release 只附经核对的源码 ZIP 与 SHA256SUMS。不要上传 Git bundle、开发目录、日志、私有审查材料、虚拟环境或个人电路。检查 Release 下载、Issues、Actions、仓库权限和临时授权回收结果。
- 若凭据已暴露，先撤销并轮换，停止发布并通知维护者。删除工作区里的文件无法消除 Git 历史中的泄漏。

## English summary

Work from a fresh full clone of the approved repository. Keep private history offline. Review and enable the local pre-push hook in each release clone, use GitHub noreply attribution, inspect the entire outgoing history and explicitly name each ref. Review asset licenses, screenshots and attachments. Verify the tested commit, tag, ZIP contents and SHA-256 before publishing. Never attach private backups or logs. Revoke temporary access and verify downloads after release.
