# GitHub 上传步骤

发布目录：

```text
F:\AGN\type1_probability_pipeline
```

## 方案 A：直接使用普通 Git

当前六个权重文件都小于 GitHub 的单文件 100 MB 限制，可以直接提交：

```powershell
cd F:\AGN\type1_probability_pipeline
git init
git add .
git commit -m "Release two-stage Type1 and NLS1 inference pipeline"
git branch -M main
git remote add origin https://github.com/Lyc-yeye/agn-type1-probability-pipeline.git
git push -u origin main
```

这种方法最简单，但权重会永久进入 Git 历史，后续 clone 的仓库约增加 83 MB。

## 方案 B：使用 Git LFS

仓库长期维护时更推荐：

```powershell
cd F:\AGN\type1_probability_pipeline
git init
git lfs install
git lfs track "*.pt"
git add .gitattributes
git add .
git commit -m "Release two-stage Type1 and NLS1 inference pipeline"
git branch -M main
git remote add origin https://github.com/Lyc-yeye/agn-type1-probability-pipeline.git
git push -u origin main
```

推送后应在 GitHub 页面确认 `.pt` 文件由 LFS 管理，并从一个全新目录 clone 一次进行验证。

## 上传前替换

1. 确认两份 README 中的 GitHub 地址为真实仓库地址。
2. 核对 `LICENSE` 中的非商业科学研究使用条件及引用要求。
3. 核对 `CITATION.cff` 中 Paper II 的作者、题目和投稿状态；公开预印本或正式出版后更新引用。
4. 不要把本地科学数据、原始训练表或 `outputs/` 加入提交。

## 发布标签

首个版本可使用：

```powershell
git tag -a v0.1.0 -m "Inference preview"
git push origin v0.1.0
```

建议在 GitHub Release 页面附上：

- 模型用途和限制；
- 默认四个阈值；
- 六个权重的 `weights/SHA256SUMS.txt`；
- 对应论文状态或预印本链接。
