# rebuild-game-character

从角色概念图制作可编辑、可动的游戏人物。这个 Codex Skill 帮助建模者把原画观察、分层修形、多角度实渲与独立盲审连起来。它包含操作说明与可独立运行的 Python 检查脚本。模型、引擎、第三方软件和评审人员都需要在项目中另行准备。

## 使用

已获得此私有仓库访问权限的用户，可在目标目录不存在时执行以下命令。已有安装请先保留本地修改。

```sh
gh repo clone MaxHan7/rebuild-game-character "$HOME/.codex/skills/rebuild-game-character"
```

在使用该 Skill 的会话中输入类似下面的任务。

> 用 $rebuild-game-character 检查这个头模。保持原画机位和表情，优先核对正面下颌宽度、侧面颏颈过渡与眼下体积。保留母版，给出同角度实渲及独立盲审证据。

## 工作流

按 [Skill 入口](SKILL.md) 确定角色与交付范围。先从最早出现偏差的层级入手，局部候选合并后重新检查完整人物。

| 阶段 | 重点 | 说明 |
| --- | --- | --- |
| 身份与比例 | 主镜头、头型、五官位置、耳根与发型结构 | [前期设计](references/preproduction.md) |
| 骨骼与支撑 | 眼眶、颧骨、上下颌和颈部 | [分层修形](references/face-layers.md) |
| 软组织 | 在轮廓之外检查截面、侧颊与相邻区域 | [体积复核](references/volume-review.md) |
| 局部精修 | 保护点、装配、眼睑与表情接触 | [形体与动态](references/shape-motion.md) |
| 独立验收 | 匿名对照、留出机位、身份、实际引擎验证 | [盲审](references/blind.md) · [引擎](references/engine.md) |

可按项目情况选用 [Humanoit](https://github.com/azakhary/humanoit) 的形变工具。先核对分件、坐标与拓扑。各个求解器都需要用实际人物单独验证。外观开发另见[灯光复核](references/portrait-light.md)。

[人物近景漏检复核](references/portrait-review.md)提供正面双侧采样样例、眉眼鼻口与动态接触检查。用 `scripts/portrait_coverage.py` 区分漏量和遮挡。

## 脚本与测试

建议使用 Python 3.12 虚拟环境。在仓库根目录运行以下命令。

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
python scripts/layer_gate.py --help
```

独立测试使用临时数据，不需要私有项目的模型和盲审图片。实际使用时，先按[体积复核](references/volume-review.md)准备匿名审查记录，再补充[分层修形](references/face-layers.md)规定的目标、保护项及容差。

```sh
python scripts/layer_gate.py ROOT REPORT.json
```

该命令只检查已有评审记录和指标。返回码 0 表示局部候选可供下一层比较。返回码 2 表示暂缓、待评或退回，需查看输出的 action。脚本不会自动修改模型。请将审查密钥、角色源文件与原图保存在仓库之外。
