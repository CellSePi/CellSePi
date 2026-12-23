import os
from pathlib import Path

from backend.expert_mode.limits import Limit
from backend.expert_mode.listener import ProgressEvent
from backend.expert_mode.modules.big_fish.big_fish import detect_spots
import numpy as np
import tifffile
from scipy.ndimage import binary_dilation

from backend.expert_mode.pipeline_manager import PipelineRunningException
from backend.expert_mode.module import *


class SpotDetectionModule(Module):
    _gui_config = ModuleGuiConfig("SpotDetection",
                                  Categories.SEGMENTATION,
                                  "This module handles spot detection in cells for each series on the given segmentation_channel with the big-fish python package.")

    def __init__(self, module_id: str = None) -> None:
        super().__init__(module_id)
        self.inputs = InputPorts(
            InputPort("image_paths", dict),
            InputPort("mask_paths", dict, opt=True)
        )
        self.outputs = OutputPorts(
            OutputPort("mask_paths", dict)
        )
        self.user_Remove_Duplicate: bool = True
        self.user_Use_Threshold: bool = False
        self.user_Use_Log_Kernel_and_Minimum_Distance: bool = False
        self.user_Segmentation_Channel: str = "2"
        self.user_Mask_Suffix: str = "_sdm"  # spot detection mask
        self.user_Mask_Spot_Radius_Pixels: float = 3.0
        self.limit_user_Mask_Spot_Radius_Pixels: Limit = Limit(min_val=0.00)
        self.user_Threshold: float = 355.0
        self.limit_user_Threshold = Limit(min_val=0.0)
        self.user_Log_Kernel_X_Pixels: float = 1.456
        self.user_Log_Kernel_Y_Pixels: float = 1.456
        self.user_Log_Kernel_Z_Pixels: float = 1.167
        self.limit_user_Log_Kernel_X_Pixels = Limit(min_val=0.001)
        self.limit_user_Log_Kernel_Y_Pixels = Limit(min_val=0.001)
        self.limit_user_Log_Kernel_Z_Pixels = Limit(min_val=0.001)
        self.user_Minimum_Distance_X_Pixels: float = 1.456
        self.user_Minimum_Distance_Y_Pixels: float = 1.456
        self.user_Minimum_Distance_Z_Pixels: float = 1.167
        self.limit_user_Minimum_Distance_X_Pixels = Limit(min_val=0.001)
        self.limit_user_Minimum_Distance_Y_Pixels = Limit(min_val=0.001)
        self.limit_user_Minimum_Distance_Z_Pixels = Limit(min_val=0.001)
        self.user_Voxel_Size_X_nm: float = 103.0
        self.user_Voxel_Size_Y_nm: float = 103.0
        self.user_Voxel_Size_Z_nm: float = 300.0
        self.limit_user_Voxel_Size_X_nm = Limit(min_val=1.0)
        self.limit_user_Voxel_Size_Y_nm = Limit(min_val=1.0)
        self.limit_user_Voxel_Size_Z_nm = Limit(min_val=1.0)
        self.user_Spot_Radius_X_nm: float = 150.0
        self.user_Spot_Radius_Y_nm: float = 150.0
        self.user_Spot_Radius_Z_nm: float = 350.0
        self.limit_user_Spot_Radius_X_nm = Limit(min_val=1.0)
        self.limit_user_Spot_Radius_Y_nm = Limit(min_val=1.0)
        self.limit_user_Spot_Radius_Z_nm = Limit(min_val=1.0)
        self.on_change_user_Use_Log_Kernel_and_Minimum_Distance = self.update_disable_kernel_distance
        self.on_change_user_Use_Threshold = self.update_disable_threshold

    def settings_init(self):
        self.update_disable_kernel_distance()
        self.update_disable_threshold()

    def update_disable_threshold(self):
        if self.user_Use_Threshold:
            self.ref_user_Threshold.current.disabled = False
        else:
            self.ref_user_Threshold.current.disabled = True
        self._settings.update()

    def update_disable_kernel_distance(self):
        if self.user_Use_Log_Kernel_and_Minimum_Distance:
            self.ref_user_Voxel_Size_X_nm.current.disabled = True
            self.ref_user_Voxel_Size_Y_nm.current.disabled = True
            self.ref_user_Voxel_Size_Z_nm.current.disabled = True
            self.ref_user_Spot_Radius_X_nm.current.disabled = True
            self.ref_user_Spot_Radius_Y_nm.current.disabled = True
            self.ref_user_Spot_Radius_Z_nm.current.disabled = True
            self.ref_user_Log_Kernel_X_Pixels.current.disabled = False
            self.ref_user_Log_Kernel_Y_Pixels.current.disabled = False
            self.ref_user_Log_Kernel_Z_Pixels.current.disabled = False
            self.ref_user_Minimum_Distance_X_Pixels.current.disabled = False
            self.ref_user_Minimum_Distance_Y_Pixels.current.disabled = False
            self.ref_user_Minimum_Distance_Z_Pixels.current.disabled = False
        else:
            self.ref_user_Voxel_Size_X_nm.current.disabled = False
            self.ref_user_Voxel_Size_Y_nm.current.disabled = False
            self.ref_user_Voxel_Size_Z_nm.current.disabled = False
            self.ref_user_Spot_Radius_X_nm.current.disabled = False
            self.ref_user_Spot_Radius_Y_nm.current.disabled = False
            self.ref_user_Spot_Radius_Z_nm.current.disabled = False
            self.ref_user_Log_Kernel_X_Pixels.current.disabled = True
            self.ref_user_Log_Kernel_Y_Pixels.current.disabled = True
            self.ref_user_Log_Kernel_Z_Pixels.current.disabled = True
            self.ref_user_Minimum_Distance_X_Pixels.current.disabled = True
            self.ref_user_Minimum_Distance_Y_Pixels.current.disabled = True
            self.ref_user_Minimum_Distance_Z_Pixels.current.disabled = True
        self._settings.update()

    def run(self):
        base_dir = self.get_working_directory()

        mask_paths = {}
        image_paths = self.inputs.image_paths.data
        n_series = len(list(image_paths))
        self.event_manager.notify(ProgressEvent(percent=0, process=f"Spot detection: Starting"))
        for iN, image_id in enumerate(list(image_paths)):
            if self.is_cancelled():
                self.outputs.mask_paths.data = mask_paths
                self.event_manager.notify(
                    ProgressEvent(percent=int((iN) / n_series * 100), process="Spot detection: Cancelled"))
                return
            if self.user_Segmentation_Channel in image_paths[image_id] and os.path.isfile(
                    self.inputs.image_paths.data[image_id][self.user_Segmentation_Channel]):
                image_path = self.inputs.image_paths.data[image_id][self.user_Segmentation_Channel]
                directory, filename = os.path.split(image_path)
                name, _ = os.path.splitext(filename)
                new_filename = f"{name}{self.user_Mask_Suffix}.npy"
                new_path = os.path.join(base_dir, new_filename)
                mask_paths[image_id] = {}
                mask_paths[image_id][self.user_Segmentation_Channel] = new_path
                image = tifffile.imread(image_path)  # Z,Y,X
                try:
                    spots, threshold = detect_spots(
                        image,
                        remove_duplicate=self.user_Remove_Duplicate,
                        threshold=None if not self.user_Use_Threshold else self.user_Threshold,
                        return_threshold=True,
                        voxel_size=(self.user_Voxel_Size_Y_nm,
                                    self.user_Voxel_Size_X_nm) if image.ndim == 2 else (
                            self.user_Voxel_Size_Z_nm, self.user_Voxel_Size_Y_nm,
                            self.user_Voxel_Size_X_nm),
                        spot_radius=(self.user_Spot_Radius_Y_nm,
                                     self.user_Spot_Radius_X_nm) if image.ndim == 2 else (
                            self.user_Spot_Radius_Z_nm, self.user_Spot_Radius_Y_nm,
                            self.user_Spot_Radius_X_nm),
                        log_kernel_size=None if not self.user_Use_Log_Kernel_and_Minimum_Distance else (
                            self.user_Log_Kernel_Y_Pixels,
                            self.user_Log_Kernel_X_Pixels) if image.ndim == 2 else (
                            self.user_Log_Kernel_Z_Pixels, self.user_Log_Kernel_Y_Pixels,
                            self.user_Log_Kernel_X_Pixels),
                        minimum_distance=None if not self.user_Use_Log_Kernel_and_Minimum_Distance else (
                            self.user_Minimum_Distance_Y_Pixels,
                            self.user_Minimum_Distance_X_Pixels) if image.ndim == 2 else (
                            self.user_Minimum_Distance_Z_Pixels,
                            self.user_Minimum_Distance_Y_Pixels,
                            self.user_Minimum_Distance_X_Pixels)
                    )
                except Exception as e:
                    raise PipelineRunningException("Spot Detection Error", str(e))

                if image.ndim == 2:
                    empty_mask = {
                        "masks": np.zeros(image.shape, dtype=np.uint32),
                        "outlines": np.zeros(image.shape, dtype=np.uint32)
                    }
                else:
                    empty_mask = {
                        "masks": np.zeros(image.shape, dtype=np.uint32),
                        "outlines": np.zeros(image.shape, dtype=np.uint32)
                    }

                mask_seg = None
                if self.inputs.mask_paths.data is not None:
                    if image_id in self.inputs.mask_paths.data and self.user_Segmentation_Channel in \
                            self.inputs.mask_paths.data[image_id]:
                        mask_seg = np.load(
                            Path(
                                self.inputs.mask_paths.data[image_id][self.user_Segmentation_Channel]
                            ),
                            allow_pickle=True
                        ).item()
                mask = create_spot_mask(
                    spots,
                    empty_mask,
                    mask_seg,
                    self.user_Mask_Spot_Radius_Pixels
                )

                axes = (0, 2, 1) if len(mask["masks"].shape) == 3 else (1, 0)

                mask["masks"] = mask["masks"].transpose(axes)
                mask["outlines"] = mask["outlines"].transpose(axes)

                np.save(new_path, mask)

                self.event_manager.notify(ProgressEvent(percent=int((iN + 1) / n_series * 100),
                                                        process=f"Spot detection images: {iN + 1}/{n_series}"))

        self.outputs.mask_paths.data = mask_paths
        self.event_manager.notify(ProgressEvent(percent=100, process=f"Spot detection: Finished"))


def create_spot_mask(spots: list, mask: dict, mask_seg: dict, radius: float, thickness: int = 1):
    """
    Create a mask and outline for a list of spots.
    Arguments:
        spots (list): List of spot coordinates. For 2D images: [(y, x), ...], for 3D images: [(z, y, x), ...].
        mask (dict): Dictionary with two numpy arrays:
                        - "masks": integer array for the spots.
                        - "outlines": integer array for spots outlines.
        mask_seg (dict): Dictionary with two numpy arrays:
                        - "masks": integer array for segmented cells.
                        - "outlines": integer array for segmented cells outlines.
        radius (float): Radius of each spot in pixels/voxels.
        thickness (int, optional (default=1)): Thickness of the outline in pixels/voxels.

    Returns:
        mask (dict): Dictionary with two numpy arrays:
                        - "masks": integer array for the spots.
                        - "outlines": integer array for spots outlines.
    """
    bool_3d = mask["masks"].ndim == 3
    masks = mask["masks"]
    masks_seg = mask_seg["masks"] if mask_seg is not None else None
    if not np.any(masks_seg):
        masks_seg = None
    outlines = mask["outlines"]

    for i, coordinates in enumerate(spots):
        spot_id = i + 1

        if not bool_3d:
            y, x = coordinates
            y, x = int(round(y)), int(round(x))
            h, w = masks.shape  # Z,X,Y

            x_min = int(max(x - radius - thickness, 0))
            x_max = int(min(x + radius + thickness + 1, w))  # end is exclusive
            y_min = int(max(y - radius - thickness, 0))
            y_max = int(min(y + radius + thickness + 1, h))  # end is exclusive

            x_grid, y_grid = np.ogrid[x_min:x_max, y_min:y_max]
            eu_dist = np.sqrt((x_grid - x) ** 2 + (y_grid - y) ** 2)  # Euclidean distance

            # bb is bounding_box
            bb_masks = masks[x_min:x_max, y_min:y_max]
            bb_masks_seg = masks_seg[x_min:x_max, y_min:y_max] if masks_seg is not None else None
            bb_outlines = outlines[x_min:x_max, y_min:y_max]

            if bb_masks_seg is not None:
                bb_masks[(eu_dist <= radius) & (bb_masks_seg != 0)] = spot_id
                bin_mask = (bb_masks == spot_id)
                outline_mask = binary_dilation(bin_mask, iterations=thickness) & (~bin_mask)
                bb_outlines[outline_mask] = spot_id
            else:
                bb_masks[eu_dist <= radius] = spot_id
                bin_mask = (bb_masks == spot_id)
                outline_mask = binary_dilation(bin_mask, iterations=thickness) & (~bin_mask)
                bb_outlines[outline_mask] = spot_id
        else:
            z, y, x = coordinates
            z, y, x = int(round(z)), int(round(y)), int(round(x))
            d, h, w = masks.shape  # Z,Y,X

            z_min = int(max(z - radius - thickness, 0))
            z_max = int(min(z + radius + thickness + 1, d))  # end is exclusive
            x_min = int(max(x - radius - thickness, 0))
            x_max = int(min(x + radius + thickness + 1, w))  # end is exclusive
            y_min = int(max(y - radius - thickness, 0))
            y_max = int(min(y + radius + thickness + 1, h))  # end is exclusive

            z_grid, x_grid, y_grid = np.ogrid[z_min:z_max, x_min:x_max, y_min:y_max]
            eu_dist = np.sqrt((z_grid - z) ** 2 + (x_grid - x) ** 2 + (y_grid - y) ** 2)  # Euclidean distance

            # bb is bounding box
            bb_masks = masks[z_min:z_max, x_min:x_max, y_min:y_max]
            bb_masks_seg = masks_seg[z_min:z_max, x_min:x_max, y_min:y_max] if masks_seg is not None else None
            bb_outlines = outlines[z_min:z_max, x_min:x_max, y_min:y_max]

            if bb_masks_seg is not None:
                bb_masks[(eu_dist <= radius) & (bb_masks_seg != 0)] = spot_id
                bin_mask = (bb_masks == spot_id)
                outline_mask = binary_dilation(bin_mask, iterations=thickness) & (~bin_mask)
                bb_outlines[outline_mask] = spot_id
            else:
                bb_masks[eu_dist <= radius] = spot_id
                bin_mask = (bb_masks == spot_id)
                outline_mask = binary_dilation(bin_mask, iterations=thickness) & (~bin_mask)
                bb_outlines[outline_mask] = spot_id

    return mask
