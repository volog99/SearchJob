import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import EmailStr
from sqlmodel import Field, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    is_superuser: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)
    date_format: Literal["numerico", "esteso", "iso"] | None = None  # come si scrivono le date per questo utente


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    date_format: str = Field(default="numerico", max_length=10)  # numerico | esteso | iso (Impostazioni › Generale)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None
    date_format: str = "numerico"


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: uuid.UUID | None = None
    pwd: str | None = None  # impronta della password al momento dell'accesso


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)
from searchjob.actions.models import ActionLog  # noqa: E402,F401
from searchjob.affinity.models import JobVector, ProfileVector  # noqa: E402,F401
from searchjob.agent_errors.models import AgentError, RoleRule  # noqa: E402,F401
from searchjob.ai.models import (  # noqa: E402,F401
    AiCall,
    AiSettings,
    ProviderConnection,
    RoleConfig,
    RoleSetting,
)
from searchjob.applications import auto_apply as _auto_apply  # noqa: E402,F401  (registra «autoapply.prepare»)
from searchjob.applications.forms.models import FormLearning, FormRecipe  # noqa: E402,F401
from searchjob.applications.models import (  # noqa: E402,F401
    Application,
    ApplicationEvent,
    InterviewDebrief,
    InterviewPrep,
    MailAccount,
)
from searchjob.applications.profile_letter import ProfileLetter  # noqa: E402,F401
from searchjob.assistant.devmode.models import DevChange  # noqa: E402,F401
from searchjob.assistant.feedback import Feedback  # noqa: E402,F401
from searchjob.assistant.models import ChatMessage, Conversation  # noqa: E402,F401
from searchjob.catalog.decisions import CatalogDecision  # noqa: E402,F401
from searchjob.checks.models import Finding  # noqa: E402,F401
from searchjob.commute.models import FuelPrice, RouteCache  # noqa: E402,F401
from searchjob.companies.models import (  # noqa: E402,F401
    AgencyEnrollment,
    Company,
    CompanyBlock,
    CompanyContact,
    CompanyPreferred,
    Outreach,
)
from searchjob.connectors.models import Connector  # noqa: E402,F401
from searchjob.contacts.models import (  # noqa: E402,F401
    Contact,
    ContactEvent,
    ContactLink,
    ContactReminder,
)
from searchjob.core.audit import Audit  # noqa: E402,F401
from searchjob.core.keys_models import KeyStatus, KeyUsage, ServiceKey  # noqa: E402,F401
from searchjob.core.tasks import Task  # noqa: E402,F401
from searchjob.core.vault import Secret, VaultMeta  # noqa: E402,F401  (registra le tabelle)
from searchjob.courses.models import CourseResult, CourseTaken  # noqa: E402,F401
from searchjob.cv.models import CvTranslation, GeneratedCV  # noqa: E402,F401
from searchjob.documents.models import Document  # noqa: E402,F401
from searchjob.inquiry.models import Inquiry, InquiryEvidence, InquirySubject  # noqa: E402,F401
from searchjob.insights.models import ApplicationVariant, Experiment, InsightProposal  # noqa: E402,F401
from searchjob.jobs.models import Job, JobMatch  # noqa: E402,F401
from searchjob.jobs.saved_search import SavedSearch  # noqa: E402,F401
from searchjob.jobs.site_learning import SiteLearning  # noqa: E402,F401
from searchjob.mail.models import MailSeen  # noqa: E402,F401
from searchjob.notes.models import Note, NoteLink, NoteVersion  # noqa: E402,F401
from searchjob.notifications.models import Notification  # noqa: E402,F401
from searchjob.obligations.models import ObligationDone, ObligationNotice, Summons  # noqa: E402,F401
from searchjob.offers.models import OfferDetails  # noqa: E402,F401
from searchjob.plugins.models import Plugin  # noqa: E402,F401
from searchjob.profiles.answers import Answer, AnswerAlias  # noqa: E402,F401
from searchjob.profiles.models import Profile  # noqa: E402,F401
from searchjob.profiles.proposals import Proposal  # noqa: E402,F401
from searchjob.profiles.stories import Story  # noqa: E402,F401
from searchjob.settings.models import AppSettings, SettingChange  # noqa: E402,F401
from searchjob.useractions.models import UserAction  # noqa: E402,F401
