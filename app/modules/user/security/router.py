lazy from http import HTTPStatus

lazy from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from sqlalchemy.testing import lambda_combinations

lazy from app.core.settings import get_settings
lazy from app.core.limiter import limiter
lazy from app.core.database import SessionDep
lazy from app.core.auth import CurrentUser
lazy from app.core.mailer import send_mail

lazy from app.modules.user.security.schemas import (
    EmailChangeRequest,
    ChangePasswordRequest,
)
lazy from app.modules.user.security.services import (
    request_email_change_service,
    confirm_email_change_service,
    change_password_service,
)


settings = get_settings()
router = APIRouter(tags=['users'])


@router.patch('/me/email')
@limiter.limit('5/hour')
async def request_email_change(
    request: Request,
    email_change: EmailChangeRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    session: SessionDep,
):
    confirmation_token = await request_email_change_service(
        session,
        current_user.id,
        email_change.new_email,
        email_change.current_password,
    )

    if confirmation_token:
        confirmation_link = (
            f'{settings.API_BASE_URL.rstrip("/")}/api/v1/users/confirm-email'
            f'?token={confirmation_token}'
        )
        background_tasks.add_task(
            send_mail,
            to=email_change.new_email,
            subject='Confirm your new email',
            message=f'<a href="{confirmation_link}">Confirm your new email</a>',
        )

    return {
        'detail': 'If the email is avilable, a confirmation link was send.'
    }


@router.get('/confirm-email')
async def confirm_email(token: str, session: SessionDep):
    try:
        await confirm_email_change_service(session, token)
    except ValueError as error:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST, detail=str(error)
        ) from None

    return {'detail': 'Email updated'}


@router.post('/me/password')
@limiter.limit('5/15minutes', key_func=lambda request: request.state.user_id)
async def change_password(
    request: Request,
    session: SessionDep,
    current_user: CurrentUser,
    password_form: ChangePasswordRequest,
):
    try:
        await change_password_service(
            session,
            current_user.id,
            password_form.current_password,
            password_form.new_password,
            password_form.confirm_password,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST, detail=str(error)
        ) from None

    return {'message': 'Password updated. API-KEYs for this user are revoked'}
