import pathlib

from backend.data_util import load_directory, ReturnTypePath
from backend.constants import FileType, create_enum_subset, SourceType, Overwrite
from frontend.gui_directory import DirectoryCard
from backend.expert_mode.module import *

FileSourceFileType = create_enum_subset(
    "DirectoryFileType",
    FileType,
    lambda m: m.value.source == SourceType.FILE,
    fields_to_copy=["name", "extensions"]
)


class ReadFiles(Module):
    _gui_config = ModuleGuiConfig("ReadFiles", Categories.INPUTS, "This module handles the read in of different files.")

    def __init__(self, module_id: str = None) -> None:
        super().__init__(module_id)
        self.outputs = OutputPorts(
            OutputPort("image_paths", dict),
        )
        first_enum_member = list(FileSourceFileType)[0]
        self.user_File_Path: FilePath = FilePath(
            # path=str(pathlib.Path.home() / "Downloads"),
            suffix=first_enum_member.value.extensions
        )
        self.user_File_Type = first_enum_member
        self.user_Overwrite = Overwrite.ALWAYS
        self.on_change_user_file_type = self.update_suffix

    def settings_init(self):
        self.update_suffix()

    def update_suffix(self):
        self.user_File_Path.suffix = self.user_File_Type.value.extensions
        self._settings.update()

    def run(self):
        overwrite = True if self.user_Overwrite == Overwrite.ALWAYS else False

        working_directory = DirectoryCard().select_directory(
            path=self.user_File_Path.path,
            file_type=self.user_File_Type.value.ref,
            event_manager=self.event_manager,
            overwrite=overwrite,
            module_directory=self.get_working_directory()
        )

        self.outputs.image_paths.data = load_directory(
            directory=working_directory,
            return_type=ReturnTypePath.IMAGE_PATHS,
            event_manager=self.event_manager
        )
