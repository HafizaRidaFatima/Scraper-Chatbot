import logging
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database.connection import SessionLocal, get_db
from backend.database.models import (
    ChatHistory,
    ChatJob,
    site as Site,
    user as User,
)
from backend.schemas.chat import (
    ChatJobCreated,
    ChatJobStatus,
    ChatRequest,
    ChatResponse,
)

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post(
    "/chat",
    response_model=ChatJobCreated,
    status_code=status.HTTP_202_ACCEPTED,
)
def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatJobCreated:
    site_record = (
        db.query(Site)
        .filter(
            Site.id == request.site_id,
            Site.user_id == current_user.id,
        )
        .first()
    )
    if site_record is None:
        raise HTTPException(status_code=404, detail="Site not found")
    if site_record.status != "ready":
        raise HTTPException(status_code=409, detail="Site is not ready for chat")

    job = ChatJob(
        user_id=current_user.id,
        site_id=request.site_id,
        question=request.question,
        status="pending",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(_process_chat_job, job.id)
    return ChatJobCreated(job_id=job.id, status=job.status)


def _process_chat_job(job_id: int) -> None:
    job_started_at = time.perf_counter()
    db = SessionLocal()
    try:
        job = db.query(ChatJob).filter(ChatJob.id == job_id).first()
        if job is None:
            return

        job.status = "processing"
        db.commit()

        site_record = (
            db.query(Site)
            .filter(
                Site.id == job.site_id,
                Site.user_id == job.user_id,
            )
            .first()
        )
        if site_record is None:
            raise LookupError("Site not found")
        if site_record.status != "ready":
            raise RuntimeError("Site is not ready for chat")

        history_records = (
            db.query(ChatHistory)
            .filter(
                ChatHistory.user_id == job.user_id,
                ChatHistory.site_id == job.site_id,
            )
            .order_by(ChatHistory.created_at.desc(), ChatHistory.id.desc())
            .limit(6)
            .all()
        )
        history = [
            {"role": record.role, "content": record.content}
            for record in reversed(history_records)
        ]

        model_setup_started_at = time.perf_counter()
        from backend.query.answer import answer, small_talk_response
        small_talk = small_talk_response(job.question)
        if small_talk is not None:
            result = ChatResponse(answer=small_talk, sources=[])
        else:
            from backend.query.rerank import rerank
            from backend.query.retrieve import (
                is_visual_caption_question,
                is_site_overview_question,
                retrieve,
                retrieve_all,
            )

            logger.info(
                "Chat job %s loaded retrieval models in %.2fs",
                job_id,
                time.perf_counter() - model_setup_started_at,
            )
            retrieval_started_at = time.perf_counter()
            if is_site_overview_question(job.question):
                chunks = retrieve_all(db, job.site_id)
            elif is_visual_caption_question(job.question):
                chunks = retrieve(db, job.site_id, job.question)
            else:
                chunks = rerank(
                    job.question,
                    retrieve(db, job.site_id, job.question),
                )
            logger.info(
                "Chat job %s retrieved and reranked %s chunks in %.2fs",
                job_id,
                len(chunks),
                time.perf_counter() - retrieval_started_at,
            )
            if not chunks:
                raise LookupError(
                    "No readable website content is indexed. Re-scrape the website "
                    "and make sure it contains accessible text."
                )

            answer_started_at = time.perf_counter()
            result = answer(db, job.site_id, job.question, chunks, history)
            logger.info(
                "Chat job %s generated an answer in %.2fs",
                job_id,
                time.perf_counter() - answer_started_at,
            )
        db.add_all(
            [
                ChatHistory(
                    user_id=job.user_id,
                    site_id=job.site_id,
                    role="user",
                    content=job.question,
                    sources=[],
                ),
                ChatHistory(
                    user_id=job.user_id,
                    site_id=job.site_id,
                    role="assistant",
                    content=result.answer,
                    sources=result.sources,
                ),
            ]
        )
        job.status = "completed"
        job.answer = result.answer
        job.sources = result.sources
        job.error = None
        db.commit()
        logger.info(
            "Chat job %s completed in %.2fs",
            job_id,
            time.perf_counter() - job_started_at,
        )
    except Exception as error:
        db.rollback()
        logger.exception("Chat job %s failed", job_id)
        job = db.query(ChatJob).filter(ChatJob.id == job_id).first()
        if job is not None:
            job.status = "failed"
            job.error = str(error)[:1000]
            db.commit()
    finally:
        db.close()


@router.get("/chat/jobs/{job_id}", response_model=ChatJobStatus)
def get_chat_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatJobStatus:
    job = (
        db.query(ChatJob)
        .filter(
            ChatJob.id == job_id,
            ChatJob.user_id == current_user.id,
        )
        .first()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Chat job not found")
    return ChatJobStatus(
        status=job.status,
        answer=job.answer,
        sources=job.sources or [],
        error=job.error,
    )
