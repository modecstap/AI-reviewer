from ai_reviewer.errors import ReviewError


class DuplicateAgentError(ValueError):
    """An agent with this property id is already registered."""


class PoolStartError(ReviewError):
    """The run cannot start."""


class NoAgentsError(PoolStartError):
    """No agents are registered."""