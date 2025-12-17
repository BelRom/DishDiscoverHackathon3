from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]  # .../app
PROJECT_ROOT = BASE_DIR.parent                  # корень проекта (где templates/, mails/ и т.д.)
