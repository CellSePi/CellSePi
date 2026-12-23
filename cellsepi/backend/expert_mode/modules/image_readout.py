from datetime import datetime
import pathlib

import pandas as pd
from poetry.console.commands import self

from backend.constants import ExportFileType, APP_DIR, downloads_directory, export_directory
from backend.fluorescence import BatchImageReadout
from backend.expert_mode.module import *


class MaskType(str, Enum):
    CYTOPLASM = "Cytoplasm"
    NUCLEI = "Nuclei"
    SPOT = "Spot"
    CUSTOM = "CUSTOM"


class ImageReadoutModule(Module):
    _gui_config = ModuleGuiConfig("ImageReadout",
                                  Categories.OUTPUTS,
                                  "This module handles the readout of the segmented images and saves them in an .xlsx file.")

    def __init__(self, module_id: str = None) -> None:
        super().__init__(module_id)
        self.inputs = InputPorts(
            InputPort("image_paths", dict),
            InputPort("mask_paths", dict),
        )

        self.outputs = OutputPorts(
            OutputPort("table", pd.DataFrame),

        )

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        self.user_Mask_Type: MaskType = MaskType.CUSTOM
        self.user_Custom_Mask_Type: str = ""
        self.user_Export_Directory_Path: DirectoryPath = DirectoryPath(str(export_directory()))
        self.user_Export_File_Name: str = f"fluorescence_readout_{timestamp}"
        self.user_Export_File_Type: ExportFileType = ExportFileType.EXCEL
        self.user_Segmentation_Channel: str = "2"
        self.user_Channel_Prefix: str = "c"

    def run(self):
        path_with_new_suffix = pathlib.Path(
            pathlib.Path(self.user_Export_Directory_Path.path) / self.user_Export_File_Name
        ).with_suffix(self.user_Export_File_Type.value.extension)

        path_with_new_suffix.parent.mkdir(parents=True, exist_ok=True)

        mask_type = self.user_Custom_Mask_Type if self.user_Mask_Type == MaskType.CUSTOM else self.user_Mask_Type.value

        image_readout = BatchImageReadout(
            self.inputs.image_paths.data,
            self.inputs.mask_paths.data,
            self.user_Export_File_Type,
            path_with_new_suffix,
            mask_type,
            self.user_Segmentation_Channel,
            self.user_Channel_Prefix,
            True
        )
        readout_table = image_readout.run(self.event_manager)

        self.outputs.table.data = readout_table
