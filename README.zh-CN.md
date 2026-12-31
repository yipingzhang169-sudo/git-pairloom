# Git Pairloom · 漏改文件检查

改了票价计算，是否也要改对应的测试和分区样例？Pairloom 从当前仓库的历史里找出经常一起变更的文件，同时列出例外提交。你可以打开原始改动再做判断。

[打开交互示例](https://yipingzhang169-sudo.github.io/git-pairloom/) · [English](README.md) · [算法与评估](METHOD.md)

![虚构公交应用的改动示例](assets/review.svg)

## 先试一次

使用 Python 3.10 或以上版本。分析仓库另需 Git 2.35 或以上版本。运行时只用 Python 标准库。

```sh
git clone https://github.com/yipingzhang169-sudo/git-pairloom.git
cd git-pairloom
python -m pairloom demo --html sample.html
```

双击 `sample.html`，点选一个推荐文件，拖动时间轴。上排是本次改动的文件，下排是建议核对的文件，每列代表一次提交。界面可以切换中英文。

虚构示例中，票价模块的 18 次改动有 17 次同时改了测试文件。这个测试在全部 72 次有效提交中出现了 17 次。工具先给小样本打折，再扣除文件平时改动的频率，得到 59.5 个百分点的分数。你还可以看到唯一一次例外 `sample-28`。

## 用在自己的项目里

在虚拟环境中进入本仓库，执行 `python -m pip install .`。然后切到要检查的项目运行以下命令。

```sh
git pairloom review
pairloom review --working
pairloom review src/fares.py --top 3
pairloom review --repo ../app --json
pairloom replay --last 80 --top 3 --html check.html
```

- `review` 默认检查暂存区。`--working` 对比 HEAD 和当前已跟踪文件。也可以传入相对于仓库根目录的文件名。
- 默认审查和 `--working` 遇到未解决的合并冲突时都会停止。解决冲突并用 `git add` 或 `git rm` 标记处理结果后即可重新审查。
- `replay` 按时间顺序回放，轮流隐藏一次提交中的一个文件，只用该次提交之前的记录预测。与按历史频率推荐的结果对照。无建议时也计入试验总数。
- 默认读取最近 500 次第一父链提交，跳过根提交、空提交和改动超过 18 个文件的批量提交。文件更名仍会传递历史。删除后重建则重新计数。
- 至少共同修改 3 次、得分为正才会出现建议。用 `--min-joint`、`--max-files`、`--window` 和 `--top` 调整。
- 返回码 0 表示运行成功，可能没有建议。参数错误或读写失败返回 2。现有报告需显式使用 `--force` 才会被覆盖。

建议用完整、可信的本地仓库。工具不会上传代码或改动暂存区。报告包含路径和提交编号，分享前请检查。合并方式、自动生成文件和样本量都会影响结果，历史关联不能证明漏改。

## 验证

```sh
python -m unittest discover -s tests -v
```

测试会创建临时 Git 仓库，也会核对线上示例和命令行产物是否一致。项目使用 [MIT 许可证](LICENSE)。
