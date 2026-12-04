class LeaveDeskError(Exception):
    """Base class for all LeaveDesk errors."""


class InvalidLeaveRequestError(LeaveDeskError):
    pass


class PolicyViolationError(LeaveDeskError):
    pass


class InsufficientBalanceError(LeaveDeskError):
    pass


class OverlappingLeaveError(LeaveDeskError):
    pass


class TeamTooShortError(LeaveDeskError):
    """Approving would leave too few people of the department at work."""


class InvalidTransitionError(LeaveDeskError):
    pass


class NotFoundError(LeaveDeskError):
    pass


class NotAllowedError(LeaveDeskError):
    pass


class StaleRequestError(LeaveDeskError):
    def __init__(self):
        super().__init__("the request was changed by someone else, reload it")


class BadRequestError(LeaveDeskError):
    pass
