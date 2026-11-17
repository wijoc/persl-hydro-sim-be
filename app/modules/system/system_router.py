from fastapi import APIRouter, status, Depends
from app.dependencies.auth import require_superadmin
from app.core.schemas import ApiResponse
from app.core.message_i18n import message
from app.core.scheduler import scheduler

router = APIRouter(prefix="/system", tags=["System"], dependencies = [Depends(require_superadmin)])

@router.get(
    "/jobs",
    response_model=ApiResponse,
    status_code=status.HTTP_200_OK,
)
async def get_scheduler_jobs():
    # Get all active background scheduler jobs.
    jobs = scheduler.get_jobs()
    
    job_list = []
    for job in jobs:
        job_list.append({
            "id": job.id,
            "name": job.name,
            "func": job.func.__name__ if hasattr(job.func, "__name__") else str(job.func),
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "pending": job.pending
        })
        
    return ApiResponse(
        status=status.HTTP_200_OK,
        success=True,
        message=message("system.get_jobs_success"),
        data=job_list
    )
