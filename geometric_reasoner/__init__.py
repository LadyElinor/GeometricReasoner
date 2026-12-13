"""Public prediction interfaces."""

from .logic import solve
from .model import Model, default_model, load
from .semantic import semantic
from .spatial import locate

__all__ = ["Model", "default_model", "load", "locate", "semantic", "solve"]
