"""SQLite SQLAlchemy engine, session factory, WAL configuration, and initial seeding."""

from __future__ import annotations

from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.config import get_settings
from backend.models.entities import AppSettings, Base, Collection

SUGGESTED_COLLECTIONS = [
    {
        "name": "JSOMTECH Brand Identity",
        "slug": "jsomtech-brand-identity",
        "category": "Branding",
        "description": "Core brand marks, typography showcases, identity guidelines, and signature visual campaigns for JSOMTECH.",
        "behance_project_title": "JSOMTECH — Brand Identity & Visual System",
        "behance_tags": "Branding,Brand Identity,Graphic Design,Visual Identity,JSOMTECH,Technology",
    },
    {
        "name": "E-Madaaris Campaign",
        "slug": "e-madaaris-campaign",
        "category": "Campaign Design",
        "description": "Promotional posters, launch visuals, feature spotlights, and educational campaign graphics for the E-Madaaris platform.",
        "behance_project_title": "E-Madaaris — Digital Education Platform Campaign",
        "behance_tags": "Campaign Design,EdTech,Poster Design,Social Media,E-Madaaris,JSOMTECH",
    },
    {
        "name": "Software Promotion Designs",
        "slug": "software-promotion-designs",
        "category": "Product Marketing",
        "description": "Product launch posters, SaaS feature announcements, and digital solution showcase designs.",
        "behance_project_title": "JSOMTECH Software Solutions — Product Promotion Series",
        "behance_tags": "Software,SaaS,Product Design,Marketing Graphics,UI Showcase,JSOMTECH",
    },
    {
        "name": "Technology Announcements",
        "slug": "technology-announcements",
        "category": "Digital Communication",
        "description": "Tech milestone announcements, innovation spotlights, event visuals, and industry insights.",
        "behance_project_title": "Technology & Innovation Announcements — JSOMTECH",
        "behance_tags": "Technology,Innovation,Typography,Poster Series,Announcements,JSOMTECH",
    },
    {
        "name": "Social Media Graphics",
        "slug": "social-media-graphics",
        "category": "Social Media",
        "description": "Curated Facebook posters, carousels, seasonal greetings, and engagement graphics.",
        "behance_project_title": "JSOMTECH Social Media Visual Archive",
        "behance_tags": "Social Media Design,Carousel,Posters,Digital Marketing,Content Design",
    },
    {
        "name": "Corporate Branding",
        "slug": "corporate-branding",
        "category": "Corporate Design",
        "description": "Executive communications, corporate milestones, partnerships, and institutional graphic assets.",
        "behance_project_title": "JSOMTECH Corporate Branding & Communications",
        "behance_tags": "Corporate Branding,Enterprise Design,Visual Communication,JSOMTECH",
    },
]

DEFAULT_APP_SETTINGS = [
    ("meta_graph_api_version", "", False, "Configured Meta Graph API version (e.g., v22.0)"),
    ("download_timeout_seconds", "60", False, "HTTP request timeout in seconds"),
    ("download_max_retries", "4", False, "Maximum retry attempts for temporary failures"),
    ("api_request_delay_seconds", "0.35", False, "Polite delay between Meta API pagination requests"),
    ("fetch_high_res_photos", "true", False, "Inspect /{photo_id}?fields=images for maximum original resolution"),
    ("posts_endpoint", "published_posts", False, "Meta Page posts edge: published_posts or posts"),
]


def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=15000")
    finally:
        cursor.close()


def create_db_engine(database_url: Optional[str] = None) -> Engine:
    settings = get_settings()
    if database_url is None:
        settings.db_file.parent.mkdir(parents=True, exist_ok=True)
        database_url = settings.database_url

    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )
    if database_url.startswith("sqlite"):
        event.listen(engine, "connect", _set_sqlite_pragmas)
    return engine


engine: Engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(target_engine: Optional[Engine] = None) -> None:
    """Create all tables and seed suggested Behance collections & default settings."""
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    session_factory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with session_factory() as db:
        seed_initial_data(db)


def seed_initial_data(db: Session) -> None:
    """Insert suggested Behance collections and baseline settings idempotently."""
    for item in SUGGESTED_COLLECTIONS:
        exists = db.query(Collection).filter(Collection.slug == item["slug"]).first()
        if not exists:
            draft = (
                f"A curated selection of visual designs created by JSOMTECH – Digital Solutions & Technology Innovation "
                f"for {item['name']}. Preserved in original resolution via JSOMTECH MEDIA ARCHIVE.\n\n"
                f"Website: https://jsomtech.com\nFacebook: https://www.facebook.com/Jsomtech"
            )
            db.add(
                Collection(
                    name=item["name"],
                    slug=item["slug"],
                    category=item["category"],
                    description=item["description"],
                    is_suggested=True,
                    behance_project_title=item["behance_project_title"],
                    behance_description_draft=draft,
                    behance_tags=item["behance_tags"],
                )
            )

    settings = get_settings()
    for key, default_val, is_secret, desc in DEFAULT_APP_SETTINGS:
        exists = db.query(AppSettings).filter(AppSettings.key == key).first()
        if not exists:
            val = default_val
            if key == "meta_graph_api_version":
                val = settings.effective_graph_api_version
            elif key == "download_timeout_seconds":
                val = str(settings.download_timeout_seconds)
            elif key == "download_max_retries":
                val = str(settings.download_max_retries)
            elif key == "api_request_delay_seconds":
                val = str(settings.api_request_delay_seconds)
            db.add(AppSettings(key=key, value=val, is_secret=is_secret, description=desc))

    db.commit()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
