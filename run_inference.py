import sys
from pathlib import Path


SOURCE_DIR = Path(__file__).resolve().parent / "src"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from agn_type1_pipeline.cli import main


if __name__ == "__main__":
    main()
