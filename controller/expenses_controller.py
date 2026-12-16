"""Expense routes (spec 7.2)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, status

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.expenses_dto import ExpenseRequest, ExpenseResponse, ExpenseUpdateRequest
from dto.mutation_dto import MutationResponse
from handler import expenses_handler, idempotency

router = APIRouter(tags=["Expenses"])


@router.post(
    "/groups/{group_id}/expenses",
    response_model=MutationResponse[ExpenseResponse],
    status_code=status.HTTP_201_CREATED,
)
def create_expense(
    group_id: UUID,
    request: ExpenseRequest,
    user: CurrentUser = Depends(get_current_user),
    idempotency_key: str | None = Header(default=None, max_length=100),
):
    return idempotency.run_once(
        user.user_id,
        f"create-expense-{group_id}",
        idempotency_key,
        lambda: expenses_handler.create_expense(group_id, request, user),
    )


@router.get("/expenses/{expense_id}", response_model=ExpenseResponse)
def get_expense(expense_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return expenses_handler.get_expense(expense_id, user)


@router.patch(
    "/expenses/{expense_id}", response_model=MutationResponse[ExpenseResponse]
)
def update_expense(
    expense_id: UUID,
    request: ExpenseUpdateRequest,
    user: CurrentUser = Depends(get_current_user),
):
    return expenses_handler.update_expense(expense_id, request, user)


@router.delete(
    "/expenses/{expense_id}", response_model=MutationResponse[ExpenseResponse]
)
def delete_expense(expense_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return expenses_handler.delete_expense(expense_id, user)


@router.post(
    "/expenses/{expense_id}/restore", response_model=MutationResponse[ExpenseResponse]
)
def restore_expense(expense_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return expenses_handler.restore_expense(expense_id, user)
