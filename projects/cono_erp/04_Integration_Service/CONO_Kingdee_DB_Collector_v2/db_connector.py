"""SQL Server connection and fixed connection status query."""
import getpass

DATABASE = "AIS20240315112719"
SERVER = "192.168.1.201"


def odbc_value(value):
    return "{" + str(value).replace("}", "}}") + "}"


class Database:
    def __init__(self, driver, username, timeout=15):
        self.driver = driver
        self.username = username
        self.timeout = timeout
        self.connection = None
        self.redactions = []

    def connect(self):
        import pyodbc
        password = getpass.getpass("SQL password: ")
        self.redactions = [password]
        parts = ["DRIVER=" + odbc_value(self.driver),
                 "SERVER=" + odbc_value(SERVER),
                 "DATABASE=" + odbc_value(DATABASE),
                 "UID=" + odbc_value(self.username),
                 "PWD=" + odbc_value(password)]
        self.connection = pyodbc.connect(";".join(parts) + ";", timeout=self.timeout,
                                         autocommit=True)
        self.connection.timeout = self.timeout
        try:
            rows = self.fetch("SELECT DB_NAME() AS database_name, 1 AS connected")
            if not rows or rows[0]["database_name"].lower() != DATABASE.lower():
                raise RuntimeError("Unexpected database")
            return rows[0]
        except Exception:
            self.close(clear_secret=False)
            raise

    def fetch(self, sql, parameters=()):
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, *parameters)
            names = [c[0] for c in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]
        finally:
            cursor.close()

    def close(self, clear_secret=True):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        if clear_secret:
            self.redactions = []
