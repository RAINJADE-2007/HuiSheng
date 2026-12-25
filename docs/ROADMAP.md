# 洄声 · 第四十轮复现指南

以下命令从源码根目录运行。建议使用 Python 3.13 和隔离环境。Windows 独立版无需安装这些工具。源码的基础操作只用标准库，T4 跨档案交接依赖 cryptography。浏览器检查需要本地可用的 Edge、Chrome 或 Playwright Chromium。rdata 只用于另行准备好公开教学数据时的离线分析。

## 一、离线验证

```sh
python -m pip install -r requirements-tools.txt
python -B -X utf8 tools/verify_all.py --browser --report my-check.json
python -B -X utf8 tools/browser_forty.py --widths 1440 360 320 768 --report my-viewports.json
python -B -X utf8 tools/rewind.py --run-tests --jobs 2 --report my-rounds.json
```

[复跑器](../tools/rewind.py) 从最终运行文件和 [阶段差异](proof/replay-deltas40.json) 临时还原修改前后 20 份源码，逐文件核验后按相同方法重测。修改前预期有失败。成功条件是与当时记录相符。不要把新输出写进既有证据目录。未在临时目录外改写历史版程序。

```sh
python -B -X utf8 tools/meeting_race.py --report my-race.json
python -B -X utf8 tools/harbour40.py --report my-harbour.json
python -B -X utf8 tools/voice40.py --report my-phrases.json
python -B -X utf8 tools/delayed40.py --widths 1440 360 320 --report my-delay.json
```

上面依次记录多人模拟竞争、雾夜分支、新写合成说法和模拟日历。并发的两方胜出次数不要求完全相同。需验证的是同一版本只接受一个写入，成员手册同步，访客过滤正确。题库模拟汇总见 [示例 JSON](../演示材料/分数阶梯模拟汇总.json)。数据输入只接受同题组汇总。每题至少 50 条，交叉计数还需满足最小单元数限制。演示请直接选“使用模拟汇总”，不要导入真实个人答卷。

## 二、公开数据复查

原数据不随包分发。来源和局限见 [独立验证](独立验证.md)。将 CMRC 开发集和训练集 JSON、CDM 的两个 R 数据文件放入自备 data 目录。文件名分别为 cmrc2018_dev.json、cmrc2018_train.json、fraction.subtraction.data.rda、fraction.subtraction.qmatrix.rda。文件摘要见每份结果的 sources 或 source_sha256。

```sh
python -B -X utf8 tools/retrieval40.py data/cmrc2018_dev.json --report my-dev.json
python -B -X utf8 tools/retrieval40.py data/cmrc2018_dev.json --extra data/cmrc2018_train.json --report my-extra.json
python -m pip install rdata==1.1.0
python -B -X utf8 tools/rank_school.py data --report my-school.json
```

## 三、Windows 程序与讲解

完整交付目录的“源码”旁应有 bin 与启动脚本。以下 cross-platform 检查还需要已配置的 Ubuntu-24.04 WSL 及对打包目录的访问权。包内没有安装发行版的脚本。

```sh
python -B -X utf8 tools/roadshow40.py .. --report my-roadshow.json
python -B -X utf8 tools/browser_forty.py --exe ../bin/HuiSheng.exe --widths 1440 360 320 768 --report my-exe.json
python -B -X utf8 tools/platform_pair.py --wsl Ubuntu-24.04 --exe ../bin/HuiSheng.exe --report my-pair.json
python -B -X utf8 tools/relay_platform40.py --wsl Ubuntu-24.04 --exe ../bin/HuiSheng.exe --report my-workers.json
```

[现场路线](答辩提纲.md) 可单独打印。回放用 [录制脚本](../tools/record_forty.py) 生成，本轮实际新增和早期失败的原始采集目录未随源码交付。下载完整交付包可观看已核验原片。历史外部请求无法靠脚本保证原样重演。当前评审材料使用 build_forty.py、build_review40.py、build_card.py。早期 build_guide.py 和 build_jury.py 用于历史版。

## 四、可选联网查询

按 [使用说明](../README.md) 先确认虚构样本已准备好，当前进程能访问同一项目回执和已配置密钥。接下来的命令会消耗查询配额，不新增内容。使用环境变量时省略 --configured-key。

```sh
python -B -X utf8 tools/verify_tracks.py --live --configured-key --report my-live.json
python -B -X utf8 tools/focus_cloud.py --live --configured-key --report my-focus.json
python -B -X utf8 tools/joint40.py --live --configured-key --report my-joint.json
```

不要把服务回执或真实凭据打包。fresh40.py 涉及外部写入，未列入默认复查。原试验的撤回仅限本机。
