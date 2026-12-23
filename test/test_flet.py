import flet as ft

def main(page: ft.Page):
    page.title = "Flet-Test"
    page.window.width = 800
    page.window.height = 600
    page.add(ft.Text("Flet-Fenster funktioniert!"))
    page.window.visible = True
    page.update()

if __name__ == "__main__":
    ft.run(main, view=ft.AppView.FLET_APP)