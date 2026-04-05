"""
logger.py – Structured logging.
Uses loguru if available, falls back to stdlib logging.
"""
import sys
import logging

try:
    from loguru import logger as _loguru_logger
    _USE_LOGURU = True
except ImportError:
    _USE_LOGURU = False

_configured = False


class _StdlibAdapter:
    """Thin loguru-like wrapper around stdlib logging."""
    def __init__(self, name: str):
        self._log = logging.getLogger(name)
        if not self._log.handlers:
            h = logging.StreamHandler(sys.stdout)
            h.setFormatter(logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s – %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            ))
            self._log.addHandler(h)
            self._log.setLevel(logging.DEBUG)

    def debug(self, msg, *a, **kw):   self._log.debug(str(msg))
    def info(self, msg, *a, **kw):    self._log.info(str(msg))
    def warning(self, msg, *a, **kw): self._log.warning(str(msg))
    def error(self, msg, *a, **kw):   self._log.error(str(msg))
    def success(self, msg, *a, **kw): self._log.info("✅ " + str(msg))
    def bind(self, **kw):             return self


def get_logger(name: str = "scraper"):
    if _USE_LOGURU:
        global _configured
        if not _configured:
            try:
                import config
                _loguru_logger.remove()
                fmt = ("<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                       "<level>{level: <8}</level> | "
                       "<cyan>{name}</cyan>:<cyan>{line}</cyan> – <level>{message}</level>")
                _loguru_logger.add(sys.stdout, format=fmt, level=config.LOG_LEVEL, colorize=True)
                _loguru_logger.add(config.LOG_FILE, format=fmt, level=config.LOG_LEVEL,
                                   rotation="10 MB", retention="7 days", compression="zip")
            except Exception:
                pass
            _configured = True
        return _loguru_logger.bind(name=name)
    return _StdlibAdapter(name)
