from backend.data_util import load_directory, ReturnTypePath
from backend.expert_mode.module import *
from backend.constants import SourceType, create_enum_subset, FileType, Overwrite
from frontend.gui_directory import DirectoryCard

DirectorySourceFileType = create_enum_subset(
    "DirectoryFileType",
    FileType,
    lambda m: m.value.source == SourceType.DIRECTORY,
    fields_to_copy=["name"]
)


class ReadDir(Module):
    _gui_config = ModuleGuiConfig("ReadDir", Categories.INPUTS,
                                  "This module handles the read in of a directory and if available reads in the mask of the images.")

    def __init__(self, module_id: str = None) -> None:
        super().__init__(module_id)
        self.outputs = OutputPorts(
            OutputPort("image_paths", dict),
            OutputPort("mask_paths", dict),
        )
        self.user_Directory_Path: DirectoryPath = DirectoryPath()
        first_enum_member = list(DirectorySourceFileType)[0]
        self.user_Dir_Type = first_enum_member
        self.user_Overwrite = Overwrite.ALWAYS
        self.user_Channel_Prefix: str = "c"
        self.user_Mask_Suffix: str = "_seg"

    def run(self):
        overwrite = True if self.user_Overwrite == Overwrite.ALWAYS else False
        working_directory = DirectoryCard().select_directory(
            self.user_Directory_Path.path,
            self.user_Dir_Type.value.ref,
            self.user_Channel_Prefix,
            self.user_Mask_Suffix,
            self.event_manager,
            overwrite,
            module_directory=self.get_working_directory()
        )
        self.outputs.image_paths.data, self.outputs.mask_paths.data = load_directory(
            directory=working_directory,
            mask_suffix=self.user_Mask_Suffix,
            return_type=ReturnTypePath.BOTH_PATHS,
            event_manager=self.event_manager
        )
