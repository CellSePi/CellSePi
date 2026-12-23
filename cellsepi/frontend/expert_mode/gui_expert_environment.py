import flet as ft
from typing import Type

from backend.expert_mode.listener import EventListener, PipelineStateChangeEvent, Event, PipelineStates


class ExpertEnvironment(ft.Container):
    def __init__(self, gui):
        super().__init__()
        self.gui = gui
        self.text = ft.Text("Go To Expert Mode")
        self.button_event = ft.PopupMenuItem(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.EXIT_TO_APP),
                    self.text
                ]
            ),
            on_click=lambda e: self.change_environment(e),
        )
        self.switch_icon = ft.Icon(ft.Icons.REBASE_EDIT)
        self.button_expert_environment_menu = ft.PopupMenuButton(
            items=[self.button_event],
            content=self.switch_icon,
            tooltip="Expert Mode",
            on_open=lambda _: self.text.update(),
        )
        self.content = self.button_expert_environment_menu
        self.padding = 10
        self.alignment = ft.Alignment.TOP_RIGHT
        self.old_view: tuple[float, float,float] = (0.0, 0.0, 1.0)

    def change_environment(self, e):
        if self.text.value == "Go To Expert Mode":
            self.page.run_task(self.go_to_expert_environment, e)
        else:
            self.page.run_task(self._async_save_transformation_data)

            self.gui.ref_builder_environment.current.visible = False
            self.gui.ref_training_environment.current.visible = False
            self.gui.ref_active_learning_environment.current.visible = False

            self.gui.ref_seg_environment.current.visible = True
            self.gui.ref_gallery_environment.current.visible = True

            # Directory zurück an den normalen Platz
            self.gui.active_learning_directory_host.content = None
            self.gui.normal_directory_host.content = self.gui.directory_panel

            self.page.title = "CellSePi"
            self.gui.page.update()

            self.text.value = "Go To Expert Mode"
            self.gui.training_environment.text.value = "Go To Training"
            self.gui.active_learning_environment.text.value = "Go To Active Learning"

    async def _async_save_transformation_data(self):
        self.old_view = await self.gui.builder_environment.interactive_view.get_transformation_data()

    async def go_to_expert_environment(self, e):
        self.gui.ref_builder_environment.current.visible = True
        self.gui.ref_gallery_environment.current.visible = False
        self.gui.ref_training_environment.current.visible = False
        self.gui.ref_seg_environment.current.visible = False
        self.gui.ref_active_learning_environment.current.visible = False

        # Directory zurücksetzen, falls Active Learning aktiv war
        self.gui.active_learning_directory_host.content = None
        self.gui.normal_directory_host.content = self.gui.directory_panel

        star = "*" if not await self.gui.builder_environment.pipeline_storage.check_saved() else ""

        self.page.title = (
            f"CellSePi - {self.gui.builder_environment.pipeline_gui.pipeline_name}{star}"
        )

        self.gui.page.update()

        self.text.value = "Exit Expert Mode"
        self.gui.training_environment.text.value = "Go To Training"
        self.gui.active_learning_environment.text.value = "Go To Active Learning"

        self.page.run_task(self._update_view)

    async def _update_view(self):
        """
        Loads the view of the expert environment, so its view has the original state when leaving the environment.
        """
        await self.gui.builder_environment.interactive_view.set_transformation_data(self.old_view[0], self.old_view[1],self.old_view[2],300)
        self.gui.builder_environment.interactive_view.update()

class PipelineStateListener(EventListener):
    def __init__(self,gui):
        self.gui = gui
        self.event_type = PipelineStateChangeEvent

    def get_event_type(self) -> Type[Event]:
        return self.event_type

    def _update(self,event: PipelineStateChangeEvent) -> None:
        if event.pipeline_state == PipelineStates.IDLE:
            self.gui.training_environment.enable_switch_environment()
        elif event.pipeline_state == PipelineStates.RUNNING:
            self.gui.training_environment.disable_switch_environment()