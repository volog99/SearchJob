from sqlalchemy import event
from sqlmodel import Session, create_engine, select

from searchjob import crud
from searchjob.core.config import settings
from searchjob.core.slow_writes import watch_writes
from searchjob.models import User, UserCreate

_is_sqlite = settings.DATABASE_URL.startswith("sqlite")
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    # i valori delle query (hash delle password, JSON del profilo) non finiscono negli errori né nel registro, che
    # «Indaga» manda all'AI
    hide_parameters=True,
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        # con WAL «NORMAL» è sicuro e molto più veloce di FULL; attese, cache e temporanei in memoria (P7)
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA cache_size=-20000")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.close()

    watch_writes(engine, 3)


def optimize_db() -> None:
    """All'avvio: SQLite aggiorna le statistiche degli indici che servono (P7)."""
    if _is_sqlite:
        from searchjob.quicksearch.index import install

        with engine.begin() as conn:
            install(conn)  # indice della ricerca veloce allineato anche dopo un ripristino (T6)
            conn.exec_driver_sql("PRAGMA optimize")


# make sure all SQLModel models are imported (searchjob.models) before initializing DB
# otherwise, SQLModel might fail to initialize relationships properly
# for more details: https://github.com/fastapi/full-stack-fastapi-template/issues/28


def init_db(session: Session) -> None:
    # Tables should be created with Alembic migrations
    # But if you don't want to use migrations, create
    # the tables un-commenting the next lines
    # from sqlmodel import SQLModel

    # This works because the models are already imported and registered from searchjob.models
    # SQLModel.metadata.create_all(engine)

    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
        )
        user = crud.create_user(session=session, user_create=user_in)
