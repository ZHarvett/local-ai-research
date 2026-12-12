# Sandwiched conditional Rényi entropy rejects valid positive orders

## What happens

Computing the sandwiched conditional Rényi entropy for a two-qubit product state or a maximally entangled bipartite state with order `α = 0.5` or `α = 1.0` raises:

```
ValueError: Sandwiched conditional Rényi entropy is only defined for positive orders.
```

even though 0.5 and 1.0 are strictly positive. The same calls with `α = 1.5` and `α = 2.0` complete normally and return finite entropies. In the test run, the four parametrized cases at orders 0.5 and 1.0 fail, while the 1.5 and 2.0 cases pass.

## What was expected

The order argument is only required to be positive, so every order strictly greater than zero — including 0.5 and 1.0 — should be accepted and produce an entropy value. Rejection should happen only for non-positive orders: order `0.0` (and any negative order) must still raise the same `ValueError`. The existing invalid-input case at order `0.0` passes today and must keep passing after the fix.

## How to reproduce

Run the sandwiched conditional Rényi entropy tests, focusing on the product-state and maximally-entangled cases:

```
pytest -k "sandwiched_renyi_conditional_entropy and (product_state or maximally_entangled)"
```

The cases parametrized with order 0.5 and 1.0 fail with the `ValueError`; the cases parametrized with 1.5 and 2.0 pass.

Equivalently, call the function directly with a two-qubit product state and `dim=[2, 2]` at order `0.5` (then `1.0`), and observe the exception before any entropy is returned.

## Error

```
ValueError: Sandwiched conditional Rényi entropy is only defined for positive orders.
```

The exception is raised during input validation, before the entropy computation begins.

## Impact

Users cannot compute the sandwiched conditional Rényi entropy at order 0.5 or at the order-1 (von Neumann) limit for these states at all, so a whole range of legitimate positive orders is unusable. A fix must widen the accepted domain to all positive orders without also accepting zero or negative orders, since the non-positive-order validation is separately tested and must remain intact.
