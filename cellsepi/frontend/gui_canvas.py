async def update_main_image(img_id, channel_id, gui, canvas, on_click=True):
    if on_click:
        if gui.csp.image_id is not None and gui.csp.image_id in gui.directory.selected_images_visualise:
            if gui.csp.channel_id is not None and gui.csp.channel_id in gui.directory.selected_images_visualise[
                gui.csp.image_id
            ]:
                gui.directory.selected_images_visualise[
                    gui.csp.image_id
                ][gui.csp.channel_id].visible = False
                gui.directory.selected_images_visualise[
                    gui.csp.image_id
                ][gui.csp.channel_id].update()

    gui.csp.image_id = img_id
    gui.csp.channel_id = channel_id

    gui.directory.selected_images_visualise[img_id][channel_id].visible = True
    gui.directory.selected_images_visualise[img_id][channel_id].update()

    if on_click:
        gui.contrast_slider.value = 1.0
        gui.brightness_slider.value = 1.0
        canvas.brightness = 1.0
        canvas.contrast = 1.0

    if not canvas.auto_adjust:
        gui.contrast_slider.disabled = False
        gui.brightness_slider.disabled = False

    gui.contrast_slider.update()
    gui.brightness_slider.update()

    canvas.select_image(
        img_id,
        channel_id,
        gui.csp.config.get_bf_channel(),
    )