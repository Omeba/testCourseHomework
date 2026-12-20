from collections.abc import Callable

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse


class Account:
    def __init__(self, login: str):
        self.storage: IAccountDataSource | None = None
        self.login = login
        self.active_session: int | None = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self) -> int | None:
        return self.active_session

    def withdraw(self, amount: float) -> OperationResponse:
        login = self.login
        return self._request(
            lambda storage, session: storage.withdraw(login, session, amount),
            accepts_incorrect_session=True,
            accepts_no_money=True,
        )

    def deposit(self, amount: float) -> OperationResponse:
        login = self.login
        return self._request(
            lambda storage, session: storage.deposit(login, session, amount)
        )

    def get_balance(self) -> OperationResponse:
        return self._request(
            lambda storage, session: storage.get_balance(self.login, session),
            accepts_incorrect_session=True,
        )

    def _request(
        self,
        request: Callable[[IAccountDataSource, int], OperationResponse],
        *,
        accepts_incorrect_session: bool = False,
        accepts_no_money: bool = False,
    ) -> OperationResponse:
        storage = self.storage
        session = self.active_session
        if storage is None:
            return OperationResponse(OperationResponse.CONNECTION_ERROR)
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)

        response = request(storage, session)
        numeric_codes = (OperationResponse.SUCCEED,)
        if accepts_no_money:
            numeric_codes += (OperationResponse.NO_MONEY,)
        empty_codes = (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.NOT_LOGGED,
        )
        if accepts_incorrect_session:
            empty_codes += (OperationResponse.INCORRECT_SESSION,)

        return self._validate_response(response, numeric_codes, empty_codes)

    @staticmethod
    def _validate_response(
        response: OperationResponse,
        numeric_codes: tuple[int, ...],
        empty_codes: tuple[int, ...],
    ) -> OperationResponse:
        if response.code in empty_codes:
            return OperationResponse(response.code)
        if response.code == OperationResponse.UNDEFINED_ERROR:
            return response
        if response.code in numeric_codes and isinstance(response.body, float):
            return OperationResponse(response.code, response.body)
        code = OperationResponse.INCORRECT_RESPONSE
        return OperationResponse(code, response)

    def init_data_storage(self, accounts_data: IAccountDataSource) -> None:
        self.storage = accounts_data
