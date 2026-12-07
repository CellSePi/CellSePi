import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PROJECT_ROOT / "cellsepi"
DRAWING_ROOT = PROJECT_ROOT.parent / "CellSePiDrawing"

print("PROJECT_ROOT:", PROJECT_ROOT)
print("SRC_ROOT:", SRC_ROOT, SRC_ROOT.exists())
print("backend exists:", (SRC_ROOT / "backend").exists())
print("DRAWING_ROOT:", DRAWING_ROOT, DRAWING_ROOT.exists())

sys.path.insert(0, str(SRC_ROOT))
sys.path.insert(0, str(DRAWING_ROOT))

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
    page.title = "CellSePi – ActiveLearning Test"
    page.window.width = 1600
    page.window.height = 1000
    page.padding = 0

    module = ActiveLearning()
    image_paths, mask_paths = load_lif_file(
        lif_path=r"C:\Users\Jenna\.cellsepi\cache\tmp_LIF_6f738360d4fea9fbea4e174f8927a17b6ffa32980c0b8c06676fc602ccfce1dc - Kopie",
        mask_directory=r"C:\Users\Jenna\.cellsepi\cache\tmp_LIF_6f738360d4fea9fbea4e174f8927a17b6ffa32980c0b8c06676fc602ccfce1dc"
    )

    print("mask_paths", mask_paths)


    # Eingänge des Moduls setzen
    module.inputs.image_paths.data = image_paths
    module.inputs.mask_paths.data = mask_paths

    # EventManager initialisieren
    module.event_manager = EventManager()

    # GUI zuerst an die Page anhängen.
    # run() greift unter anderem auf self._canvas.page.run_task zu.
    page.add(module._settings)
    page.update()

    # Modul initialisieren und Galerie aufbauen
    module.run()


if __name__ == "__main__":
    ft.app(target=main)
