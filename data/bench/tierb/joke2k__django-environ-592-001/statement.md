# Database URL parsing raises `TypeError: attribute name must be string` for common database schemes

## What happens

Parsing database URLs into Django-style database settings is broken. Running the database test module fails broadly with a `TypeError` raised while the library processes the URL. The error message is one of:

```
TypeError: attribute name must be string, not 'int'
TypeError: attribute name must be string, not 'NoneType'
```

The same failure appears at every database-parsing test that reaches the code path, for many different schemes and inputs. Representative failures:

- `tests/test_db.py::test_db_parsing[postgres]` — `attribute name must be string, not 'int'`
- `tests/test_db.py::test_db_parsing[postgres_unix_domain]` — `attribute name must be string, not 'NoneType'`
- `tests/test_db.py::test_db_parsing[postgis]` — `attribute name must be string, not 'int'`
- `tests/test_db.py::test_db_parsing[mysql_no_password]` — `attribute name must be string, not 'NoneType'`
- `tests/test_db.py::test_db_parsing[mssql_port]` — `attribute name must be string, not 'int'`
- `tests/test_db.py::test_db_parsing[sqlite_file]` — `attribute name must be string, not 'NoneType'`
- `tests/test_db.py::test_db_parsing[ldap]` — `attribute name must be string, not 'NoneType'`
- `tests/test_db.py::test_ldap_url_with_port` — `attribute name must be string, not 'int'`
- `tests/test_db.py::test_custom_db_engine` — `attribute name must be string, not 'int'`
- `tests/test_db.py::test_unknown_engine_warns_and_returns_empty_dict` — `attribute name must be string, not 'NoneType'`

The affected tests cover PostgreSQL and PostgreSQL-like schemes (`postgres`, `postgresql`, `psql`, `pgsql`, `postgis`), CockroachDB, MySQL and MySQL GIS (including passwords with special characters and an invalid IPv6 password), MSSQL (with and without an explicit port), SQLite file and empty URLs, LDAP (with and without a port), Prometheus-prefixed URLs for several backends, custom database engines, complex database names, Unix-domain-socket and memory-SQLite handling, and database `OPTIONS` parsing with and without specific casts (including callable casts and URL-specific casts).

A smaller set of database tests still passes, including `tests/test_db.py::test_db_parsing[postgres_cluster]`, `tests/test_db.py::test_db_parsing[postgres_no_ports]`, `tests/test_db.py::test_db_parsing[sqlite_memory]`, `tests/test_db.py::test_postgres_cluster_with_ipv6_parsing`, `tests/test_db.py::test_postgres_cluster_with_ipv6_without_port_parsing`, and `tests/test_db.py::test_db_schemes_are_valid_url_schemes`. The failure is not limited to one backend or one malformed URL.

## What was expected

Each supported database URL should be converted into a populated Django database configuration (engine, name, user, password, host, port and `OPTIONS` as appropriate) without raising. Specifically:

- Parsing should succeed for all supported schemes and for edge cases such as a missing password, a Unix-domain socket, an empty or file-backed SQLite URL, a port attached to an LDAP URL, and a complex database name.
- Database `OPTIONS` should be parsed and values cast as configured, including an explicitly provided cast, a URL-specific cast, and a callable cast; parsing without a cast should also work.
- A custom database engine should be honoured.
- An unrecognised engine should emit a warning and return an empty dictionary, not raise `TypeError`.
- Memory SQLite handling should continue to warn about its netloc as before.

## How to reproduce

From the repository root, with the project's test dependencies installed:

```bash
pytest tests/test_db.py
```

Observe the 33 failures above, all with `TypeError: attribute name must be string, not 'int'` or `TypeError: attribute name must be string, not 'NoneType'`.

To reproduce a single case:

```bash
pytest "tests/test_db.py::test_db_parsing[postgres]"
```

The failure occurs while the library turns the database URL into Django database settings, before any database connection is attempted; the same exception appears for URLs that differ only in scheme, credentials, host form, or the presence of a port.
