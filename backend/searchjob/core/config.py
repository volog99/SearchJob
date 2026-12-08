import warnings
from typing import Literal, Self

from pydantic import (
    AliasChoices,
    EmailStr,
    Field,
    computed_field,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        env_file="../.env",
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://localhost:5173"
    FASTAPI_ENV: Literal["development"] | None = None

    PROJECT_NAME: str = "SearchJob"
    START_WORKER: bool = True
    SERVER_LOG: bool = True  # registro a rotazione in data/logs/server.log (spento nei test)
    SCHEDULE_SEARCH: bool = True  # ricerca giornaliera e scoperta fonti automatiche (spente negli E2E)
    ROUTING_ENABLED: bool = True  # tragitti su strada via OSRM (spenti negli E2E: si usa la stima)
    SOURCES_ONLINE: bool = True  # le fonti di una ricerca leggono in rete (spente nei test e negli E2E: client finto)
    SYSTEM_NOTICES: bool = True  # avvisi del sistema operativo (spenti nei test e negli E2E: nessun processo vero)
    RESTART_ON_APPLY: bool = False  # vero solo con scripts/avvio.sh: dopo «Applica» l'app esce con codice 3 e riparte
    UPDATE_ON_EXIT: bool = False  # vero solo con avvia.ps1: controlla le versioni nuove, «Aggiorna» esce con codice 4
    ALLOW_PRIVATE_URLS: bool = False  # solo per prove locali: consente pagine su localhost/rete di casa
    DATABASE_URL: str = "sqlite:///../data/searchjob.db"
    # Registro del collaudo (spec finestra-collaudo): cartella condivisa dai due server, di serie <dati>/collaudo,
    # e colonna che questo server scrive («capo» sull'installazione, «carlo» sulla copia).
    COLLAUDO_DIR: str | None = Field(
        default=None, validation_alias=AliasChoices("SEARCHJOB_COLLAUDO_DIR", "COLLAUDO_DIR"))
    COLLAUDO_COLONNA: Literal["carlo", "capo"] = Field(
        default="capo", validation_alias=AliasChoices("SEARCHJOB_COLLAUDO_COLONNA", "COLLAUDO_COLONNA"))
    # Agganci solo di prova (spec missioni-collaudo, «Prove»), di serie spenti: cartella di voci e missioni (di serie
    # docs/collaudo), json `{"unite": {...}, "novita": N}` al posto di git (fetch spento), fetch di origin/main.
    COLLAUDO_DOCS_DIR: str | None = Field(
        default=None, validation_alias=AliasChoices("SEARCHJOB_COLLAUDO_DOCS_DIR", "COLLAUDO_DOCS_DIR"))
    COLLAUDO_GIT_FINTO: str | None = Field(
        default=None, validation_alias=AliasChoices("SEARCHJOB_COLLAUDO_GIT_FINTO", "COLLAUDO_GIT_FINTO"))
    COLLAUDO_FETCH: bool = Field(
        default=True, validation_alias=AliasChoices("SEARCHJOB_COLLAUDO_FETCH", "COLLAUDO_FETCH"))


    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    SMTP_PORT: int = 587
    SMTP_HOST: str | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAILS_FROM_EMAIL: EmailStr | None = None
    EMAILS_FROM_NAME: str | None = None

    @model_validator(mode="after")
    def _set_default_emails_from(self) -> Self:
        if not self.EMAILS_FROM_NAME:
            self.EMAILS_FROM_NAME = self.PROJECT_NAME
        return self

    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48

    @computed_field  # type: ignore[prop-decorator]
    @property
    def emails_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.EMAILS_FROM_EMAIL)

    EMAIL_TEST_USER: EmailStr = "test@example.com"
    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_PASSWORD: str

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value == "changethis":
            message = (
                f'The value of {var_name} is "changethis", '
                "for security, please change it, at least for deployments."
            )
            if self.FASTAPI_ENV == "development":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        self._check_default_secret(
            "FIRST_SUPERUSER_PASSWORD", self.FIRST_SUPERUSER_PASSWORD
        )

        return self


settings = Settings()  # type: ignore # ty: ignore[unused-ignore-comment]
