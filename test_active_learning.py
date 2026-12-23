import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
CELLSEPI_ROOT = PROJECT_ROOT / "cellsepi"

sys.path.insert(0, str(CELLSEPI_ROOT))

import backend

import flet as ft
from pathlib import Path

from backend.expert_mode.modules.active_learning import ActiveLearning
from backend.expert_mode.event_manager import EventManager
import pathlib

from backend.constants import APP_DIR, FileType, ReturnTypePath
from backend.data_util import consistent_hash, extract_from_directory, DirectoryManager,extract_from_file, load_directory
from backend.expert_mode.event_manager import EventManager



IMAGE_PATHS = r"C:\Users\Jenna\Studium\FS5\data\data\HEK293_mTagBFP_mNeonGreen_CellMaskDR_01.lif"

MASK_PATHS = r"C:\Users\Jenna\.cellsepi\cache\tmp_LIF_6f738360d4fea9fbea4e174f8927a17b6ffa32980c0b8c06676fc602ccfce1dc"

def load_lif_file(lif_path, mask_directory):
    lif_path = pathlib.Path(lif_path)
    mask_directory = pathlib.Path(mask_directory)
    image_dir = pathlib.Path(r"C:\Users\Jenna\.cellsepi\cache\tmp_LIF_6f738360d4fea9fbea4e174f8927a17b6ffa32980c0b8c06676fc602ccfce1dc")

    event_manager = EventManager()

    working_directory = pathlib.Path(
        DirectoryManager(APP_DIR).get_cache_dir_path(
            "active_learning_test/",
            makedir=False
        )
    )
    #print("Ordner existiert:", mask_directory.exists())
    #print("Dateien im Ordner:")
    #for file in mask_directory.iterdir():
    #    print(file.name)

    working_directory.mkdir(parents=True, exist_ok=True)



    # Bildpfade laden
    image_paths = load_directory(
        image_dir,
        mask_suffix="_seg",
        return_type=ReturnTypePath.IMAGE_PATHS
    )

    # Maskenpfade aus dem separaten Output-Ordner laden
    mask_paths = load_directory(
        mask_directory,
        mask_suffix="_seg",
        return_type=ReturnTypePath.MASK_PATHS
    )
    print("mask_paths per",mask_paths)


    return image_paths, mask_paths




def main(page: ft.Page):
    def main(page: ft.Page):
        print("MAIN WIRD AUSGEFÜHRT")

        page.title = "Active Learning Test"
        page.window.width = 1440
        page.window.height = 800

        page.add(ft.Text("TESTFENSTER SICHTBAR"))
        page.update()

        print("Warte auf ActiveLearning")
    print("MAIN WIRD AUSGEFÜHRT")

    page.title = "Active Learning Test"
    page.window.width = 1440
    page.window.height = 800

    page.add(ft.Text("Fenster ist geöffnet"))
    page.update()

    print("Starte ActiveLearning")

    module = ActiveLearning()
    image_paths, mask_paths = load_lif_file(IMAGE_PATHS, MASK_PATHS)

    module.inputs.image_paths.data = image_paths
    module.inputs.mask_paths.data = mask_paths
    module.event_manager = EventManager()

    page.add(module._settings)
    page.window.visible = True
    page.update()

    print("Starte module.run()")
    result = module.run()
    print("module.run():", result)

    page.update()
if __name__ == "__main__":
    ft.run(main)

