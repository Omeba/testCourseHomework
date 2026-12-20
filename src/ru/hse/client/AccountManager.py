from collections import deque
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


def _unexpected(response: OperationResponse) -> OperationResponse:
    return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)


class AccountManager:
    def __init__(
        self,
        serv: IAuthorizationSource,
        server_accounts_data: IAccountDataSource,
    ):
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self._initialized = False
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self,
        auth_source: IAuthorizationSource,
        data_source: IAccountDataSource,
    ):
        if self._initialized:
            raise OperationException(
                OperationResponse(OperationResponse.ALREADY_INITIATED)
            )
        if not auth_source or not data_source:
            response = OperationResponse(OperationResponse.NULL_ARGUMENT)
            raise OperationException(response)
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source
        self._initialized = True

    def register(self, login: str, password: str) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self._record_code(OperationResponse.NULL_ARGUMENT)
            return None

        with self.accounts_lock:
            if login in self.active_accounts:
                self._record_code(OperationResponse.ALREADY_INITIATED)
                return None

            response = self.call_register(login, encoded)
            return self._finish_auth(login, response)

    def login(self, login: str, password: str) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self._record_code(OperationResponse.NULL_ARGUMENT)
            return None

        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is not None:
                self._record_code(
                    OperationResponse.ALREADY_LOGGED,
                    active_account.active_session,
                )
                return None

            response = self.call_login(login, encoded)
            return self._finish_auth(login, response)

    def _finish_auth(
        self,
        login: str,
        response: OperationResponse,
    ) -> Account | None:
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, Account
        ):
            self.active_accounts[login] = response.body
            return response.body
        self.register_exception(OperationException(response))
        return None

    def _open_session(self, login: str, session: int) -> OperationResponse:
        account = Account(login)
        account.active_session = session
        account.init_data_storage(self.server_accounts_data)
        return OperationResponse(OperationResponse.SUCCEED, account)

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.register(login, password)
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, int
        ):
            return self._open_session(login, response.body)
        if response.code in (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.ALREADY_INITIATED,
            OperationResponse.ALREADY_LOGGED,
        ):
            return response
        return _unexpected(response)

    def call_login(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.login(login, password)
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, int
        ):
            return self._open_session(login, response.body)
        if response.code in (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NO_USER_INCORRECT_PASSWORD,
            OperationResponse.ALREADY_LOGGED,
        ):
            return response
        return _unexpected(response)

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in (
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        ):
            return response
        return _unexpected(response)

    def logout(self, account: Account | None) -> bool:
        if not account or not account.get_login():
            self._record_code(OperationResponse.NULL_ARGUMENT)
            return False

        login = account.get_login()
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is None:
                self._record_code(OperationResponse.NOT_LOGGED)
                return False
            response = self.call_logout(active_account)
            if response.code == OperationResponse.SUCCEED:
                del self.active_accounts[login]
                return True
            self.register_exception(OperationException(response))
            return False

    def _record_code(self, code: int, body: object = None) -> None:
        response = OperationResponse(code, body)
        self.register_exception(OperationException(response))

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
