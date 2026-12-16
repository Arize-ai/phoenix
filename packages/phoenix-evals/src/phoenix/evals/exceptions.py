__all__ = [
    "PhoenixContextLimitExceeded",
    "PhoenixException",
    "PhoenixTemplateMappingError",
    "PhoenixUnsupportedAudioFormat",
    "PhoenixUnsupportedImageFormat",
]


class PhoenixException(Exception):
    pass


class PhoenixContextLimitExceeded(PhoenixException):
    pass


class PhoenixTemplateMappingError(PhoenixException):
    pass


class PhoenixUnsupportedAudioFormat(PhoenixException):
    pass


class PhoenixUnsupportedImageFormat(PhoenixException):
    pass
