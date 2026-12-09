class DuplicateAgentError(ValueError):
    """An agent with this property id is already registered."""


class PoolStartError(Exception):
    """The run cannot start."""


class NoAgentsError(PoolStartError):
    """No agents are registered."""