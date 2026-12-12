# Sandwiched Rényi conditional entropy rejects valid positive orders

## What happens

Calling `sandwiched_renyi_conditional_entropy` on an ordinary state with a positive order raises:

```
ValueError: Sandwiched conditional Rényi entropy is only defined for positive orders.
```

This occurs for orders `0.5`, `1.0`, `1.5`, and `2.0`, on both product states and maximally entangled states, and when the subsystem dimensions are supplied as a scalar. In total, 13 of the 15 tests for this function fail; only the non-density-operator case and the order-`0.0` case pass.

The error is raised before the subsystem-dimension validation. As a result, callers that pass malformed `dim` values also receive the positivity error instead of the specific diagnostic they should get.

## What was expected

- Positive orders should compute the sandwiched Rényi conditional entropy and return the correct value for product states, maximally entangled states, and scalar subsystem dimensions.
- Order `0.0` should continue to raise the positive-orders error (this currently works).
- Passing something that is not a density operator should continue to raise the density-operator error (this currently works).
- A `dim` with the wrong number of entries should raise an error whose message matches `exactly two subsystem dimensions`.
- A `dim` whose product does not match the state size should raise an error whose message matches ``product of `dim` ``.
- An omitted `dim` for a state whose bipartition cannot be inferred should raise an error whose message matches `Cannot infer bipartite subsystem dimensions`.
- An unsupported up-arrow case should raise an error whose message mentions `downarrow`, rather than the positive-orders error.

## How to reproduce

1. Run the repository's sandwiched Rényi conditional entropy tests, for example with `pytest -k sandwiched_renyi_conditional_entropy`. Thirteen tests fail with the same `ValueError`; the two expecting the density-operator and zero-order errors pass.
2. Call the function directly with a valid two-qubit product state, a positive order such as `1.0`, and subsystem dimensions `[2, 2]`. It raises the positive-orders error instead of returning an entropy value. The same happens for orders `0.5`, `1.5`, and `2.0`, and for a maximally entangled state.
3. Call the function with a positive order and a `dim` that names three subsystem sizes, or whose product does not match the state size. The positivity error appears instead of the expected dimension-specific message.
4. Call the function with a positive order on a state used by the unsupported up-arrow case. The positivity error appears instead of the expected `downarrow` message.

## Error

```
ValueError: Sandwiched conditional Rényi entropy is only defined for positive orders.
```

## Impact

The function is effectively unusable for all ordinary inputs, blocking computation of the sandwiched Rényi conditional entropy. The misleading error also masks genuine input errors, so callers cannot tell a bad order from malformed subsystem dimensions.
