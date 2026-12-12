# Compositing fails with `AxisError: axis 3 is out of bounds for array of dimension 3`

## What happens

When a document is composited — both when requesting the composite directly and when saving a PSD that requires the composite to be generated — the operation raises a NumPy axis error instead of returning an image:

```
numpy.exceptions.AxisError: axis 3 is out of bounds for array of dimension 3
```

The same failure occurs in the group-clipping tests and in the parametrized composite tests. Across the failing configurations the error is identical, so the problem is not limited to one color mode. The affected parametrizations cover:

- grayscale documents at 8 bits per channel
- RGB documents at 8 bits per channel
- RGBA documents at 8 bits per channel
- combinations with each of the two boolean test flags enabled and disabled

The crash is also hit when saving a document created from a PIL image, meaning a normal save path that composites the document is unusable in these cases.

## What was expected

Compositing should return the rendered image for every color mode and bit depth, including documents with a single layer, documents with layers in groups, and documents with group clipping masks. Saving should likewise succeed and write a valid file rather than raising an exception. The composite output should match the expected reference image for each of the failing configurations.

## How to reproduce

1. Run the compositing test suite in the repository's default environment. The parametrized composite tests for grayscale, RGB and RGBA at 8 bits per channel fail, as do the group-clipping tests for both the Photoshop and Clip Studio sample documents.
2. Run the PSD-image tests. Saving a document created from a color PIL image fails with the same error.
3. Alternatively, load a document containing a group with a clipping mask, request its composite, or save any equivalent document; the call raises `AxisError` before producing an image.

In every case the error is raised during compositing and propagates to the caller (the public composite accessor and the save routine), so no output image is produced.

## Error

```
numpy.exceptions.AxisError: axis 3 is out of bounds for array of dimension 3
```

## Impact

Compositing is unavailable for the affected documents and modes, and saving documents that require compositing fails. The behavior is reproducible from the test suite and from ordinary use of the composite and save APIs.
