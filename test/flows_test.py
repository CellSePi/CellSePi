
import numpy as np
from pathlib import Path


import numpy as np
from pathlib import Path

import torch
from cellpose import models, io, dynamics

# --------------------------------
# Einstellungen
# --------------------------------

image_path = Path(r"C:\Users\Jenna\Studium\FS5\data\data\Tif_3D\Series001c2.tif")


import numpy as np
import torch
from pathlib import Path
from cellpose import models, io, dynamics


# ============================================================
# SETTINGS
# ============================================================

diameter = 125

# Cellpose 4
model = models.CellposeModel()

output_dir = image_path.parent / "flow_test"
output_dir.mkdir(exist_ok=True)


# ============================================================
# LOAD IMAGE
# ============================================================

image = io.imread(str(image_path))

print("Image shape:", image.shape)

if image.ndim != 3:
    raise ValueError(
        f"Expected image with shape (Y, X, Z), got {image.shape}"
    )

num_slices = image.shape[2]


# ============================================================
# SEGMENT EACH Z-SLICE
# ============================================================

masks_per_slice = []
flows_per_slice = []
errors_per_slice = []

for z in range(num_slices):

    print(f"\n=== SLICE {z + 1}/{num_slices} ===", flush=True)

    slice_image = image[:, :, z]

    masks, flows, styles = model.eval(
        slice_image,
        diameter=diameter
    )

    masks_per_slice.append(masks)
    flows_per_slice.append(flows)

    print("Masks shape:", masks.shape)

    # --------------------------------------------------------
    # FLOW ERROR - gleiche Methode wie ImageEditingView
    # --------------------------------------------------------

    dP = np.asarray(flows[1][:2], dtype=np.float32)

    cell_ids = np.unique(masks)
    cell_ids = cell_ids[cell_ids > 0]

    errors_by_id = {}

    for cell_id in cell_ids:

        single_mask = (masks == cell_id).astype(np.int32)

        errors, _ = dynamics.flow_error(
            single_mask,
            dP,
            device=torch.device("cpu")
        )

        errors = np.asarray(errors).ravel()

        if errors.size > 0:
            errors_by_id[int(cell_id)] = float(errors[0])

    errors_per_slice.append(errors_by_id)

    if errors_by_id:
        values = list(errors_by_id.values())

        print("Number of cells:", len(values))
        print("Mean Flow Error:", np.mean(values))
    else:
        print("No valid Flow Errors")


# ============================================================
# STACK MASKS
# ============================================================

masks_3d = np.stack(masks_per_slice, axis=0)

print("\n=== FINAL MASK VOLUME ===")
print("Masks 3D shape:", masks_3d.shape)


# ============================================================
# SAVE RESULTS
# ============================================================

np.save(
    output_dir / "masks_2_5d.npy",
    masks_3d
)

np.save(
    output_dir / "flow_errors_2_5d.npy",
    np.array(errors_per_slice, dtype=object),
    allow_pickle=True
)


# ============================================================
# IMAGE UNCERTAINTY
# ============================================================

all_errors = [
    error
    for slice_errors in errors_per_slice
    for error in slice_errors.values()
]

print("\n=== IMAGE UNCERTAINTY ===")

if all_errors:

    print("Total cells:", len(all_errors))
    print("Mean Flow Error:", np.mean(all_errors))
    print("Median Flow Error:", np.median(all_errors))
    print("Max Flow Error:", np.max(all_errors))

else:
    print("No Flow Errors calculated")


print("\nTest finished!")
