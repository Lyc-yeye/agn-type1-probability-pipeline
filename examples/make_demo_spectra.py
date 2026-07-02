from pathlib import Path

import numpy as np


def gaussian(wavelength, center, sigma, amplitude):
    return amplitude * np.exp(-0.5 * ((wavelength - center) / sigma) ** 2)


def main():
    outdir = Path(__file__).parent / "generated_spectra"
    outdir.mkdir(parents=True, exist_ok=True)
    wavelength = np.linspace(4450.0, 5450.0, 1300)
    rng = np.random.default_rng(42)

    broad = (
        1.0
        + gaussian(wavelength, 4861.0, 28.0, 0.75)
        + gaussian(wavelength, 4861.0, 2.5, 0.45)
        + gaussian(wavelength, 4959.0, 2.0, 0.50)
        + gaussian(wavelength, 5007.0, 2.2, 1.45)
        + rng.normal(0.0, 0.025, wavelength.size)
    )
    weak = (
        1.0
        + gaussian(wavelength, 4861.0, 2.5, 0.20)
        + gaussian(wavelength, 4959.0, 2.0, 0.20)
        + gaussian(wavelength, 5007.0, 2.2, 0.60)
        + rng.normal(0.0, 0.04, wavelength.size)
    )
    np.savetxt(outdir / "demo_type1.txt", np.column_stack([wavelength, broad]))
    np.savetxt(outdir / "demo_weak.txt", np.column_stack([wavelength, weak]))
    print(f"Wrote demo spectra to {outdir}")


if __name__ == "__main__":
    main()
