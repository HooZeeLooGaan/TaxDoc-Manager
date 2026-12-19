class GoogleReauthRequiredError(Exception):
    """Raised when the Google refresh token is expired, revoked, or invalid."""

    def __init__(self, message: str = "Google Drive authentication expired. Please reconnect."):
        super().__init__(message)
        self.code = "GOOGLE_REAUTH_REQUIRED"
        self.message = message