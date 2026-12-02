# GitHub release checklist

## Before creating the public repository

- Confirm the non-commercial scientific research terms in `LICENSE`.
- Confirm the repository URL in both README files.
- Confirm Paper II's submitted-manuscript metadata in `CITATION.cff`; update it when a public preprint or publication is available.
- Confirm that the six weight files are intended for public release.
- Remove any accidentally generated `outputs/`, spectra, FITS files, or catalogs.

## Recommended first release

```text
v0.1.0 - inference preview
```

Include:

- source code under `src/`;
- six frozen inference checkpoints under `weights/` or as release assets;
- README files;
- model card;
- input/output schema;
- example catalog and synthetic smoke-test generator.

Do not include:

- private training catalogs;
- original local `runs/` directories;
- absolute-path internal analysis scripts;
- full training code until it has been cleaned and documented;
- unpublished large science catalogs unless explicitly selected for release.

## Weight hosting options

Preferred:

1. upload checkpoints to a tagged GitHub Release;
2. keep a small download manifest in `weights/`;
3. optionally publish checksums.

Simple first version:

1. commit each checkpoint with Git LFS;
2. track with `git lfs track "*.pt"`;
3. verify that clones retrieve the actual files, not only LFS pointers.

The current individual checkpoints are below GitHub's 100 MB per-file limit,
but storing them in normal Git will make repository history permanently large.
