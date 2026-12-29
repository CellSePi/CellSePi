import pathlib
import shutil
import asyncio
import base64
import json
import os
import pickle
import subprocess
from backend.active_learning_base import *
import numpy as np

from backend.constants import MAIN_COLOR, HIGHLIGHT_COLOR, ERROR_COLOR, SUCCESS_COLOR
from image_editing_view import ImageEditingView

from backend.data_util import convert_tiffs_to_png_parallel
from backend.expert_mode.listener import OnPipelineChangeEvent, ProgressEvent
from backend.expert_mode.module import *

from backend.images import BatchImageSegmentation
from backend.model_types import ModelType
from backend.worker_util import get_worker_env, get_multi_worker_command
from cellsepi.backend.flow_analysis import select_images_by_uncertainty




class ActiveLearning(Module):

    mask_color = (255,0,0)
    mask_opacity = 128
    outline_color = (0,255,0)

    _instances = []

    _gui_config = ModuleGuiConfig("ActiveLearning", Categories.MANUAL, "Review segmentation results and use corrected masks for model training.")

    def __init__(self, module_id:str=None)-> None:
        super().__init__(module_id)

        self._edit_allowed = None
        self.model_path_to_use = None
        self.inputs = InputPorts(
            InputPort("image_paths", dict),
            InputPort("mask_paths", dict,True),

        )

        self.outputs = OutputPorts(
            OutputPort("mask_paths", dict),

        )
        self._icon_reviewed = {}
        # Review state
        self.image_id = None
        self._icon_review_selected = {}
        self._review_image_cards = {}
        self.channel_id = None
        self.reviewed_images = set()
        self._mask_available = {}
        self.unapproved_masks = {}
        # Review settings
        self.user_segmentation_channel = "2"

        self.reviewed_count_text = ft.Text(
            "Reviewed images: 0"
        )

        self.pending_count_text = ft.Text(
            "Pending images: 0"
        )

        self.training_round_text = ft.Text(
            "Active learning round: 1"
        )

        # Gallery status icons
        self._icon_check = {}
        self._icon_x = {}
        self.image_area_visible = True
        self.toggle_button = ft.IconButton(
            icon=ft.Icons.KEYBOARD_ARROW_UP,
            on_click=self.toggle_image_area,
            tooltip="Expand/Collape editing window",
        )



        # Selected images
        self._selected_images_visualise = {}
        self.selected_for_review = set()
        self.approved_training_images = set()
        self.manual_selection_mode = False

        #Learning settiings
        self.learning_strategy = None
        self.uncertainty_threshold = 0.5
        self.review_batch_size = 10

        #Training state
        self.training_enabled = False
        self.training_running = False

        # Segmentation settings
        self.user_model_type = ModelType.CP_SAM_V2
        self.user_model_path = FilePath()
        self.model_to_use = None
        self.user_diameter = 125.0
        self.user_mask_suffix = "_seg"
        self.user_overwrite_existing_masks = False
        self.segmentation_terminal_list = ft.ListView(
            expand=True,
            spacing=2,
            auto_scroll=True,
        )


        # Training settings
        self._training_error_occurred = False
        self.model_type_str = ModelType.CP_SAM_V2.value.name
        self.epochs = 100
        self.learning_rate = 0.00001
        self.weight = 0.1
        self.model_name = "new_model"
        self.diameter = 0.0
        self.re_train_model = False
        self.pretrained_path = None
        self.gpu_flag = False
        self.use_trained_model_checkbox = ft.Checkbox(
            label="Use my trained model",
            value=False,
        )

        self.training_terminal_list = ft.ListView(
            expand=True,
            spacing=2,
            auto_scroll=True,
        )

        # Process state
        self.segmentation_running = False
        self.training_running = False
        self.training_process = None
        self.review_progress_text = ft.Text(
            "Start selection",
            size=14,
        )

        self.review_progress_bar = ft.ProgressBar(
            value=0,
            visible=False,
        )

        # Training output
        self.training_status = ft.Text("Training not started")
        self.training_progress = ft.ProgressBar(value=0, visible=False)
        self.terminal_list = ft.ListView(
            expand=True,
            spacing=2,
            auto_scroll=True,
        )
        self.trained_model_path = None

        self._image_gallery = ft.ListView(expand=True)

        self._canvas = ImageEditingView(on_mask_change = self._mask_update_async)

        self._canvas.auto_adjust = True
        self._canvas.mask_color = self.mask_color
        self._canvas.outline_color = self.outline_color
        self._canvas.mask_opacity = self.mask_opacity

        #GUI
        self._preview_image_paths = {}

        # GUI

        self._learning_tab = self._build_learning_tab()
        self._review_tab = self._build_review_tab()
        self._training_tab = self._build_training_tab()
        self._segmentation_tab = self._build_segmentation_tab()

        self._control_tabs = ft.Tabs(
            length=3,
            expand=True,
            content=ft.Column(
                expand=True,
                controls=[
                    ft.TabBar(
                        tabs=[
                            ft.Tab(label="Image Selection"),
                            ft.Tab(label="Learning"),
                            ft.Tab(label="Segmentation"),
                        ]
                    ),
                    ft.TabBarView(
                        expand=True,
                        controls=[
                            self._learning_tab,
                            self._training_tab,
                            self._segmentation_tab,
                        ],
                    ),
                ],
            ),
        )

        self._control_panel = ft.Card(
            content=ft.Container(
                content=self._control_tabs,
                padding=15,
                expand=True,
            ),
            height=220,
        )

        self.image_container = ft.Container(
            content=self._canvas,
            expand=True,
        )

        self._editor_panel = ft.Column(
            controls=[
                self.toggle_button,
                self.image_container,
                self._control_panel,
            ],
            expand=3,
            spacing=10,
        )

        self._gallery_tabs = ft.Tabs(
            length=2,
            expand=True,
            content=ft.Column(
                expand=True,
                controls=[
                    ft.TabBar(
                        tabs=[
                            ft.Tab(label="Image Gallery"),
                            ft.Tab(label="Review"),
                        ]
                    ),
                    ft.TabBarView(
                        expand=True,
                        controls=[
                            self._image_gallery,
                            self._review_tab,
                        ],
                    ),
                ],
            ),
        )

        self._settings = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=self._editor_panel,
                        expand=3,
                        padding=10,
                        bgcolor=ft.Colors.WHITE,
                        border_radius=10,
                    ),
                    ft.Container(
                        content=self._gallery_tabs,
                        width=300,
                        expand=True,
                        padding=10,
                        bgcolor=ft.Colors.WHITE,
                        border_radius=10,
                    ),
                ],
                expand=True,
                spacing=15,
            ),
            width=1250,
            height=750,
            padding=15,
            bgcolor=ft.Colors.GREY_100,
            border_radius=15,
        )

        ActiveLearning._instances.append(self)

    def run(self):

        self.event_manager.notify(
            ProgressEvent(percent=0, process="Preparing: starting")
        )

        #mask paths
        if self.inputs.mask_paths.data is None:
            self.inputs.mask_paths.data = {}

        working_directory = self.get_working_directory()

        original_mask_paths = self.inputs.mask_paths.data
        new_mask_paths = {}

        for image_id in original_mask_paths:
            new_mask_paths[image_id] = {}

            for channel_id, path in original_mask_paths[image_id].items():
                path = pathlib.Path(path)
                file_name = path.name
                new_path = pathlib.Path(working_directory) / file_name

                shutil.copy2(path, new_path)

                new_mask_paths[image_id][channel_id] = str(new_path)

        self.inputs.mask_paths.data = new_mask_paths

        #reset state
        self._icon_x = {}
        self._icon_check = {}
        self._selected_images_visualise = {}
        self._icon_reviewed = {}

        self.image_id = None
        self.channel_id = None

        self.reviewed_images.clear()
        self.selected_for_review.clear()

        self._image_gallery.controls.clear()

        #initialize image editor
        self._canvas.set_main_paths(self.inputs.image_paths.data)
        self._canvas.set_mask_paths(self.inputs.mask_paths.data)
        self._canvas.reset_image(without_update=True)

        self._edit_allowed = True

        self.event_manager.notify(
            ProgressEvent(percent=100, process="Preparing: finished")
        )

        #image previews
        self.event_manager.notify(
            ProgressEvent(percent=0, process="Loading Images: Starting")
        )

        src = convert_tiffs_to_png_parallel(self.inputs.image_paths.data)
        self._preview_image_paths = src

        n_series = len(src)

        #image gallery and image selection
        async def select_image(img_id, c_id):

            # Hide previous selection
            if (
                    self.image_id is not None
                    and self.image_id in self._selected_images_visualise
            ):
                if (
                        self.channel_id is not None
                        and self.channel_id in self._selected_images_visualise[self.image_id]
                ):
                    selected_control = (
                        self._selected_images_visualise[self.image_id][self.channel_id]
                    )

                    selected_control.visible = False
                    selected_control.update()

            # Update selected image
            self.image_id = img_id
            self.channel_id = c_id

            selected_control = self._selected_images_visualise[img_id][c_id]
            selected_control.visible = True
            selected_control.update()

            # Load image into editor
            self._canvas.select_image(
                img_id,
                c_id,
                self.user_segmentation_channel
            )


        for iN, image_id in enumerate(src):

            cur_image_paths = src[image_id]

            self._selected_images_visualise[image_id] = {}

            # Selection indicators for each channel
            for channel_id in cur_image_paths:
                self._selected_images_visualise[image_id][channel_id] = ft.Container(
                    width=154,
                    height=154,
                    border=ft.Border.all(4, HIGHLIGHT_COLOR),
                    alignment=ft.Alignment.CENTER,
                    visible=False,
                    padding=5
                )

            # Channel previews
            group_row = ft.Row(
                [
                    ft.Column(
                        [
                            ft.GestureDetector(
                                content=ft.Container(
                                    ft.Stack(
                                        [
                                            ft.Image(
                                                src=cur_image_paths[channel_id],
                                                height=150,
                                                width=150,
                                                fit=ft.BoxFit.CONTAIN,
                                                gapless_playback=True
                                            ),
                                            self._selected_images_visualise[image_id][channel_id]
                                        ]
                                    ),
                                    width=156,
                                    height=156
                                ),
                                on_tap=lambda e, img_id=image_id, c_id=channel_id: (
                                    self._canvas.page.run_task(
                                        select_image,
                                        img_id,
                                        c_id
                                    )
                                )
                            ),
                            ft.Text(
                                channel_id,
                                size=10,
                                text_align=ft.TextAlign.CENTER
                            )
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=5
                    )
                    for channel_id in cur_image_paths
                ],
                alignment=ft.MainAxisAlignment.START,
                spacing=10,
                scroll=ft.ScrollMode.AUTO
            )

            # Mask availability indicators
            self._icon_check[image_id] = ft.Icon(
                ft.Icons.CHECK,
                color=SUCCESS_COLOR,
                size=17,
                visible=False,
                tooltip="Mask is available"
            )

            self._icon_x[image_id] = ft.Icon(
                ft.Icons.CLOSE,
                size=17,
                visible=True,
                tooltip="Mask not available"
            )



            self._icon_reviewed[image_id] = ft.Text(
                "Approved",
                color=SUCCESS_COLOR,
                size=12,
                weight=ft.FontWeight.BOLD,
                visible=image_id in self.reviewed_images,
            )
            self.update_mask_check(image_id, update=False)

            # Gallery entry

            self._image_gallery.controls.append(
                self._build_gallery_entry(image_id, group_row)
            )

            self.event_manager.notify(
                ProgressEvent(
                    percent=int((iN + 1) / n_series * 100),
                    process=f"Loading Images: {iN + 1}/{n_series}"
                )
            )

            self._image_gallery.update()

        self.event_manager.notify(
            ProgressEvent(percent=100, process="Loading Images: Finished")
        )

        return True

    async def _mask_update_async(self, image_id, mask_added_or_removed):

        if mask_added_or_removed:
            self.update_mask_check(image_id)

        if self.learning_strategy == "Manual":
            self.selected_for_review.add(image_id)
            self._update_review_images()

    def update_mask_check(self, image_id, update=True):

        mask_channels = self.inputs.mask_paths.data.get(image_id, {})

        has_mask = self.user_segmentation_channel in mask_channels

        self._icon_check[image_id].visible = has_mask
        self._icon_x[image_id].visible = not has_mask

        approved = False

        if has_mask:
            mask_path = mask_channels[self.user_segmentation_channel]

            mask_data = np.load(
                mask_path,
                allow_pickle=True
            ).item()

            approved = mask_data.get("approved", False)

        self._icon_reviewed[image_id].visible = approved

        if update:
            self._icon_check[image_id].update()
            self._icon_x[image_id].update()
            self._icon_reviewed[image_id].update()

    def update_all_masks_check(self):
        """
        Updates the symbol next to series number of image for every image_id in mask_paths.
        """
        if self.inputs.image_paths.data is not None:
            for image_id in self.inputs.image_paths.data:
                self.update_mask_check(image_id)

    def _build_review_tab(self):
        self.review_images_container = ft.Container(
            expand=True,
            padding=10,
            border=ft.Border.all(1, ft.Colors.TRANSPARENT),
        )

        return ft.Container(
            expand=True,
            padding=10,
            content=ft.Column(
                expand=True,
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text(
                                "Review images",
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Button(
                                "Mark as reviewed",
                                icon=ft.Icons.CHECK,
                                on_click=lambda e: self.mark_as_reviewed(self.image_id),
                            ),
                        ],
                        spacing=15,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self.review_images_container,
                ],
                spacing=10,
            ),
        )

    def _build_learning_tab(self):
        self.learning_strategy_dropdown = ft.Dropdown(
            hint_text="Choose mode",
            options=[
                ft.dropdown.Option("Manual"),
                ft.dropdown.Option("Assisted"),
            ],
            on_select=self._on_learning_strategy_changed,
        )

        self.sampling_size_field = ft.TextField(
            label="Sampling size",
            value="10",
            width=150,
            visible=False,
        )

        self.uncertainty_threshold_slider = ft.Slider(
            min=0,
            max=1,
            value=0.4,
            divisions=20,
            expand=True,
        )

        self.uncertainty_threshold_slider = ft.Slider(
            min=0,
            max=1,
            value=0.4,
            divisions=20,
            expand=True,
            on_change=self._on_uncertainty_threshold_changed,
        )

        self.uncertainty_threshold_value = ft.Text(
            "0.40",
            width=40,
            text_align=ft.TextAlign.END,
        )

        self.uncertainty_threshold_container = ft.Container(
            content=ft.Column(
                spacing=0,
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text("Uncertainty threshold"),
                            self.uncertainty_threshold_value,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    self.uncertainty_threshold_slider,
                ],
            ),
            width=280,
            visible=False,
        )

        self.sampling_button = ft.Button(
            "Select images for review",
            icon=ft.Icons.AUTO_AWESOME,
            visible=False,
            on_click=self._on_select_images_for_review,
        )

        return ft.Container(
            padding=15,
            content=ft.Column(
                scroll = ft.ScrollMode.AUTO,
                controls=[
                    ft.Text("Learning strategy", weight=ft.FontWeight.BOLD),
                    ft.Row(
                        controls=[
                            self.learning_strategy_dropdown,
                            self.sampling_size_field,
                            self.uncertainty_threshold_container,
                        ],
                        alignment=ft.MainAxisAlignment.START,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=10,
                    ),
                    ft.Row(
                        controls=[
                            self.review_progress_text,
                            self.review_progress_bar,
                            self.sampling_button,
                        ],
                        spacing=5,
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=15,
            ),
        )


    def _build_training_tab(self):
        self.model_dropdown = ft.Dropdown(
            label="Model Type",
            value=ModelType.CP_SAM_V2.value.name,
            options=[
                ft.dropdown.Option(
                    key=v.value.name,
                    text=v.value.name,
                )
                for v in ModelType
                if v != ModelType.CUSTOM
            ],
            on_select=self._on_model_changed,
        )

        self.epochs_field = ft.TextField(
            label="Epochs",
            value="100",
            width=110,
        )

        self.learning_rate_field = ft.TextField(
            label="Learning rate",
            value="0.00001",
            width=150,
        )

        self.weight_field = ft.TextField(
            label="Weight",
            value="0.1",
            width=110,
        )

        self.model_name_field = ft.TextField(
            label="Model name",
            value="new_model",
            expand=True,
        )

        self.diameter_field = ft.TextField(
            label="Diameter",
            value="0.0",
            width=110,
        )

        self.retrain_checkbox = ft.Checkbox(
            label="Retrain existing model",
            value=False,
            on_change=self._on_retrain_changed,
        )

        self.pretrained_path_field = ft.TextField(
            label="Pretrained model path",
            value="",
            expand=True,
            disabled=True,
        )

        self.gpu_checkbox = ft.Checkbox(
            label="Use GPU",
            value=False,
        )

        self.use_trained_model_checkbox = ft.Checkbox(
            label="Use my trained model",
            value=False,
        )

        self.training_button = ft.Button(
            "Start training",
            icon=ft.Icons.MODEL_TRAINING,
            on_click=lambda e: e.page.run_task(self.start_training),
        )

        self.training_button.disabled = False

        return ft.Container(
            padding=15,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.Text("Training settings", weight=ft.FontWeight.BOLD),

                    ft.Row(
                        controls=[
                            ft.Container(
                                content=self.model_dropdown,
                                width=220,
                            ),
                            ft.Container(
                                content=self.epochs_field,
                                width=110,
                            ),
                            ft.Container(
                                content=self.learning_rate_field,
                                width=150,
                            ),
                            ft.Container(
                                content=self.weight_field,
                                width=110,
                            ),
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),

                    ft.ResponsiveRow(
                        controls=[
                            ft.Container(
                                content=self.model_name_field,
                                col={"sm": 8, "md": 8},
                            ),
                            ft.Container(
                                content=self.diameter_field,
                                col={"sm": 4, "md": 4},
                            ),
                        ],
                        spacing=10,
                        run_spacing=10,
                    ),

                    ft.Divider(),

                    ft.Text("Model configuration", weight=ft.FontWeight.BOLD),
                    self.retrain_checkbox,
                    self.pretrained_path_field,
                    self.gpu_checkbox,

                    ft.Divider(),

                    ft.Text("Training progress", weight=ft.FontWeight.BOLD),
                    self.training_status,
                    self.training_progress,
                    self.training_button,

                    ft.Text("Training log", weight=ft.FontWeight.BOLD),
                    ft.Container(
                        content=self.terminal_list,
                        height=180,
                        border=ft.Border.all(1, MAIN_COLOR),
                        padding=8,
                    ),
                ],
                spacing=12,
            ),
        )

    def _build_segmentation_tab(self):
        self.segmentation_model_dropdown = ft.Dropdown(
            label="Segmentation model",
            value=self.user_model_type.value.name,
            options=self._get_model_options(),
            width=280,
        )

        self.segmentation_channel_field = ft.TextField(
            label="Segmentation channel",
            value="2",
            width=150,
        )

        self.segmentation_diameter_field = ft.TextField(
            label="Diameter",
            value="125.0",
            width=150,
        )

        self.segmentation_status = ft.Text("Segmentation not started")

        self.segmentation_button = ft.Button(
            "Start segmentation",
            icon=ft.Icons.PLAY_CIRCLE,
            on_click=lambda e: e.page.run_task(self.start_segmentation),
        )

        return ft.Container(
            padding=15,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.Text(
                        "Segmentation settings",
                        weight=ft.FontWeight.BOLD,
                    ),

                    ft.Row(
                        controls=[
                            self.segmentation_model_dropdown,
                            self.segmentation_channel_field,
                            self.segmentation_diameter_field,
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                    ),

                    ft.Divider(),

                    self.segmentation_status,
                    self.segmentation_button,
                ],
                spacing=12,
            ),
        )

    def finished(self):

        self.outputs.mask_paths.data = self.inputs.mask_paths.data

        self._canvas.disable_editing_without_update()

    def mark_as_reviewed(self, image_id):

        if image_id is None:
            return

        self.reviewed_images.add(image_id)
        self.approved_training_images.add(image_id)
        self.selected_for_review.discard(image_id)

        for indicator in self._selected_images_visualise[image_id].values():
            indicator.visible = False
            indicator.update()

        mask_channels = self.inputs.mask_paths.data.get(image_id, {})

        #mark as modified and used for training
        for channel_id, mask_path in mask_channels.items():
            if not mask_path or not os.path.isfile(mask_path):
                continue

            mask_data = np.load(mask_path, allow_pickle=True).item()

            mask_data["approved"] = True

            np.save(mask_path, mask_data, allow_pickle=True)



        self.image_id = None
        self.channel_id = None

        # Nur Approved-Status aktualisieren
        self.update_review_check(image_id)

        # Review-Auswahl aktualisieren
        self.update_review_icons()

        self._update_review_images()

    def update_review_check(self, image_id):

        if image_id not in self._icon_reviewed:
            return

        self._icon_reviewed[image_id].visible = (
                image_id in self.reviewed_images
        )

        self._icon_reviewed[image_id].update()

    async def update_review_selection(self):

        self.review_progress_bar.visible = True
        self.review_progress_bar.value = 0
        self.review_progress_text.value = "Analysing images ..."
        self.review_progress_bar.update()
        self.review_progress_text.update()

        sampling_size = int(self.sampling_size_field.value)
        flow_threshold = self.uncertainty_threshold_slider.value

        loop = asyncio.get_running_loop()

        def report_progress(current, total):
            progress = current / total if total else 0

            loop.call_soon_threadsafe(
                self._update_review_progress,
                progress,
                current,
                total,
            )

        try:
            selected_images = await asyncio.to_thread(
                select_images_by_uncertainty,
                self.unapproved_masks if self.unapproved_masks else self.inputs.mask_paths.data,
                sampling_size,
                self.user_segmentation_channel,
                flow_threshold,
                report_progress,
            )

            self.selected_for_review = set(selected_images)

            self.image_id = None
            self.channel_id = None

            self.update_review_icons()
            self._update_review_images()
            self._image_gallery.update()

            self.review_progress_text.value = (
                f"Finished! Continue in review tab."
            )
            self.review_progress_bar.value = 1

        except Exception as e:
            self.review_progress_text.value = f"There was an error during uncertainty analysis: {e}"
            raise

        finally:
            self.review_progress_bar.update()
            self.review_progress_text.update()

    def update_review_icons(self):

        for image_id, icon in self._icon_reviewed.items():
            icon.visible = image_id in self.reviewed_images

        for image_id, icon in self._icon_review_selected.items():
            icon.visible = image_id in self.selected_for_review

        self._image_gallery.update()

    def _on_learning_strategy_changed(self, e):
        self.learning_strategy = e.control.value


        is_assisted = self.learning_strategy == "Assisted"

        self.sampling_button.visible = is_assisted
        self.sampling_button.text = "Select images for review"
        self.sampling_button.icon = ft.Icons.AUTO_AWESOME

        self.manual_selection_mode = False

        self.sampling_size_field.visible = is_assisted
        self.uncertainty_threshold_container.visible = is_assisted

        self.sampling_size_field.update()
        self.uncertainty_threshold_container.update()
        self.sampling_button.update()

    def _on_model_changed(self, e):
        self.model_type_str = e.control.value

    def _on_retrain_changed(self, e):
        self.pretrained_path_field.disabled = not e.control.value
        self.pretrained_path_field.update()

    async def start_segmentation(self, e=None):
        if self.segmentation_running or self.training_running:
            return

        self.segmentation_running = True
        self.segmentation_button.disabled = True
        self.training_button.disabled = True
        self.segmentation_status.value = "Segmentation running..."
        self.segmentation_button.update()
        self.training_button.update()
        self.segmentation_status.update()

        selected_model = self.segmentation_model_dropdown.value

        standard_model = next(
            (
                v for v in ModelType
                if v.value.name == selected_model
            ),
            None,
        )

        if standard_model is not None:
            self.user_model_type = standard_model
            self.model_to_use = standard_model
            self.model_path_to_use = self.user_model_path.path
        else:
            self.model_to_use = ModelType.CUSTOM
            self.model_path_to_use = selected_model

        self.user_segmentation_channel = self.segmentation_channel_field.value
        self.user_diameter = float(self.segmentation_diameter_field.value)

        try:
            await asyncio.to_thread(self._run_segmentation)

            self._reset_review_selection()

            self.segmentation_status.value = "Segmentation finished"
            self.update_all_masks_check()


        except pickle.UnpicklingError:
            self.segmentation_status.value = "Invalid or corrupted model file"

        except Exception as ex:
            self.segmentation_status.value = f"Segmentation error: {ex}"

        finally:

            self.segmentation_running = False
            self.segmentation_button.disabled = False
            self.training_button.disabled = False

            self.segmentation_button.update()
            self.training_button.update()
            self.segmentation_status.update()

    def _run_segmentation(self):
        if self.inputs.mask_paths.data is None:
            self.inputs.mask_paths.data = {}

        images_for_seg = {}
        masks_for_seg = {}

        self.segmentation_status.value = "Filtering for unapproved images..."
        self.segmentation_status.update()
        for image_id, image_channels in self.inputs.image_paths.data.items():

            mask_path = (
                self.inputs.mask_paths.data
                .get(image_id, {})
                .get(self.user_segmentation_channel)
            )

            # Check whether an existing mask is approved
            if mask_path and os.path.isfile(mask_path):
                try:
                    mask_data = np.load(
                        mask_path, allow_pickle=True
                    ).item()

                    if mask_data.get("approved", False):
                        continue

                except Exception as ex:
                    print(f"Could not read mask {mask_path}: {ex}")

            images_for_seg[image_id] = image_channels

            masks_for_seg[image_id] = self.inputs.mask_paths.data.get(
                image_id, {})




        if not images_for_seg:
            self._canvas.page.show_dialog(
                ft.SnackBar(
                    content=ft.Text(
                        "All masks are already approved. Nothing to segment."
                    ),
                    bgcolor=ft.Colors.GREEN_700,
                    duration=3000,
                )
            )

            self.outputs.mask_paths.data = self.inputs.mask_paths.data
            return
        self.segmentation_status.value = "Segment images...."
        self.segmentation_status.update()

        BatchImageSegmentation(
            segmentation_channel=self.user_segmentation_channel,
            diameter=self.user_diameter,
            suffix=self.user_mask_suffix,
        ).run(
            self.event_manager,
            images_for_seg,
            masks_for_seg,
            self.model_path_to_use,
            model_type=self.model_to_use,
            module_directory=self.get_working_directory(),
            cancel_event=self._cancel_event,
            active_learning=True,
        )
        for image_id, channels in masks_for_seg.items():
            self.inputs.mask_paths.data[image_id] = channels

        #update the unapproved masks for the review filtering
        self.unapproved_masks = {}

        for image_id, channels in self.inputs.mask_paths.data.items():
            mask_path = channels.get(self.user_segmentation_channel)

            if not mask_path or not os.path.isfile(mask_path):
                continue

            try:
                mask_data = np.load(mask_path, allow_pickle=True).item()

                if not bool(mask_data.get("approved", False)):
                    self.unapproved_masks[image_id] = channels

            except Exception as ex:
                print(f"Could not read mask {mask_path}: {ex}")

        self.outputs.mask_paths.data = self.inputs.mask_paths.data

    async def start_training(self, e=None):
        self.manual_selection_mode = False

        self.sampling_button.text = "Select images for review"
        self.sampling_button.icon = ft.Icons.AUTO_AWESOME
        self.sampling_button.update()

        self._training_error_occurred = False
        self.trained_model_path = None
        if self.training_running or self.segmentation_running:
            return

        try:
            epochs = int(self.epochs_field.value)
            learning_rate = float(self.learning_rate_field.value)
            weight = float(self.weight_field.value)
            diameter = float(self.diameter_field.value)
        except (TypeError, ValueError):
            self.training_status.value = "Invalid training parameters"
            self.training_status.update()
            return

        models_dir = pathlib.Path.home() / ".cellsepi"
        models_dir.mkdir(parents=True, exist_ok=True)

        try:
            training_dir, image_count = (
                self.prepare_active_learning_training_data()
            )
        except ValueError as ex:
            self.training_status.value = str(ex)
            self.training_status.update()
            return

        mask_filter = "_seg.npy"
        mask_glob = "*_seg.npy"


        if image_count == 0:
            self.training_status.value = (
                "No approved and corrected training images found."
            )
            self.training_status.update()
            return

        available_masks = list(training_dir.glob(mask_glob))
        print("available masks:", len(available_masks))

        if not available_masks:
            self.training_status.value = "No training masks found"
            self.training_status.update()
            return



        pretrained_path = (
            self.pretrained_path_field.value.strip()
            if self.retrain_checkbox.value
            else None
        )

        if self.retrain_checkbox.value and (
                not pretrained_path or not pathlib.Path(pretrained_path).is_file()
        ):
            self.training_status.value = "Please select a valid pretrained model"
            self.training_status.update()
            return

        self.training_running = True
        self.training_button.disabled = True
        self.segmentation_button.disabled = True

        self.training_status.value = "Training running..."
        self.training_progress.visible = True
        self.training_progress.value = None

        self.terminal_list.controls.clear()

        self.training_button.update()
        self.segmentation_button.update()
        self.training_status.update()
        self.training_progress.update()
        self.terminal_list.update()

        config = {
            "model_type_str": self.model_dropdown.value,
            "working_dir": str(training_dir),
            "mask_filter": mask_filter,
            "weight": weight,
            "sgd_value": bool(self.retrain_checkbox.value),
            "learning_rate": learning_rate,
            "epochs": epochs,
            "model_name": self.model_name_field.value,
            "save_path": str(models_dir),
            "gpu_flag": bool(self.gpu_checkbox.value),
            "pretrained_path": pretrained_path,
            "diameter": diameter if diameter > 0 else None,
            "standard_aug": True,
            "additional_aug": False,
            "brightness": 0.0,
            "contrast": 0.0,
            "noise": 0.0,
        }

        try:
            cmd = get_multi_worker_command()
            cmd.append("train")

            config_str = json.dumps(config)
            config_b64 = base64.b64encode(
                config_str.encode("utf-8")
            ).decode("utf-8")

            cmd.append(config_b64)

            self.training_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                env=get_worker_env(),
            )

            self._canvas.page.run_thread(self._training_stdout_listener)

        except Exception as ex:
            self.training_status.value = f"Could not start training: {ex}"
            self._finish_training()

    def _training_stdout_listener(self):
        error_occurred = False
        raw_output = []

        for line in iter(self.training_process.stdout.readline, ""):
            if not line:
                break

            try:
                msg = json.loads(line)
                msg_type = msg.get("type")

                if msg_type == "error":
                    error_occurred = True
                    self._training_error_occurred = True

                elif msg_type == "finished":
                    model_path = msg.get("model_path")

                    if model_path and pathlib.Path(model_path).is_file():
                        self.trained_model_path = str(
                            pathlib.Path(model_path).resolve()
                        )
                    else:
                        error_occurred = True
                        self._training_error_occurred = True
                        msg = {
                            "type": "error",
                            "text": "Training finished, but the trained model file was not found.",
                            "error_trace": f"Model path: {model_path}"
                        }

                self._canvas.page.run_task(
                    self._handle_training_message,
                    msg
                )


            except json.JSONDecodeError:

                if line.strip():
                    raw_output.append(line.strip())

                    self._canvas.page.run_task(

                        self._handle_training_message,

                        {

                            "type": "log",

                            "text": line.strip()

                        }

                    )

        self.training_process.wait()

        if self.training_process.returncode != 0 and not error_occurred:
            msg = {
                "type": "error",
                "text": (
                    f"Training terminated unexpectedly "
                    f"(Exit-Code {self.training_process.returncode})."
                ),
                "error_trace": "\n".join(raw_output),
            }

            self._training_error_occurred = True

            self._canvas.page.run_task(
                self._handle_training_message,
                msg
            )

        self._canvas.page.run_task(self._finish_training)

    async def _handle_training_message(self, msg):
        msg_type = msg.get("type")

        if msg_type == "error":
            color = ERROR_COLOR
            text = msg.get("text", "Training error")

        else:
            color = SUCCESS_COLOR
            text = msg.get("text", msg.get("message", str(msg)))

        self.terminal_list.controls.append(
            ft.Text(
                text,
                color=color,
                selectable=True,
                size=11,
            )
        )

        self.terminal_list.update()

    async def _finish_training(self):
        return_code = (
            self.training_process.returncode
            if self.training_process is not None
            else None
        )

        self.training_running = False
        self.training_progress.visible = False

        if (
                return_code == 0
                and not self._training_error_occurred
                and self.trained_model_path
                and pathlib.Path(self.trained_model_path).is_file()
        ):
            self.training_status.value = "Training finished successfully"

            self.segmentation_model_dropdown.options = self._get_model_options()
            self.segmentation_model_dropdown.value = self.trained_model_path
            self.segmentation_model_dropdown.update()

            self.pretrained_path_field.value = self.trained_model_path
            self.pretrained_path_field.update()

        else:
            self.training_status.value = "Training failed"

        self.training_button.disabled = False
        self.segmentation_button.disabled = False

        self.training_status.update()
        self.training_progress.update()
        self.training_button.update()
        self.segmentation_button.update()

    def _update_review_images(self):

        review_groups = []
        self._review_image_cards = {}

        for image_id in self.selected_for_review:

            channels = self._preview_image_paths.get(image_id, {})
            channel_cards = []

            for channel_id, image_path in channels.items():
                is_selected = (
                        image_id == self.image_id
                        and channel_id == self.channel_id
                )

                card = ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Image(
                                src=image_path,
                                width=150,
                                height=150,
                                fit=ft.BoxFit.CONTAIN,
                                gapless_playback=True,
                            ),
                            ft.Text(
                                f"Channel {channel_id}",
                                size=10,
                                text_align=ft.TextAlign.CENTER,
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=5,
                    ),
                    width=170,
                    height=180,
                    padding=5,
                    border=(
                        ft.Border.all(3, HIGHLIGHT_COLOR)
                        if is_selected else None
                    ),
                    on_click=lambda e, img_id=image_id, c_id=channel_id:
                    self._select_review_image(img_id, c_id),
                )

                self._review_image_cards[(image_id, channel_id)] = card
                channel_cards.append(card)

            image_group = ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text(
                                    image_id,
                                    weight=ft.FontWeight.BOLD,
                                    size=13,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE,
                                    tooltip="Remove from review",
                                    on_click=lambda e, img_id=image_id:
                                    self._remove_review_image(img_id),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Row(
                            controls=channel_cards,
                            spacing=10,
                            scroll=ft.ScrollMode.AUTO,
                        ),
                    ],
                    spacing=5,
                ),
                padding=10,
            )

            review_groups.append(image_group)

        self.review_images_container.content = ft.ListView(
            controls=review_groups,
            spacing=15,
            expand=True,
        )

        self.review_images_container.update()

    def _select_review_image(self, image_id, channel_id):

        self.image_id = image_id
        self.channel_id = channel_id

        # Auswahl im Review-Container aktualisieren
        for (card_image_id, card_channel_id), card in self._review_image_cards.items():
            is_selected = (
                    card_image_id == image_id
                    and card_channel_id == channel_id
            )

            card.border = (
                ft.Border.all(3, HIGHLIGHT_COLOR)
                if is_selected else None
            )

        self.review_images_container.update()

        # Bild auch im Editor öffnen
        self._canvas.select_image(
            image_id,
            channel_id,
            self.user_segmentation_channel
        )

    def _build_gallery_entry(self, image_id, group_row):

        return ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Text(
                            f"{image_id}",
                            weight=ft.FontWeight.BOLD,
                            text_align=ft.TextAlign.CENTER
                        ),
                        self._icon_check[image_id],
                        self._icon_x[image_id],
                        self._icon_reviewed[image_id],
                    ],
                    spacing=2,
                ),
                group_row,
            ],
            spacing=10,
        )

    def _update_review_progress(self, progress, current, total):

        self.review_progress_bar.value = progress

        self.review_progress_text.value = (
            f"Analysing images: {current} / {total} "
            f"({progress:.0%})"
        )

        self.review_progress_bar.update()
        self.review_progress_text.update()

    def get_approved_training_data(self):

        training_data = []

        for image_id in self.approved_training_images:

            image_channels = self.inputs.image_paths.data.get(
                image_id, {}
            )

            mask_channels = self.inputs.mask_paths.data.get(
                image_id, {}
            )

            for channel_id, image_path in image_channels.items():

                mask_path = mask_channels.get(channel_id)

                if mask_path is None:
                    continue

                training_data.append({
                    "image_id": image_id,
                    "channel_id": channel_id,
                    "image_path": image_path,
                    "mask_path": mask_path,
                })

        return training_data

    def prepare_active_learning_training_data(self):

        working_dir = pathlib.Path(self.get_working_directory())
        training_dir = working_dir / "approved_training"

        training_dir.mkdir(parents=True, exist_ok=True)

        for file in training_dir.iterdir():
            if file.is_file():
                file.unlink()

        copied_images = 0

        for image_id in self.approved_training_images:

            image_channels = self.inputs.image_paths.data.get(
                image_id, {}
            )

            mask_channels = self.inputs.mask_paths.data.get(
                image_id, {}
            )

            for channel_id, image_path in image_channels.items():

                mask_path = mask_channels.get(channel_id)

                if not mask_path:
                    continue

                image_path = pathlib.Path(image_path)
                mask_path = pathlib.Path(mask_path)

                if not image_path.is_file():
                    continue

                if not mask_path.is_file():
                    continue

                shutil.copy2(
                    image_path,
                    training_dir / image_path.name,
                )

                shutil.copy2(
                    mask_path,
                    training_dir / mask_path.name,
                )

                copied_images += 1

        if copied_images == 0:
            raise ValueError(
                "No valid image-mask pairs found for training."
            )

        return training_dir, copied_images

    def _get_model_options(self):
        options = [
            ft.dropdown.Option(
                key=v.value.name,
                text=v.value.name,
            )
            for v in ModelType
        ]

        models_dir = pathlib.Path.home() / ".cellsepi" / "models"
        print("model_dir", models_dir)

        if models_dir.exists():
            for model_file in sorted(models_dir.iterdir()):
                if model_file.is_file():
                    options.append(
                        ft.dropdown.Option(
                            key=str(model_file),
                            text=model_file.stem,
                        )
                    )

        return options

    def _reset_review_selection(self):
        self.sampling_button.visible = (
                self.learning_strategy_dropdown.value in ("Assisted", "Hybrid")
        )

        self.review_progress_bar.visible = False
        self.review_progress_bar.value = 0

        self.review_progress_text.value = ""

        self.sampling_button.update()
        self.review_progress_bar.update()
        self.review_progress_text.update()

    def _on_uncertainty_threshold_changed(self, e):
        self.uncertainty_threshold_value.value = (
            f"{self.uncertainty_threshold_slider.value:.2f}"
        )
        self.uncertainty_threshold_value.update()

    def toggle_image_area(self, e):
        self.image_area_visible = not self.image_area_visible

        self.image_container.visible = self.image_area_visible
        self.image_container.expand = self.image_area_visible

        self._control_panel.height = (
            220 if self.image_area_visible else None
        )
        self._control_panel.expand = not self.image_area_visible

        self.toggle_button.icon = (
            ft.Icons.KEYBOARD_ARROW_UP
            if self.image_area_visible
            else ft.Icons.KEYBOARD_ARROW_DOWN
        )

        self._editor_panel.update()


    def destroy(self):
        if self in self._instances:
            self._instances.remove(self)

        # Bildanzeige zurücksetzen
        if self._canvas is not None:
            self._canvas.reset_image(without_update=True)

        # Referenzen auf Bilddaten und GUI-Controls lösen
        self._selected_images_visualise.clear()
        self._image_gallery.controls.clear()

        super().destroy()

    def _toggle_image_for_review(self, image_id):
        if image_id in self.selected_for_review:
            self.selected_for_review.remove(image_id)
        else:
            self.selected_for_review.add(image_id)

        for channel_id, indicator in self._selected_images_visualise[image_id].items():
            indicator.visible = image_id in self.selected_for_review
            indicator.update()

        self._update_review_images()
        self.update_review_icons()

    def _remove_review_image(self, image_id):
        self.selected_for_review.discard(image_id)

        for indicator in self._selected_images_visualise[image_id].values():
            indicator.visible = False
            indicator.update()

        self.update_review_icons()
        self._update_review_images()

    def _on_select_images_for_review(self, e):
        if self.learning_strategy == "Assisted":
            e.page.run_task(self.update_review_selection)

        elif self.learning_strategy == "Manual":
            self.manual_selection_mode = not self.manual_selection_mode
            if self.image_id is not None and self.channel_id is not None:
                self._selected_images_visualise[self.image_id][self.channel_id].visible = False

            self.image_id = None
            self.channel_id = None

            # Canvas leeren
            self._canvas.reset_image(without_update=True)
            self.sampling_button.text = (
                "Finish selection"
                if self.manual_selection_mode
                else "Select images for review"
            )
            self.sampling_button.update()

    def _get_image_gallery(self):
        return self._image_gallery

    def get_image_paths(self):
        return self.inputs.image_paths.data

    def set_mask_paths(self, mask_paths):
        self.inputs.mask_paths.data = mask_paths

    def get_mask_paths(self):
        return self.inputs.mask_paths.data

    def set_ouputs_mask_paths(self,mask_paths):
        self.outputs.mask_paths.data = mask_paths

    def _get_event_manager(self):
        return self.event_manager

    def _get_cancel_event(self):
        return self._cancel_event

    def _get_gui(self):
        return None