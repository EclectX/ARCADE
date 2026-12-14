import logging as log

def setup_worker_logging(level: str = "CRITICAL"):
    logger = log.getLogger()
    logger.handlers.clear()
    logger.setLevel(getattr(log, level, log.CRITICAL))
    handler = log.StreamHandler()
    handler.setLevel(getattr(log, level, log.CRITICAL))
    formatter = log.Formatter("[%(levelname)s/%(processName)s] %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
