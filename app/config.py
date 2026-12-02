import os


class Config:
    # Au-delà, Flask répond 413 sans lire le corps.
    MAX_CONTENT_LENGTH = 1024 * 1024
    DATABASE = os.environ.get("VINCITASKS_DB", "vincitasks.db")
    APP_VERSION = os.environ.get("APP_VERSION", "0.1.0")
    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    STORAGE_ACCESS_KEY_ID = os.environ.get("STORAGE_ACCESS_KEY_ID", "")
    STORAGE_SECRET_ACCESS_KEY = os.environ.get("STORAGE_SECRET_ACCESS_KEY", "")
