import pathlib

import numpy as np
import torch
from cellpose import dynamics
def _load_mask_data(path):
    data = np.load(path, allow_pickle=True).item()

    if data["masks"].dtype != np.uint16:
        data["masks"] = data["masks"].astype(np.uint16, copy=False)

    if data["outlines"].dtype != np.uint16:
        data["outlines"] = data["outlines"].astype(np.uint16, copy=False)

    return data


def calculate_flow_errors(masks, dP):
    """Berechnet Flow Errors für alle Zellen eines 2D-Slices."""

    if masks.ndim != 2:
        raise ValueError("Flow errors require a 2D mask.")

    dP = np.asarray(dP, dtype=np.float32)

    cell_ids = np.unique(masks)
    cell_ids = cell_ids[cell_ids > 0]

    errors_by_id = {}

    for cell_id in cell_ids:
        single_mask = (masks == cell_id).astype(np.int32)

        try:
            errors, _ = dynamics.flow_error(
                single_mask,
                dP,
                device=torch.device("cpu"),
            )

            errors = np.asarray(errors).ravel()

            if errors.size:
                errors_by_id[int(cell_id)] = float(errors[0])

        except (ValueError, IndexError) as e:
            print(f"Unable to calculate flow error for {cell_id}: {e}")

    return errors_by_id


def calculate_image_score(mask_path, flow_threshold=0.4):
    """
    Berechnet den Anteil der Low-Confidence-Zellen.

    2D:
        Berechnung für das gesamte Bild.

    2.5D:
        Berechnung pro Slice und Aggregation über
        alle Zellen des Volumens.
    """

    data = _load_mask_data(mask_path)

    masks = data["masks"]
    flows = data["flows"]

    all_errors = []

    if masks.ndim == 2:

        # Gespeicherte 2D-Flow-Komponenten
        dP = np.asarray(
            flows[4][:2],
            dtype=np.float32
        )

        errors_by_id = calculate_flow_errors(
            masks,
            dP
        )

        all_errors.extend(errors_by_id.values())

    elif masks.ndim == 3:

        # Gespeicherte ursprüngliche Flow-Komponenten.
        # Die genaue Achsenstruktur muss anhand der
        # tatsächlichen gespeicherten Arrays geprüft werden.
        dP_volume = np.asarray(
            flows[4][:2],
            dtype=np.float32
        )

        if dP_volume.ndim != 4:
            raise ValueError(
                f"Unexpected 2.5D flow shape: {dP_volume.shape}"
            )

        for z in range(masks.shape[0]):

            dP = dP_volume[:, z, :, :]

            errors_by_id = calculate_flow_errors(
                masks[z],
                dP
            )

            all_errors.extend(errors_by_id.values())

    else:
        raise ValueError(
            f"Unsupported mask dimensions: {masks.shape}"
        )

    if not all_errors:
        return None

    low_confidence_count = sum(
        error > flow_threshold
        for error in all_errors
    )

    return low_confidence_count / len(all_errors)


def select_images_by_uncertainty(
    mask_paths,
    sampling_size,
    user_segmentation_channel,
    flow_threshold=0.4,
    callback = None,
):
    image_scores = {}
    total = len(mask_paths)

    for index, (image_id, channels) in enumerate(mask_paths.items(), start=1):

        mask_path = channels.get(user_segmentation_channel)

        if not mask_path or not pathlib.Path(mask_path).exists():
            continue

        try:
            score = calculate_image_score(
                mask_path,
                flow_threshold=flow_threshold,
            )

            if score is not None:
                image_scores[image_id] = score

        except Exception as e:
            print(f"Could not evaluate {image_id}: {e}")

        if callback:
            callback(index, total)

    sorted_images = sorted(
        image_scores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    return {
        image_id
        for image_id, score in sorted_images[:sampling_size]
    }
