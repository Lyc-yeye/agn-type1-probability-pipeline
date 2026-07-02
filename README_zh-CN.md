# 两阶段 Type 1 AGN 概率推理工具

[English README](README.md) | [输入输出定义](docs/INPUT_OUTPUT.md) | [模型卡](MODEL_CARD.md) | [GitHub 上传步骤](docs/GITHUB_UPLOAD_zh-CN.md)

这是一个当前阶段的纯推理版本。仓库里包含已经训练好的模型权重，以及使用这些权重进行推理的代码；暂时不包含私有训练样本、训练标签表和完整训练脚本。

这个发布节奏对应 AGN-Type 系列文章计划。本模型属于 AGN-Type 系列第二篇文章相关内容，训练代码计划在关联论文发表后再作为后续版本补充发布。

简单说，这个模型回答两个问题：

1. 这条静止系光谱看起来像不像 broad-Hbeta / Type 1 AGN？
2. 如果它是高置信 Type 1，它更像 NLS1 还是 BLS1？

这个工具适合用来构建候选表、概率表和人工复核样本。它不是完整 AGN 分类树；低 `P_Type1` 也不能直接解释成 Type 2。

## 输出什么

对每一条输入光谱，主输出表会给出：

| 输出 | 含义 |
|---|---|
| `P_Type1` | 光谱具有 broad-Hbeta / Type 1-like 形态的概率 |
| `P_NLS1` | 在 Type 1 分支中更像 NLS1 的概率 |
| `P_BLS1` | `1 - P_NLS1` |
| `model_route` | Type 1、模糊复核、非 Type1-like/fail、QC 复核或输入失败 |
| `model_type1_subclass` | 模型 NLS1、模型 BLS1、Boundary 复核区，或未进入 Type 1 catalog |

CSV 里的正式字段名是：

- `p_broad_hbeta_ensemble_v3`：对应 `P_Type1`
- `p_NLS1_ensemble`：对应 `P_NLS1`
- `p_BLS1_ensemble`：对应 `P_BLS1`

程序还会自动拆出一些更方便使用的子表，例如 `type1_catalog.csv`、`model_nls1_catalog.csv`、`model_bls1_catalog.csv` 和若干 review 表。

## 模型流程

```text
输入静止系光谱
  -> 取 4500-5400 Angstrom 波段
  -> 归一化 flux + 生成 wavelength coverage mask
  -> 第一阶段：Type 1 ensemble
  -> 输出 P_Type1
  -> Type 1 catalog / ambiguous review / non-Type1-like review
  -> 第二阶段：只对高置信 Type 1 计算 P_NLS1
  -> MODEL_NLS1 / MODEL_BLS1 / MODEL_BOUNDARY
```

`MODEL_BOUNDARY` 是概率中间区或复核区，不是一个新的独立物理类型。

## 默认阈值

默认阈值是偏保守的起点：

| 输出 | 默认规则 |
|---|---|
| Type 1 catalog | `P_Type1 >= 0.80` |
| Type 1 模糊复核 | `0.30 <= P_Type1 < 0.80` |
| 非 Type1-like / fail 复核 | `P_Type1 < 0.30` |
| 模型 NLS1 | Type 1 中 `P_NLS1 >= 0.80` |
| 模型 BLS1 | Type 1 中 `P_NLS1 <= 0.20` |
| Boundary 复核 | Type 1 中 `0.20 < P_NLS1 < 0.80` |

这些阈值不是固定物理边界。换到新的巡天、新的光谱质量分布、不同信噪比样本或有外部验证样本时，可以根据实际情况调整。正式发表 catalog 或论文结果时，应该明确报告使用了哪些阈值。

默认阈值也记录在 `configs/default_thresholds.json`。

## 安装

建议使用 Python 3.10 或更新版本。

```powershell
git clone https://github.com/Lyc-yeye/agn-type1-probability-pipeline.git
cd agn-type1-probability-pipeline
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

这里使用的是当前 GitHub 仓库地址。

如果需要特定 CUDA 版本的 PyTorch，可以先按 PyTorch 官方方式安装对应版本的 `torch`，再执行：

```powershell
pip install -e .
```

## 输入要求

输入是一张 CSV 表。最低要求是：

```csv
TARGETID,SPECTRUM_ID,spec_path
39632929776731688,39632929776731688_desi,spectra/39632929776731688.txt
```

字段含义：

| 字段 | 是否必须 | 含义 |
|---|---:|---|
| `TARGETID` | 是 | 天体或源编号 |
| `spec_path` | 是 | 光谱文本文件路径 |
| `SPECTRUM_ID` | 否 | 单条光谱或单个 epoch 的唯一编号；如果不写，默认用 `TARGETID` |

注意：

- 同一个 `TARGETID` 可以有多个 epoch。
- `SPECTRUM_ID` 必须唯一。
- `spec_path` 可以是绝对路径，也可以是相对于输入 CSV 的路径。
- 额外字段可以保留，程序会把它们带到 `two_stage_scores.csv` 里。

每个光谱文件应该是空格分隔的文本文件：

```text
rest_wavelength_Angstrom  flux
```

程序只使用前两列。第三列误差等额外列可以保留，但当前版本不会使用。

重要前提：

- 波长需要已经转换到静止系。
- 模型只使用 4500-5400 Angstrom 区间。
- 光谱最好能完整覆盖 Hbeta/[O III] 关键区域，否则可能进入 QC review。
- 如果需要银河系消光修正，应在运行模型前完成。

## 最小演示

仓库提供一个很小的合成光谱 demo，只用于检查软件能不能跑通，不用于验证科学性能。

```powershell
python examples\make_demo_spectra.py
agn-type1-infer --input-csv examples\input_catalog.csv --output-dir outputs\demo
```

也可以直接运行：

```powershell
python run_inference.py --input-csv examples\input_catalog.csv --output-dir outputs\demo
```

`examples\make_demo_spectra.py` 会生成两个模拟光谱文本文件，放在 `examples\generated_spectra\` 下面。这个生成目录不会上传到 GitHub。

## 推荐用法

### 单条光谱

先写一个一行的 CSV：

```csv
TARGETID,SPECTRUM_ID,spec_path
my_object,my_object_epoch1,spectra/my_object.txt
```

然后运行：

```powershell
agn-type1-infer --input-csv my_one_spectrum.csv --output-dir outputs\my_object
```

### 批量光谱

把所有光谱写进同一张 CSV：

```csv
TARGETID,SPECTRUM_ID,spec_path
obj001,obj001_epoch1,spectra/obj001.txt
obj002,obj002_epoch1,spectra/obj002.txt
obj003,obj003_epoch1,spectra/obj003.txt
```

然后运行：

```powershell
agn-type1-infer --input-csv my_catalog.csv --output-dir outputs\my_catalog_run
```

### 指定 GPU 或 CPU

默认情况下，如果 PyTorch 能看到 CUDA，程序会自动使用 GPU。也可以手动指定：

```powershell
agn-type1-infer --input-csv my_catalog.csv --output-dir outputs\gpu_run --device cuda
```

```powershell
agn-type1-infer --input-csv my_catalog.csv --output-dir outputs\cpu_run --device cpu
```

### 调整阈值

更严格的 Type 1 catalog：

```powershell
agn-type1-infer `
  --input-csv my_catalog.csv `
  --output-dir outputs\strict_type1 `
  --type1-threshold 0.90
```

更宽松的 Type 1 review 样本：

```powershell
agn-type1-infer `
  --input-csv my_catalog.csv `
  --output-dir outputs\inclusive_review `
  --type1-low-threshold 0.20 `
  --type1-threshold 0.70
```

更严格的 NLS1/BLS1 子类 catalog：

```powershell
agn-type1-infer `
  --input-csv my_catalog.csv `
  --output-dir outputs\strict_subtypes `
  --nls1-threshold 0.90 `
  --bls1-threshold 0.10
```

### QC 设置

默认情况下，质量控制没有通过的光谱会进入 `QC_REVIEW`，不会直接进入正式 catalog。

如果你希望 QC 失败的光谱也照常分配 route，可以使用：

```powershell
agn-type1-infer `
  --input-csv my_catalog.csv `
  --output-dir outputs\allow_qc_fail `
  --allow-qc-fail-routing
```

这个选项要谨慎使用。如果用于论文或 catalog，需要明确说明。

## 输出文件

主输出文件是：

```text
two_stage_scores.csv
```

它保留输入顺序，每条输入光谱对应一行。

程序还会输出：

| 文件 | 内容 |
|---|---|
| `type1_catalog.csv` | 高置信 Type 1 样本 |
| `model_nls1_catalog.csv` | 高置信模型 NLS1 样本 |
| `model_bls1_catalog.csv` | 高置信模型 BLS1 样本 |
| `model_boundary_review.csv` | NLS1/BLS1 中间概率区，建议复核 |
| `ambiguous_type1_review.csv` | 中间 `P_Type1` 的 Type 1 候选复核样本 |
| `non_type1_or_fail_review.csv` | 低 `P_Type1` 样本；不等于自动 Type 2 |
| `qc_review.csv` | 质量控制未通过的样本 |
| `input_failed.csv` | 无法读取或无法预处理的样本 |
| `run_summary.json` | 本次运行的阈值、设备、路径和计数 |

完整字段说明见 [docs/INPUT_OUTPUT.md](docs/INPUT_OUTPUT.md)。

## 模型适用范围

模型只使用静止系 4500-5400 Angstrom 波段，不使用全光谱。

内部测试表现：

| 任务 | ROC AUC | average precision |
|---|---:|---:|
| broad-Hbeta / Type 1 | 0.9912 | 0.9974 |
| Type 1 内部 NLS1 vs BLS1 | 0.9948 | 0.9852 |

这些数值只描述内部测试分布。换到新的巡天、分辨率、红移范围、信噪比分布或预处理方式时，需要重新检查概率校准和完整性。

## 仓库结构

```text
.
|-- README.md
|-- README_zh-CN.md
|-- MODEL_CARD.md
|-- configs/default_thresholds.json
|-- docs/INPUT_OUTPUT.md
|-- examples/
|-- src/agn_type1_pipeline/
|-- weights/
|-- run_inference.py
|-- pyproject.toml
`-- requirements.txt
```

## 引用

本模型对应 AGN-Type 系列第二篇文章。论文信息确定后，请引用对应论文。预发表或内部使用阶段，可以引用仓库版本号、release tag 或 commit，并说明采用的概率阈值。

当前仓库是推理版本。训练代码计划在关联论文发表后作为后续版本补充发布。

## 许可证

目前还没有选择开源许可证。仓库正式公开前应增加 `LICENSE`；在此之前，默认不授予复用许可。
