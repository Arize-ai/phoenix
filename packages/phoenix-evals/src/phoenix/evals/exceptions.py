__all__ = [
    "PhoenixException",
    "PhoenixTemplateMappingError",
]


class PhoenixException(Exception):
    pass


class PhoenixContextLimitExceeded(PhoenixException):
    pass


class PhoenixTemplateMappingError(PhoenixException):
    pass


class PhoenixTemplateRenderError(PhoenixException, ValueError):
    """A template field that the f-string formatter refuses to render.

    The message names the field as written in the template. It never includes
    a variable's value.
    """


class PhoenixUnsupportedAudioFormat(PhoenixException):
    pass


class PhoenixUnsupportedImageFormat(PhoenixException):
    pass
