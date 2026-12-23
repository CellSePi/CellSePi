import os
import pickle

from backend.expert_mode.limits import Limit
from backend.expert_mode.pipeline_manager import PipelineRunningException
from backend.segmentation import BatchImageSegmentation
from backend.expert_mode.module import *
from backend.constants import ModelType


class ImageSegmentationModule(Module):
    _gui_config = ModuleGuiConfig("ImageSegmentation", Categories.SEGMENTATION,
                                  "This module handles the segmentation of cells for each series on the given segmentation_channel with the provided model in model_path.")

    def __init__(self, module_id: str = None) -> None:
        super().__init__(module_id)
        self.inputs = InputPorts(
            InputPort("image_paths", dict),
            InputPort("mask_paths", dict, opt=True),
        )
        self.outputs = OutputPorts(
            OutputPort("mask_paths", dict),
        )
        self.user_Model_Type: ModelType = ModelType.CUSTOM
        self.user_Model_Path: FilePath = FilePath()
        self.user_Segmentation_Channel: str = "2"
        self.user_Diameter: float = 125.00
        self.limit_user_Diameter: Limit = Limit(min_val=0.00)
        self.user_Mask_Suffix: str = "_seg"
        self.user_Overwrite_Existing_Masks: bool = False
        self.on_change_user_Model_Type = self.update_model_path_activation

    def settings_init(self):
        self.ref_user_Model_Path.animate_opacity = 600
        self.update_model_path_activation()

    def update_model_path_activation(self):
        if self.user_Model_Type is ModelType.CUSTOM:
            self.ref_user_Model_Path.current.opacity = 1
            self._settings.update()
        else:
            self.ref_user_Model_Path.current.opacity = 0
            self._settings.update()

    def run(self):
        if self.inputs.mask_paths.data is None:
            self.inputs.mask_paths.data = {}
        else:
            masks = self.inputs.mask_paths.data
            if self.user_Overwrite_Existing_Masks:
                for img in masks:
                    path = masks[img][self.user_Segmentation_Channel]
                    if os.path.exists(path):
                        os.remove(path)
                    masks[img].pop(self.user_Segmentation_Channel, None)

        base_dir = self.get_working_directory()

        try:
            BatchImageSegmentation(
                segmentation_channel=self.user_Segmentation_Channel,
                diameter=self.user_Diameter,
                suffix=self.user_Mask_Suffix
            ).run(
                self.event_manager,
                self.inputs.image_paths.data,
                self.inputs.mask_paths.data,
                self.user_Model_Path.path,
                model_type=self.user_Model_Type,
                module_directory=base_dir,
                cancel_event=self._cancel_event
            )
        except pickle.UnpicklingError as ex:
            raise PipelineRunningException("Segmentation Error",
                                           "Invalid or corrupted file. Please select a valid model.")

        self.outputs.mask_paths.data = self.inputs.mask_paths.data
