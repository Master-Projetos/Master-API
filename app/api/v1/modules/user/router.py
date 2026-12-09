from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from app.core.settings import get_settings
from app.core.limiter import limiter
from app.core.database import SessionDep
from app.core.auth import CurrentAdmin, CurrentUser
from app.core.mailer import send_mail
from app.api.v1.modules.user.schemas import (
    AdminUserUpdate,
    UserCreate,
    UserPublic,
    UserUpdate,
    EmailChangeRequest
)

from app.modules.user.services import (
    create_user_service,
    get_users_service,
    update_user_service,
    request_email_change_service,
    confirm_email_change_service
)


settings = get_settings()
router = APIRouter(prefix='/users', tags=['users'])


@router.post('', response_model=UserPublic, status_code=HTTPStatus.CREATED)
async def create_user(
    user_data: UserCreate, session: SessionDep, admin: CurrentAdmin
):
    try:
        return await create_user_service(session, user_data)
    except ValueError as error:
        raise HTTPException(status_code=HTTPStatus.CONFLICT, detail=str(error))


@router.get('', response_model=list[UserPublic])
async def list_users(
    session: SessionDep, admin: CurrentAdmin, offset: int = 0, limit: int = 100
):

    return await get_users_service(session, offset, limit)


@router.get('/me', response_model=UserPublic)
async def read_me(current_user: CurrentUser):
    return current_user


@router.patch('/me', response_model=UserPublic)
async def update_me(
    user_data: UserUpdate, session: SessionDep, current_user: CurrentUser
):
    try:
        return await update_user_service(session, current_user.id, user_data)
    except ValueError as error:
        raise HTTPException(status_code=HTTPStatus.CONFLICT, detail=str(error))


@router.patch('/{user_id}', response_model=UserPublic)
async def update_user(
    user_id: UUID,
    user_data: AdminUserUpdate,
    session: SessionDep,
    admin: CurrentAdmin,
):
    try:
        updated_user = await update_user_service(session, user_id, user_data)
    except ValueError as error:
        raise HTTPException(status_code=HTTPStatus.CONFLICT, detail=str(error))

    if not updated_user:
        raise HTTPException(
            status_code=HTTPStatus.NOT_FOUND, detail='User not found'
        )
    return updated_user


@router.patch('/me/email')
@limiter.limit('5/hour')
async def request_email_change(
    request: Request,
    email_change: EmailChangeRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    session: SessionDep
):
    confirmation_token = await request_email_change_service(
        session, current_user.id, email_change.new_email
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
            message=f'<a href="{confirmation_link}">Confirm your new email</a>'
        )
    
    return {'detail': 'If the email is avilable, a confirmation link was send.'}


@router.get('/confirm-email')
async def confirm_email(token: str, session: SessionDep):
    try:
        await confirm_email_change_service(session, token)
    except ValueError as error:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST, detail=str(error)
        ) from None
    
    return {'detail': 'Email updated'}