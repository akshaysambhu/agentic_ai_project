import pymysql
from django.db.backends.base.base import BaseDatabaseWrapper

pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()

# Bypass MySQL 8.4+ requirement so MySQL 8.0.x works smoothly
BaseDatabaseWrapper.check_database_version_supported = lambda self: None
