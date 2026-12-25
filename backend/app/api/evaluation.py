from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse
from app.services.auth_service import create_eval_user_and_token
from app.utils.rate_limit import auth_rate_limiter

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


@router.post("/token", response_model=EvalTokenResponse)
def issue_eval_token(
    payload: EvalTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    auth_rate_limiter.check(request)
    token = create_eval_user_and_token(db, payload)
    return EvalTokenResponse(token=token)
