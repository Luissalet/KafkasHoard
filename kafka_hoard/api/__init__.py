"""API routers (the agent's one is built in ``main.py``, with the app's proposals)."""

from .documents import router as documents_router
from .dossier import router as dossier_router
from .health import router as health_router
from .health import status_router
from .letters import router as letters_router
from .ui import router as ui_router
from .workshop import router as workshop_router

ROUTERS = [health_router, status_router, ui_router, documents_router, dossier_router, letters_router, workshop_router]
