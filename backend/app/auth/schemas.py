"""Request and response bodies for the auth endpoints.

StrictStr rejects non-string values (numbers, lists, null) instead of coercing
them. The outer max_length caps oversized input before the regex rules run;
the precise limits live in validation.py.
"""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, StrictStr, StringConstraints

from .roles import Role
from .validation import validate_email, validate_login_password, validate_new_password

Email = Annotated[StrictStr, Field(max_length=320), AfterValidator(validate_email)]

# Smart notification timing: the patient's heads-up time, in whole minutes. The database
# enforces the same range (UserProfile.notify_lead_minutes CHECK).
DEFAULT_NOTIFY_LEAD_MINUTES = 10
MIN_NOTIFY_LEAD_MINUTES = 1
MAX_NOTIFY_LEAD_MINUTES = 60
_LEAD_RANGE_MESSAGE = (
    f"Choose a heads-up time between {MIN_NOTIFY_LEAD_MINUTES} and {MAX_NOTIFY_LEAD_MINUTES} minutes."
)


def _reject_null(value: object) -> object:
    # Leaving the field out keeps the saved value; an explicit null is a mistake.
    if value is None:
        raise ValueError(_LEAD_RANGE_MESSAGE)
    return value


def _check_lead_range(value: int) -> int:
    if not MIN_NOTIFY_LEAD_MINUTES <= value <= MAX_NOTIFY_LEAD_MINUTES:
        raise ValueError(_LEAD_RANGE_MESSAGE)
    return value


# The null check wraps the Optional, so it sees an explicit null before the union accepts it.
NotifyLeadMinutes = Annotated[
    Annotated[StrictInt, AfterValidator(_check_lead_range)] | None, BeforeValidator(_reject_null),
]


class _Request(BaseModel):
    # Unknown fields are an error, so a client can't slip in {"role": "admin"}.
    model_config = ConfigDict(extra="forbid")


class ProfileDetails(_Request):
    full_name: Annotated[StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    contact_info: Annotated[StrictStr, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    preferences: Annotated[StrictStr, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    # Optional on input: omitted means "keep the saved value" (or the default for a new account).
    # Defaults aren't validated, so None here only ever means "not sent".
    notify_lead_minutes: NotifyLeadMinutes = None


class RegisterRequest(ProfileDetails):
    email: Email
    password: Annotated[StrictStr, Field(max_length=256), AfterValidator(validate_new_password)]


class LoginRequest(_Request):
    email: Email
    password: Annotated[StrictStr, Field(max_length=256), AfterValidator(validate_login_password)]


class UserOut(BaseModel):
    id: str
    email: str
    role: Role


class ProfileOut(ProfileDetails):
    user_id: str
    email: str
    notify_lead_minutes: int = DEFAULT_NOTIFY_LEAD_MINUTES


class AuthResponse(BaseModel):
    """Returned by login and register. Send `token` as "Authorization: Bearer <token>"."""

    token: str
    expires_at: datetime
    user: UserOut
