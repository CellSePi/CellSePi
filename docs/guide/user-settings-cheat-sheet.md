# CellSePi settings cheat sheet

Quick reference to the settings currently exposed in the built-in UI. Expert Mode settings belong to each pipeline
module; application settings are under **Options → Settings**.

## Main window

| Control                          | Effect                                                                                                                                                                                                            |
|----------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Input type**                   | Chooses the supported file or directory format to load (for example, LIF, ND2, CZI, or TIFF).                                                                                                                     |
| **Profile**                      | Named profile stores **Segmentation Channel**, **Mask Suffix**, **Channel Prefix**, and **Diameter**. Match these to your image channels and mask filenames; the diameter estimates object size for segmentation. |
| **Model**                        | Select a built-in Cellpose model or choose a custom model file; the selected model runs on the active channel/profile.                                                                                            |
| **Auto brightness and contrast** | Automatically adjusts the preview; turn it off to use the **Brightness** and **Contrast** sliders. These change display only.                                                                                     |
| **Options menu**                 | Provides theme, mask/outline colors and mask opacity, plus CPU/GPU selection (GPU is available only when supported).                                                                                              |

## Expert Mode modules

| Module                    | Settings and effect                                                                                                                                                                                                                                                                                                                                                                                        |
|---------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Read Files**            | File path and format (`LIF`, `ND2`, `CZI`, or `OME-TIFF`); **Overwrite** decides whether existing extracted data are replaced.                                                                                                                                                                                                                                                                             |
| **Read Directory**        | Directory and directory format (`ND2` or TIFF); **Overwrite**, **Channel Prefix**, and **Mask Suffix** control extraction and how image channels and existing masks are recognized.                                                                                                                                                                                                                        |
| **Project 3D to 2D**      | **Projection Type**: Z-maximum keeps the brightest value per pixel; Z-mean averages the stack. Both produce a 2D image.                                                                                                                                                                                                                                                                                    |
| **Image Segmentation**    | **Model Type** and, for a custom model, **Model Path**; **Segmentation Channel**, **Diameter**, and **Mask Suffix** set the input and output naming. **Overwrite Existing Masks** replaces masks on that channel.                                                                                                                                                                                          |
| **Spot Detection**        | **Segmentation Channel**, **Mask Suffix**, and **Mask Spot Radius** set the input and output mask. **Remove Duplicate** filters duplicate detections; **Use Threshold** enables a manual threshold (otherwise it is estimated). **Use Log Kernel and Minimum Distance** switches from physical voxel/spot-radius settings (nm) to LoG kernel and minimum-distance settings (pixels), separately for X/Y/Z. |
| **Review**                | **Segmentation Channel** chooses the masks shown for editing; **Mask Suffix** names newly created masks.                                                                                                                                                                                                                                                                                                   |
| **Active Learning**       | Custom panel for image selection, mask review, training, and re-segmentation; see [Active Learning](#active-learning).                                                                                                                                                                                                                                                                                     |
| **Mask Operations**       | Select **Difference**, **Union**, or **Intersection**, and the source channels **A** and **B**. The operation changes which labeled regions are kept or combined.                                                                                                                                                                                                                                          |
| **Image Readout**         | **Mask Type** (cytoplasm, nuclei, spot, or custom), optional custom type, export folder/name/format, segmentation channel, and channel prefix determine the measurements and output file.                                                                                                                                                                                                                  |
| **Image and Mask Export** | **Export File Path** and **Channel Prefix** set the destination and exported channel naming.                                                                                                                                                                                                                                                                                                               |
| **Colocalization**        | Cytoplasm/nuclei mask channels, X/Y and Z **Colocalization Radius**, and export folder/format. Larger radii count objects within a wider neighborhood.                                                                                                                                                                                                                                                     |

Plugin modules may provide additional settings of their own.

## Fine-tuning / Training

Training uses the images and masks currently loaded in the main window; the active profile’s mask suffix is used to find
label files.

| Setting                          | Effect                                                                                           |
|----------------------------------|--------------------------------------------------------------------------------------------------|
| **Model Type**                   | Chooses the Cellpose model family; some choices change the suggested training values.            |
| **Retrain Model** + model picker | Starts from an existing checkpoint instead of a new model.                                       |
| **Model Name**                   | Name for the saved model. The shown **Directory** is the model output location.                  |
| **Epochs**                       | Number of training passes; more can improve fit but take longer and may overfit.                 |
| **Learning Rate**                | Size of weight updates; larger values learn faster but can be less stable.                       |
| **Weight Decay**                 | Regularization strength; higher values discourage overly complex fits.                           |
| **Diameter**                     | Expected object size for model families that use it; disabled for SAM/DINO variants.             |
| **Batch Size**                   | Displayed in the UI, but currently not passed to the training worker; changing it has no effect. |

Use the main Options menu’s **CPU/GPU** selector to choose the available compute device. **Settings → Data
Augmentation** controls the augmentations applied during training.

## Active Learning

| Setting / action              | Effect                                                                                                                                                                                     |
|-------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Manual / Assisted**         | Manual lets you choose images; Assisted ranks images by the proportion of low-confidence cells.                                                                                            |
| **Sampling size**             | Number of images selected by Assisted mode.                                                                                                                                                |
| **Uncertainty threshold**     | Flow-error cutoff used to flag low-confidence cells; lowering it generally flags more cells.                                                                                               |
| **Review / Mark as reviewed** | Inspect and edit a mask, then approve it for the training set.                                                                                                                             |
| **Training settings**         | Model type, epochs, learning rate, weight, model name, and applicable diameter; **Retrain existing model** enables a pretrained-model path. **Use GPU** selects GPU for this training run. |
| **Segmentation settings**     | Choose the segmentation model, channel, and diameter before running segmentation on the loaded images.                                                                                     |

### Options → Settings

| Group                 | Settings and effect                                                                                                                                                                                                                                                                  |
|-----------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Cache**             | **Cutoff** sets how many recent cache entries to retain; higher values use more disk space.                                                                                                                                                                                          |
| **Performance**       | **Segmentation Downscaling** changes processing resolution; **Visualization Downscaling** changes preview resolution. Choose Disabled, Pixels, or Fraction and adjust its size limit. Smaller resolutions can reduce memory and runtime but lose detail.                             |
| **Image**             | **Normalize Gallery** enables gallery normalization. **Margin** excludes image borders; **Lower/Upper Quantile** set the intensity range used for normalization.                                                                                                                     |
| **Segmentation**      | **Delete Small Masks** removes objects below **Mask Deletion Diameter**. **Flow Threshold** controls Cellpose flow-quality filtering; **Evaluate Without Flow Threshold** disables that filter. **Low Confidence Threshold** sets the cutoff used for low-confidence display/review. |
| **Data Augmentation** | **Standard Augmentation** adds geometric transformations. **Additional Augmentation** adds intensity variation controlled by **Brightness**, **Contrast**, and **Noise Std**.                                                                                                        |

Press **Save** to keep changes, **Reset** to restore defaults, or close/cancel to discard unsaved edits.