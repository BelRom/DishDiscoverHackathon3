import logging
from fastapi.templating import Jinja2Templates
from pathlib import Path

log = logging.getLogger(__name__)

def init_templates(templates_dir: Path) -> Jinja2Templates:
    try:
        return Jinja2Templates(directory=str(templates_dir))
    except Exception as e:
        log.critical("Template init error: %s", str(e))
        raise
