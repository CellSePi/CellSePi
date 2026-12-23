

import numpy as np


def augment_intensity(
    images,
    brightness=0.2,
    contrast=0.2,
    noise_std=0.02,
    p=0.5
):
    """
    Photometric augmentation for Cellpose.

    Input shape: [B, C, Y, X]
    Identical channels receive identical transformations.
    """

    images = images.copy().astype(np.float32)

    for i in range(len(images)):

        # One set of parameters per image
        if np.random.rand() < p:
            brightness_factor = np.random.uniform(
                1 - brightness,
                1 + brightness
            )
            images[i] *= brightness_factor

        if np.random.rand() < p:
            contrast_factor = np.random.uniform(
                1 - contrast,
                1 + contrast
            )

            mean = images[i].mean()
            images[i] = (
                (images[i] - mean) * contrast_factor + mean
            )

        if np.random.rand() < p and noise_std > 0:
            std = images[i].std()

            noise = np.random.normal(
                0,
                noise_std * std,
                images[i].shape
            ).astype(np.float32)

            images[i] += noise

    return images
