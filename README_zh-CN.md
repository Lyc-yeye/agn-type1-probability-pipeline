# Type 1 AGN 光谱分类模型

[English](README.md) · [字段说明](docs/INPUT_OUTPUT.md) · [模型说明](MODEL_CARD.md)

本仓库提供两阶段光谱分类模型的推理代码和预训练权重：先识别宽 Hβ / Type 1 AGN，再对通过筛选的光谱计算 NLS1/BLS1 分类分数。

模型使用静止系 4500–5400 Å 光谱。输入经归一化后插值到 1024 个点，并加入波长覆盖掩码；每个阶段使用三个独立训练的模型，输出取平均值。

当前版本提供分类推理，不包含训练程序和 ViT 参数回归模型。

## 论文与 catalog

方法论文为 **Li et al. (2026), Paper II，目前在投**。详细方法将在该文中介绍，引用信息见 [CITATION.cff](CITATION.cff)。

第一阶段的宽 Hβ 分类方法已在 [Paper I（Yao et al. 2026）](https://arxiv.org/abs/2610.13218)附录 C 中作简要介绍。正式测量结果见 [DESI DR1 Type 1 AGN catalog](https://github.com/yao-astro/DESIDR1-type1AGNcat)。第一阶段分数对应其中的 `P_broadHbeta`，源之间通过 `TARGETID` 关联。

第二阶段的 NLS1/BLS1 分数与 catalog 按拟合线宽给出的 `NLS1FLAG` 标记分开记录。默认阈值生成的样本也不等于论文最终目录。具体对应关系见[关联说明](docs/CATALOG_CONNECTION.md)。

## 安装

需要 Python 3.10 或以上版本，以及 Git LFS。建议在独立的 Python 环境中安装。

```bash
git lfs install
git clone https://github.com/Lyc-yeye/agn-type1-probability-pipeline.git
cd agn-type1-probability-pipeline
git lfs pull
python -m pip install -e .
```

权重文件由 Git LFS 管理。若 `.pt` 文件只有百余字节，说明尚未下载实际权重，请检查 `git lfs pull` 的结果。

## 输入

准备一张 CSV 表，例如 `input.csv`：

```csv
TARGETID,SPECTRUM_ID,spec_path
obj001,obj001_epoch1,spectra/obj001_epoch1.txt
obj001,obj001_epoch2,spectra/obj001_epoch2.txt
```

| 字段 | 说明 |
|---|---|
| `TARGETID` | 源编号，必填 |
| `spec_path` | 光谱文件路径，必填；相对路径以 CSV 所在目录为起点 |
| `SPECTRUM_ID` | 单条光谱的唯一编号；省略时使用 `TARGETID` |

多历元光谱可以使用相同的 `TARGETID`，但须提供各自唯一的 `SPECTRUM_ID`。CSV 中的其他字段会保留到输出表。

每条光谱保存为纯数值、空白分隔的文本，前两列依次为静止系波长（Å）和流量。表头如需保留，应以 `#` 开头；误差等后续列目前不参与计算。波长转换和银河系消光修正由用户在输入前完成。

## 运行

```bash
agn-type1-infer --input-csv input.csv --output-dir outputs/run1
```

也可使用 `python run_inference.py`，参数相同。程序默认使用可用的 CUDA 设备；指定 CPU 时增加 `--device cpu`。

仓库内的合成光谱可用于检查安装：

```bash
python examples/make_demo_spectra.py
agn-type1-infer --input-csv examples/input_catalog.csv --output-dir outputs/demo
```

这些模拟光谱仅用于运行检查，不用于模型性能验证。

## 分类分数与阈值

| 简称 | 输出字段 | 含义 |
|---|---|---|
| `P_Type1` | `p_broad_hbeta_ensemble_v3` | 宽 Hβ / Type 1 形态分数 |
| `P_NLS1` | `p_NLS1_ensemble` | 第二阶段的 NLS1 分类分数 |
| `P_BLS1` | `p_BLS1_ensemble` | `1 - P_NLS1` |

默认分类规则如下：

| 条件 | 处理 |
|---|---|
| `P_Type1 >= 0.80` | 进入 Type 1 样本 |
| `0.30 <= P_Type1 < 0.80` | 保留复核 |
| `P_Type1 < 0.30` | 归入低分数样本 |
| Type 1 中 `P_NLS1 >= 0.80` | 标记为 `MODEL_NLS1` |
| Type 1 中 `P_NLS1 <= 0.20` | 标记为 `MODEL_BLS1` |
| Type 1 中 `0.20 < P_NLS1 < 0.80` | 标记为 `MODEL_BOUNDARY`，保留复核 |

上述规则默认只用于通过质量检查的光谱。未通过的光谱进入 `QC_REVIEW`；第二阶段仅计算通过质量检查且达到 Type 1 阈值的光谱，其余行的 `P_NLS1` 留空。

低 `P_Type1` 不直接代表 Type 2；`MODEL_BOUNDARY` 也不表示新的物理类型。分数用于光谱筛选，阈值可按样本调整。例如，将 Type 1 阈值改为 0.90：

```bash
agn-type1-infer --input-csv input.csv --output-dir outputs/strict --type1-threshold 0.90
```

其他参数见 `agn-type1-infer --help`。

## 输出

| 文件 | 内容 |
|---|---|
| `two_stage_scores.csv` | 全部输入光谱的分数、质量检查结果和分类标记 |
| `type1_catalog.csv` | 通过筛选的 Type 1 光谱 |
| `model_nls1_catalog.csv` | `MODEL_NLS1` 光谱 |
| `model_bls1_catalog.csv` | `MODEL_BLS1` 光谱 |
| `*_review.csv` | 中间分数、低分数或未通过质量检查的光谱 |
| `input_failed.csv` | 读取或预处理失败的光谱 |
| `run_summary.json` | 运行参数、设备和各类样本数量 |

主表保留输入顺序，每条输入光谱对应一行。完整字段定义见[字段说明](docs/INPUT_OUTPUT.md)。

## 测试结果

| 任务 | ROC AUC | Average precision |
|---|---:|---:|
| 宽 Hβ / Type 1 分类 | 0.9912 | 0.9974 |
| NLS1/BLS1 分类 | 0.9948 | 0.9852 |

以上数值来自内部测试集。用于其他巡天或不同质量的光谱时，应单独评估分类效果。

## 使用许可与引用

代码和模型权重仅限非商业科学研究使用，具体条款见 [LICENSE](LICENSE)。使用本模型产生的论文、报告等研究成果须引用 **Li et al. (2026), Paper II, submitted**，并注明仓库版本或 commit 及所用阈值。Paper II 公开预印本或正式发表后，将更新 [CITATION.cff](CITATION.cff)。

使用正式 DESI catalog 时，还须引用 [Yao et al. (2026), Paper I](https://arxiv.org/abs/2610.13218)。商用须另行取得书面许可；第三方依赖和 catalog 保留各自的使用条款。
