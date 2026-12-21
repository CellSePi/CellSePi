import math
from enum import Enum
import flet as ft

from backend.expert_mode.modules.colocalization import Colocalization
from backend.expert_mode.modules.image_and_mask_export import ImageExportModule
from backend.expert_mode.modules.image_readout import ImageReadoutModule
from backend.expert_mode.modules.image_segmentation import ImageSegmentationModule
from backend.expert_mode.modules.mask_operations import MaskOperations
from backend.expert_mode.modules.project_3d_to_2d import Project3dTo2d
from backend.expert_mode.modules.read_files import ReadFiles
from backend.expert_mode.modules.review import Review
from backend.expert_mode.modules.table_viewer import TableViewer
from backend.expert_mode.modules.spot_detection import SpotDetectionModule
from backend.expert_mode.modules.read_dir import ReadDir
from backend.expert_mode.modules.active_learning import ActiveLearning

# Constants used in the PipelineBuildingTool(ExpertMode)
CANVAS_HEIGHT = 10000
CANVAS_WIDTH = 10000
MODULE_WIDTH = 235
MODULE_HEIGHT = 80
SPACING_X = 10
SPACING_Y = 20
SHOWROOM_PADDING_X = 20
SHOWROOM_MODULE_COUNT = 4
ARROW_LENGTH = 23
ARROW_ANGLE = math.radians(40)
ARROW_PADDING = -1
ARROW_COLOR = ft.Colors.CYAN_900
INVALID_COLOR = ft.Colors.BLACK54
VALID_COLOR = ft.Colors.WHITE30
MENU_COLOR = ft.Colors.BLACK54
DISABLED_BUTTONS_COLOR = ft.Colors.BLACK12
USER_OPTIONS_LIMIT = 9
ZOOM_VALUE = 0.20
BOTTOM_SPACING = 20
MAIN_ACTIVE_COLOR = ft.Colors.WHITE60
THROTTLE_UPDATE_LINES = 0.036  # ~30FPS
MAX_TOTAL_CHARS_ENUM = 28
DEBUG = False

MODULE_REGISTRY = {
    "READ_FILES": ReadFiles,
    "READ_DIRS": ReadDir,
    "PROJECTION_3D_TO_2D": Project3dTo2d,
    "IMAGE_SEGMENTATION": ImageSegmentationModule,
    "SPOT_DETECTION": SpotDetectionModule,
    "ACTIVE_LEARNING": ActiveLearning,
    "REVIEW": Review,
    "MASK_OPERATIONS": MaskOperations,
    "IMAGE_READOUT": ImageReadoutModule,
    "IMAGE_EXPORT": ImageExportModule,
    "COLOCALIZATION": Colocalization,
    # "TABLE_VIEWER": TableViewer,
}
