import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url: str):
        self.connection_uri = url

    def _post(
        self, path: str, payload: dict[str, str | int | float]
    ) -> OperationResponse:
        try:
            response = requests.post(
                f"{self.connection_uri}{path}",
                json=payload,
                timeout=(3.05, 10),
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except (requests.ConnectionError, requests.Timeout) as exc:
            code = OperationResponse.CONNECTION_ERROR
            return OperationResponse(code, str(exc))
        except requests.RequestException as exc:
            code = OperationResponse.UNDEFINED_ERROR
            return OperationResponse(code, str(exc))

    def withdraw(
        self,
        login: str,
        session: int,
        balance: float,
    ) -> OperationResponse:
        payload = {"login": login, "session": session, "amount": balance}
        return self._post("/account/withdraw", payload)

    def deposit(
        self,
        login: str,
        session: int,
        balance: float,
    ) -> OperationResponse:
        payload = {"login": login, "session": session, "amount": balance}
        return self._post("/account/deposit", payload)

    def get_balance(self, login: str, session: int) -> OperationResponse:
        return self._post(
            "/account/balance",
            {"login": login, "session": session},
        )

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("/register", {"login": login, "password": password})

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("/login", {"login": login, "password": password})

    def logout(self, login: str, active_session: int) -> OperationResponse:
        return self._post(
            "/account/logout", {"login": login, "session": active_session}
        )
