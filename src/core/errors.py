"""
Core exceptions for the ArchiveFlowStudio application.
"""

class ArchiveFlowError(Exception):
    """Base class for application-specific errors."""
    pass

class ArchiveInterruptedError(ArchiveFlowError):
    """Raised when an archive operation is interrupted by the user."""
    pass
