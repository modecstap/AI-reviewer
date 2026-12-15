class DuplicateHandlerError(ValueError):
    """A handler for this requirement type is already registered."""


class UnhandledRequirementError(LookupError):
    """No handler is registered for this requirement type."""


class UnknownMessageError(TypeError):
    """The message is neither a requirement nor a fact."""