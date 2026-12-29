
import flet as ft

from backend.active_learning_base import ActiveLearningBase
from image_editing_view import ImageEditingView


class ActiveLearning(ft.Container, ActiveLearningBase):

    def __init__(self, gui):
        ft.Container.__init__(self)

        self.gui = gui

        self.active_learning_canvas = ImageEditingView(
            on_mask_change=self._mask_update_async
        )

        # Menüeintrag
        self.text = ft.Text("Go To Active Learning")

        self.button_event = ft.PopupMenuItem(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.EXIT_TO_APP),
                    self.text,
                ]
            ),
            on_click=self.change_environment,
        )

        self.switch_icon = ft.Icon(ft.Icons.AUTORENEW)

        self.button_al_environment_menu = ft.PopupMenuButton(
            items=[self.button_event],
            content=self.switch_icon,
            tooltip="Active Learning",
            on_open=lambda _: self.text.update(),
        )

        self.content = self.button_al_environment_menu
        self.padding = 10
        self.alignment = ft.Alignment.TOP_RIGHT


        self._init_active_learning(False)
        self._selected_images_visualise = (
            self.gui.directory.active_learning_selected_visualise
        )
        self._initialize_reviewed_indicators()


        self.user_segmentation_channel = (
            self.gui.csp.config.get_bf_channel()
        )


    def get_image_paths(self):
        return self.gui.csp.image_paths

    def get_mask_paths(self):
        return self.gui.csp.mask_paths

    def set_mask_paths(self, mask_paths):
        self.gui.csp.mask_paths = mask_paths

    def _get_image_gallery(self):
        return self.gui.active_learning_directory_host

    def _get_canvas(self):
        return self.active_learning_canvas

    def go_to_active_learning_environment(self, e=None):
        self.gui.ref_seg_environment.current.visible = False
        self.gui.ref_training_environment.current.visible = False
        self.gui.ref_builder_environment.current.visible = False
        self.gui.ref_gallery_environment.current.visible = False

        self.gui.normal_directory_host.content = None
        for channels in self.gui.directory.selected_images_visualise.values():
            for indicator in channels.values():
                indicator.visible = False
                indicator.update()
        self.gui.active_learning_directory_host.content = self.gui.directory_panel

        self.gui.ref_active_learning_environment.current.visible = True



        self.gui.training_environment.text.value = "Go To Training"
        self.gui.ex_mode.text.value = "Go To Expert Mode"

        self.gui.page.update()

        self.text.value = "Exit Active Learning"

    def exit_active_learning_environment(self, e=None):

        #self.gui.canvas.on_mask_change = self.original_mask_callback
        self.gui.active_learning_directory_host.content = None
        self.gui.normal_directory_host.content = self.gui.directory_panel
        for channels in self.gui.directory.active_learning_selected_visualise.values():
            for indicator in channels.values():
                indicator.visible = False
                indicator.update()
        self.gui.ref_active_learning_environment.current.visible = False
        self.gui.ref_seg_environment.current.visible = True
        self.gui.ref_gallery_environment.current.visible = True

        self.text.value = "Go To Active Learning"

        self.gui.page.update()


    def change_environment(self, e):
        if self.text.value == "Go To Active Learning":
            self.go_to_active_learning_environment(e)
        else:
            self.exit_active_learning_environment(e)
    def get_working_directory(self):
        return self.gui.csp.working_directory

    def _get_event_manager(self):
        return None

    def _get_cancel_event(self):
        return None

    def _get_gui(self):
        print("gui:", self.gui)
        return self.gui

    def _get_icon_check(self):
        return self.gui.directory.icon_check

    def _get_icon_x(self):
        return self.gui.directory.icon_x

    def _get_icon_reviewed(self):
        return self.gui.directory.icon_reviewed

    def initialize_canvas(self):
        self._canvas.set_main_paths(self.get_image_paths())
        self._canvas.set_mask_paths(self.get_mask_paths())
        self._canvas.reset_image(without_update=True)

    def get_preview_image_paths(self):
        return self.gui.directory.preview_image_paths