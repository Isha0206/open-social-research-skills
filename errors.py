"""Error types. Each carries a stable machine-readable code and an exit code so agents can branch on them."""

from __future__ import annotations


class SocialFetchError(Exception):
    code = "error"
    exit_code = 1

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message)
        self.message = message
        self.hint = hint

    def to_dict(self) -> dict:
        out = {"error": self.code, "message": self.message}
        if self.hint:
            out["hint"] = self.hint
        return out


class NetworkError(SocialFetchError):
    """Could not reach the host at all (offline, proxy, DNS, timeout). Not a platform decision."""

    code = "network_error"

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message, hint or "Check the internet connection or proxy, then retry.")


class ConfigError(SocialFetchError):
    code = "config_error"
    exit_code = 2


class NotFound(SocialFetchError):
    code = "not_found"
    exit_code = 3


class Blocked(SocialFetchError):
    """The platform refused us: rate limit, login wall or bot check. Retrying immediately will not help."""

    code = "blocked"
    exit_code = 4


class RateLimited(Blocked):
    code = "rate_limited"


class LoginRequired(Blocked):
    code = "login_required"


class MissingDependency(SocialFetchError):
    code = "missing_dependency"
    exit_code = 5


BROWSER_FALLBACK_HINT = (
    "Fall back to the agent's browser (e.g. Claude in Chrome) and read the public page, "
    "or wait 15-30 minutes before retrying."
)


def missing(extra: str, module: str) -> MissingDependency:
    return MissingDependency(
        f"This command needs the optional dependency '{module}'.",
        hint=f"pip install 'socialfetch[{extra}]'",
    )
