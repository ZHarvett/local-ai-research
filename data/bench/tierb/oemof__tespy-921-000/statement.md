# Loading a saved network from a dict or JSON fails with a Connection lookup error

## Summary

Restoring a previously saved `Network` from its dictionary or JSON representation
does not work. Four tests in `tests/test_networks/test_network.py` fail: two when
loading a network from its dict/JSON form, and two when importing data written in
the older v0.8 format for conversion to v0.9.

## Symptoms

Running the tests below produces the following failures.

`TestNetworks::test_Network_from_json_checked` and
`TestNetworks::test_Network_from_dict` both fail while reconstructing the network:

```
E   tespy.tools.helpers.TESPyNetworkError: A class Connection is not available
through the tespy.connections.connection.connection_registry decorator. If you
are using a custom connection make sure to decorate the class.
```

`test_v08_to_v09_import` and `test_v08_to_v09_complete` fail earlier, while
reading the older format:

```
E   KeyError: 'Connection'
```

All four failures occur inside the network restore path called from the tests
(reached via `from_json` / `from_dict`); the surrounding network setup otherwise
proceeds (several unrelated warnings about units and pandas are printed but are
not fatal).

## Expected behavior

- Saving a network and loading it back through its dictionary/JSON representation
  should reconstruct the network and its connections without raising, so the
  restored network can be used or solved as before.
- Importing a network definition saved in the v0.8 format (for conversion to
  v0.9) should succeed rather than raising `KeyError: 'Connection'`.

## Reproduction

From the project root, run:

```
pytest tests/test_networks/test_network.py::TestNetworks::test_Network_from_json_checked \
       tests/test_networks/test_network.py::TestNetworks::test_Network_from_dict \
       tests/test_networks/test_network.py::test_v08_to_v09_import \
       tests/test_networks/test_network.py::test_v08_to_v09_complete
```

All four tests fail with the errors shown above. The first two exercise a
save/load round-trip of a current-format network; the last two exercise loading a
v0.8-format network definition.
