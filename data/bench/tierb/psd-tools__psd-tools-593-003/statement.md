# Saving or compositing a PSD fails with `TypeError: attribute name must be string`

## What happens

Loading a PSD, or building one and then flattening it, crashes instead of producing the saved file or the composited image. The failure is a runtime `TypeError` raised deep inside the library:

- `TypeError: attribute name must be string, not 'PSDImage'` when compositing the image and then saving it.
- `TypeError: attribute name must be string, not 'PixelLayer'` when compositing an individual pixel layer.

The same crash occurs whether the document is opened from disk, created fresh, converted from a PIL image, or saved with integer or floating-point color values. It happens across color modes (RGB, RGBA, CMYK, grayscale, duotone, Lab, multichannel, bitmap, indexed, 16-bit multichannel) and both with and without transparency/alpha.

## What was expected

Calling `save()` on a `PSDImage`, or `composite()` on the image or one of its pixel layers, should return the written PSD and the rendered raster respectively, as it did previously. No exception should be raised, and layer/group clipping, layer filters, opacity, and PIL round-trips should keep working.

## How to reproduce

1. Open an existing PSD, or create/convert one (for example from a PIL image or with float color values).
2. Call `save()` on the image — or call `composite()` on the image or on a pixel layer.
3. The call raises `TypeError: attribute name must be string, not 'PSDImage'` (image-level path) or `TypeError: attribute name must be string, not 'PixelLayer'` (pixel-layer path).

The existing image API and compositing test suites reproduce this directly; 27 tests currently fail, including cases for saving a RGBA pixel layer, saving with float color (RGB, RGBA, grayscale, CMYK), `frompil` with color, the `test_composite_pil` matrix across color modes, layer filters, and group clipping (Photoshop and Clip Studio variants).

## Error

```
TypeError: attribute name must be string, not 'PSDImage'
TypeError: attribute name must be string, not 'PixelLayer'
```

## Impact

Saving or flattening is unusable: any workflow that opens a PSD, modifies it, and writes it back — or that needs a rendered/composited image or a PIL conversion — aborts with this exception. This blocks the core export path for all supported color modes and breaks the compositing/clipping test coverage.
