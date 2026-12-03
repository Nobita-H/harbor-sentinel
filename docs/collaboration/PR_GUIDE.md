# 航迹哨兵 GitHub 提交教程

每项任务按 **查 Issue → 更新 `main` → 创建任务分支 → 提交并推送 → 发起 PR → 等待审核** 完成。截图来自本仓库和本机 VS Code，红框标出操作位置。截图中的 `hangji-sentinel` 是仓库原名，请用下面的 `harbor-sentinel` 地址。图中第 1 号 Issue 是教程示例，实际交付以自己接到的 Issue 为准。

## 第一次加入

用自己的 GitHub 用户名接受仓库邀请，再打开 [航迹哨兵仓库](https://github.com/Nobita-H/harbor-sentinel)。首次下载执行以下命令，再用 VS Code 打开 `harbor-sentinel` 文件夹。VS Code 中也可以按 `Ctrl+Shift+P`，选择 `Git: Clone` 并粘贴仓库地址。

```bash
git clone https://github.com/Nobita-H/harbor-sentinel.git
cd harbor-sentinel
```

## ① 查看自己的 Issue

打开仓库的 [Issues](https://github.com/Nobita-H/harbor-sentinel/issues)，查看分配给自己的任务，先读交付物、文件位置和验收标准。记下 Issue 编号，提交 PR 时会用到。

![GitHub Issues 与示例任务](screenshots/01-issues.png)

## ② 从最新的 main 创建任务分支

在 VS Code 中打开项目终端。先用 `git status -sb` 看当前分支和本地改动。若上个任务还有未提交的改动，先在原分支处理完。以下以第 1 号 Issue 为例，按实际任务替换分支名。

```bash
git switch main
git pull --ff-only origin main
git switch -c codex/issue-1-pr-guide
```

也可以在拉好 `main` 后，点 VS Code 左下角的分支名，选择 **Create new branch（创建新分支）**。分支名推荐 `issue-编号-简短英文`，如 `issue-12-vessel-tracking`。截图里用了 `codex/` 前缀。确认左下角显示你的任务分支，再开始修改。

![VS Code 分支状态与创建分支入口](screenshots/02-vscode-branch.png)

## ③ 提交并推送

在 VS Code 左侧打开 **Source Control（源代码管理）**，逐个查看改动，点文件旁边的 `+` 暂存本次要交的文件。填写一句能说清用途的提交说明，点 **Commit（提交）**。首次推送该分支时点 **Publish Branch（发布分支）**，或执行 `git push -u origin HEAD`。本地提交和推送是两个步骤，推送成功后 GitHub 才能看到分支。

![VS Code 源代码管理、暂存区与提交按钮](screenshots/03-vscode-commit.png)

![提交后在 VS Code 发布任务分支](screenshots/03b-vscode-publish.png)

习惯用终端也可以按下面的顺序。将示例路径换成自己实际交付的文件，有多个文件就逐个加入。

```bash
git status -sb
git diff
git add -- docs/deliverables/README.md
git diff --cached
git commit -m "补充交付记录"
git push -u origin HEAD
```

提交截图、说明、配置和适量样例。原始视频、模型权重等较大的文件放团队共享盘，在 Issue 或 PR 里记链接、来源和版本。提交前检查 `.env`、令牌和个人绝对路径。

## ④ 在 GitHub 发起 PR

回到仓库，点 **Compare & pull request（比较并发起拉取请求）**。也可以从 **Pull requests → New pull request** 进入。确认 **base 是 `main`，compare 是自己的任务分支**，再填写标题。正文说明你交了哪些文件、怎么检查，填上对应 Issue，例如 `Closes #1`。PR 合并到默认分支后会自动关闭该 Issue。点 **Create pull request** 送审。

![GitHub 创建 PR 界面，标出目标分支、来源分支和提交按钮](screenshots/04-create-pr.png)

## ⑤ 根据审核意见更新

负责人在 **Files changed（更改的文件）** 检查后审核合并。收到修改意见时，继续在原任务分支修改、提交和推送，现有 PR 会自动更新。任务合并后，可以删除任务分支。下一项任务再切回 `main`、拉取更新并新建分支。

当前私有仓库的 GitHub 套餐不支持 `main` 分支保护。请按团队约定在任务分支提交和推送，把 PR 合并留给负责人。

![GitHub PR 的 Files changed 审核入口](screenshots/05-pr-review.png)

## 仓库所有者如何邀请成员

先收集每位队友的 **GitHub 用户名**，例如个人主页 `github.com/某个用户名` 中最后一段。打开仓库的 [Settings → Collaborators](https://github.com/Nobita-H/harbor-sentinel/settings/access)，点 **Add people（添加成员）**，搜索用户名并确认主页，再点邀请。

队友需要登录被邀请的账号，通过邀请邮件或 GitHub 通知点击 **Accept invitation（接受邀请）**。等待接受期间，成员页会显示邀请待处理。接受后，队友就能访问和推送分支，你可以在 Issue 的 **Assignees（负责人）** 给他们派任务。

![GitHub 仓库成员管理与添加成员按钮](screenshots/06-invite.png)
