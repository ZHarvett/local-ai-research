# Database URL parsing crashes for most supported URL schemes

## What happens

Parsing database URLs has regressed: almost every URL scheme now raises an exception instead of producing a database configuration. Running the database test module shows a large set of failures, all reporting one of these errors at the same point in the parsing path:

```
AttributeError: 'int' object has no attribute 'isdigit'
AttributeError: 'NoneType' object has no attribute 'isdigit'
ValueError: invalid literal for int() with base 10: '111,222,333'
ValueError: invalid literal for int() with base 10: ''
```

The failures span PostgreSQL, PostGIS, CockroachDB, MySQL, MSSQL, SQLite (empty and file-based), LDAP, and the Prometheus-style variants, so this is not limited to one backend. URLs without an explicit port (`postgres`, `postgres_unix_domain`, `cleardb`, `mysql_no_password`, `mssql`, `sqlite_empty`, `sqlite_file`, `ldap`, and others) raise the `'NoneType'` variant. URLs where a numeric value reaches the parser raise the `'int'` variant. Multi-host/cluster URLs with comma-separated ports (`postgres_cluster`, `postgres_cluster_with_ipv6_parsing`, `postgres_cluster_with_ipv6_without_port_parsing`) raise the `ValueError` for strings such as `'111,222,333'`, and a URL with no ports raises it for the empty string `''`.

## What was expected

Parsing a database URL should succeed for every supported scheme and return the corresponding connection settings (engine, name, host, port, user, password, options), including:

- URLs that omit the port, where the backend's default port should be used;
- cluster URLs containing several hosts and comma-separated port numbers;
- URLs with passwords containing special characters or invalid IPv6 text;
- unix-domain-socket URLs, IPv6 hosts, SQLite file/empty URLs, and LDAP URLs with a port.

Instead, the tests in `tests/test_db.py` fail with the errors above, and only `test_db_parsing[sqlite_memory]` and `test_db_schemes_are_valid_url_schemes` pass.

## How to reproduce

From the repository root, run:

```
python -m pytest tests/test_db.py -q
```

The failures reproduce consistently. Representative failing ids:

```
tests/test_db.py::test_db_parsing[postgres]
tests/test_db.py::test_db_parsing[postgres_cluster]
tests/test_db.py::test_db_parsing[postgres_no_ports]
tests/test_db.py::test_db_parsing[mysql_no_password]
tests/test_db.py::test_db_parsing[sqlite_empty]
tests/test_db.py::test_postgres_cluster_with_ipv6_parsing
tests/test_db.py::test_database_options_parsing
```
