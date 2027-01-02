from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.deps import CurrentUser, DbSession
from app.core.logging import get_logger
from app.schemas.auth import (
    DeleteAccountRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
    UserUpdateRequest,
)
from app.schemas.common import MessageResponse
from app.services.account_service import AccountService
from app.services.auth_service import RESET_CODE_MINUTES, AuthService
from app.services.mail_service import Mailer, get_mailer

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = get_logger("api.auth")


class AuthResponse(BaseModel):
    user: UserResponse
    tokens: TokenResponse


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new learner account",
)
async def register(req: RegisterRequest, db: DbSession) -> AuthResponse:
    auth_service = AuthService(db)
    user, tokens = await auth_service.register(req)
    return AuthResponse(
        user=UserResponse.model_validate(user),
        tokens=tokens,
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Log in with email and password",
)
async def login(req: LoginRequest, db: DbSession) -> AuthResponse:
    auth_service = AuthService(db)
    user, tokens = await auth_service.login(req)
    return AuthResponse(
        user=UserResponse.model_validate(user),
        tokens=tokens,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh an expired access token using a refresh token",
)
async def refresh_token(req: RefreshTokenRequest, db: DbSession) -> TokenResponse:
    auth_service = AuthService(db)
    return await auth_service.refresh(req.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke the refresh token / log out session",
)
async def logout(
    current_user: CurrentUser,
    db: DbSession,
    req: RefreshTokenRequest | None = None,
) -> MessageResponse:
    auth_service = AuthService(db)
    token_str = req.refresh_token if req else None
    await auth_service.logout(current_user.id, token_str)
    return MessageResponse(message="Successfully logged out")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current logged in user profile",
)
async def get_current_profile(current_user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update current logged in user profile preferences",
)
async def update_profile(
    req: UserUpdateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> UserResponse:
    auth_service = AuthService(db)
    updated = await auth_service.update_profile(current_user, req)
    return UserResponse.model_validate(updated)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a six-digit code for choosing a new password",
)
async def forgot_password(
    req: ForgotPasswordRequest,
    db: DbSession,
    background: BackgroundTasks,
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> MessageResponse:
    if not mailer.configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email is not set up on this server yet.",
        )
    created = await AuthService(db).create_reset_code(req.email)
    if created is not None:
        address, code = created
        background.add_task(
            mailer.send,
            address,
            "Your Jawhar password code",
            f"Your code is {code}. It works for {RESET_CODE_MINUTES} minutes.\n\n"
            "Enter it in the app to choose a new password. "
            "If you did not ask for this, you can ignore this email.",
        )
    return MessageResponse(message="If an account uses this email, a code is on its way.")


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Choose a new password with an emailed code",
)
async def reset_password(req: ResetPasswordRequest, db: DbSession) -> MessageResponse:
    await AuthService(db).reset_password(req.email, req.code, req.new_password)
    return MessageResponse(message="Your password has been changed. Log in with the new one.")


@router.post(
    "/delete-account",
    response_model=MessageResponse,
    summary="Erase the current user's account and all their data",
)
async def delete_account(
    req: DeleteAccountRequest, current_user: CurrentUser, db: DbSession
) -> MessageResponse:
    await AccountService(db).delete_account(current_user, req.password)
    return MessageResponse(message="Your account and all its data have been deleted.")
