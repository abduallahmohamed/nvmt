"""Errors raised by nvmt. Every message says what to change."""


class NvmtError(ValueError):
    """Base class: catch this to catch every error nvmt raises on purpose."""


class ConfigError(NvmtError):
    """A setting is missing, misspelled or impossible."""


class DataError(NvmtError):
    """A file or a stream cannot be read as given."""


class TimeOrderError(NvmtError):
    """IMU samples went backwards in time."""


class DataWarning(UserWarning):
    """Something in a file was not used."""
