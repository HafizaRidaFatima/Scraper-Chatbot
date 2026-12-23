import logging
import time
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database.connection import SessionLocal, get_db
from backend.database.models import (
    Message,
    SitePage,
    site as Site,
    user as User,
)
from backend.schemas.scraper import (
    ScrapeRequest,
    ScrapeResponse,
    SiteInfo,
    SitePageInfo,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def _process_scrape(
    site_id: int,
    url: str,
    mode: Literal["specific", "whole"],
) -> None:
    db = SessionLocal()
    pages_count = 0
    try:
        site_record = db.query(Site).filter(Site.id == site_id).first()
        if site_record is None:
            return

        site_record.status = "processing"
        site_record.error = None
        db.commit()

        from backend.ingestion.chunks import split_text
        from backend.ingestion.vector_store import save_chunks
        from backend.scraper.choose_mode import scrape

        scrape_started_at = time.perf_counter()
        pages = scrape(url, mode)
        logger.info(
            "Scraped %s pages for site %s in %.2fs",
            len(pages),
            site_id,
            time.perf_counter() - scrape_started_at,
        )
        pages_count = len(pages)

        chunks = []
        for page in pages:
            if page["extraction_status"] != "extracted":
                continue
            header = f"Page: {page['title'] or ''}\nURL: {page['url']}\n"
            for chunk in split_text(page["text"]):
                chunk_text = header + chunk
                chunks.append(chunk_text)

        # FIX: agar koi readable text nahi mila to purana index delete NAHI hoga.
        if not chunks:
            raise ValueError("No readable text could be extracted from the website.")

        # Naya data tayyar hai, ab purana index replace karein.
        db.query(SitePage).filter(SitePage.site_id == site_id).delete(
            synchronize_session=False
        )
        db.add_all(
            [
                SitePage(
                    site_id=site_id,
                    url=page["url"],
                    title=page["title"] or None,
                    extraction_status=page["extraction_status"],
                    extracted_chars=len(page["text"]),
                )
                for page in pages
            ]
        )
        db.query(Message).filter(Message.site_id == site_id).delete(
            synchronize_session=False
        )

        indexing_started_at = time.perf_counter()
        save_chunks(db, site_id, chunks)
        logger.info(
            "Indexed %s chunks for site %s in %.2fs",
            len(chunks),
            site_id,
            time.perf_counter() - indexing_started_at,
        )
        from voice.retrieval import clear_voice_cache

        clear_voice_cache(site_id)

        site_record = db.query(Site).filter(Site.id == site_id).first()
        if site_record is not None:
            site_record.status = "ready"
            site_record.error = None
            site_record.pages_count = pages_count
            db.commit()
    except Exception as error:
        db.rollback()
        logger.exception("Scrape job failed for site %s", site_id)
        site_record = db.query(Site).filter(Site.id == site_id).first()
        if site_record is not None:
            site_record.status = "failed"
            site_record.error = str(error)[:1000]
            site_record.pages_count = pages_count
            db.commit()
    finally:
        db.close()


@router.post(
    "/scraper",
    response_model=ScrapeResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_scrape(
    request: ScrapeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScrapeResponse:
    url = str(request.url)
    site_query = db.query(Site).filter(Site.url == url)
    site_record = site_query.filter(Site.user_id == current_user.id).first()
    if site_record is None:
        site_record = site_query.filter(Site.user_id.is_(None)).first()
    if site_record is not None:
        if site_record.status in {"pending", "processing"}:
            raise HTTPException(status_code=409, detail="This site is already being scraped")
        site_record.user_id = current_user.id
        site_record.name = url
        site_record.mode = request.mode
        site_record.status = "pending"
        site_record.error = None
        site_record.pages_count = 0
    else:
        site_record = Site(
            name=url,
            url=url,
            user_id=current_user.id,
            mode=request.mode,
            status="pending",
            pages_count=0,
        )
        db.add(site_record)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This URL is already registered to your account",
        ) from None

    db.refresh(site_record)
    background_tasks.add_task(_process_scrape, site_record.id, url, request.mode)
    return ScrapeResponse(
        site_id=site_record.id,
        status=site_record.status,
        pages_count=site_record.pages_count,
    )


@router.get("/sites", response_model=list[SiteInfo])
def list_sites(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Site]:
    return (
        db.query(Site)
        .filter(Site.user_id == current_user.id)
        .order_by(Site.created_at.desc())
        .all()
    )


@router.get("/sites/{site_id}/pages", response_model=list[SitePageInfo])
def list_site_pages(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SitePage]:
    site_record = (
        db.query(Site)
        .filter(Site.id == site_id, Site.user_id == current_user.id)
        .first()
    )
    if site_record is None:
        raise HTTPException(status_code=404, detail="Site not found")

    return (
        db.query(SitePage)
        .filter(SitePage.site_id == site_id)
        .order_by(SitePage.id.asc())
        .all()
    )

