# 航迹哨兵

多无人机进港预警与锚地巡检项目的团队协作仓库。首版围绕双船交会与遮挡、航次核验、分船巡检、图像判读和回传开展仿真与台架验证。

## 开始协作

- 第一次参与项目，按 [GitHub 与 VS Code 提交教程（PDF）](docs/collaboration/PR_GUIDE.pdf) 完成一次提交。仓库所有者可以在教程末尾查看邀请步骤。
- 在 [Issues](https://github.com/Nobita-H/harbor-sentinel/issues) 查看当前任务、交付位置和验收标准。
- 每项任务从最新的 `main` 创建分支，提交后发起 Pull Request，由负责人审核合并。
- 在 [交付索引](docs/deliverables/README.md) 查找已经合入的成果和可访问的素材链接。

## 文件放在哪里

| 内容 | 建议目录 |
| --- | --- |
| Gazebo 场景、模型与启动配置 | `sim/` |
| 检测、跟踪、核验、规划或回传代码 | `src/` |
| 验收记录、说明、PPT 插图和成果索引 | `docs/deliverables/` |

原始视频、大型素材和模型权重存放在团队共享盘，在交付索引或对应 Issue 中记录链接、来源与版本。展示材料注明「仿真」「台架实拍」或「公开实景离线回放」。
