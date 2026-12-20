# Public entry points used by external callers and test harnesses.
from ru.hse.client.Client import Client
from ru.hse.OperationException import OperationException

Client
Client.get_account_manager
OperationException.to_result_string
