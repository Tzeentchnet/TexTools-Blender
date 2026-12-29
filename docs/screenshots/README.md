# Screenshots Of The Manual

These scripts make all the images in [docs/ui/](../ui/). They open Blender, use the add-on on objects that they model themselves, capture the window, and then crop and label the captures.

## Requirements

- Blender. The current images were made with 5.3, and 5.2 gives nearly the same ones.
- Python 3 with [Pillow](https://pypi.org/project/pillow/) 10.1 or later: `pip install pillow`
- A screen of at least 2560 × 1440 pixels. The scripts stop with an error if a window doesn't fit.

They have only been tested on Windows. On other systems, the labels may use another font.

## Make The Images

Run these commands from the repository root. This replaces all the images, and takes about a minute:

```powershell
python docs/screenshots/make.py --blender "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
```

To replace only some images, add their names without `.png`:

```powershell
python docs/screenshots/make.py --blender "<path>" rectify panel-uv-layout
```

Several Blender windows open and close by themselves. You can keep working, because they ignore the mouse and the keyboard, and they don't use your Blender settings.

| Option | Use it to |
| --- | --- |
| `--blender` | Choose the Blender program. Not needed if `blender` is on `PATH`. |
| `--out` | Write the images to another folder, for example to compare them first. |
| `--reuse` | Use the captures of the last run. This is faster while you change [compose.py](compose.py). |
| `--jobs` | Set how many Blender windows run at the same time. The default is 3. |
| `--work` | Choose the folder for captures and logs. By default it is `textools-screenshots` in the temporary folder. |

Look at the new images before you commit them. If a scene fails, the script names its log file and skips the images that need it.

> [!WARNING]
> Don't publish the captures in the work folder. The one of the preferences shows the path of the add-on, which can contain your user name. The finished image leaves that part out.

## Files

| File | Contents |
| --- | --- |
| [make.py](make.py) | The command. Starts Blender for each scene, and then makes the images. |
| [session.py](session.py) | Runs in Blender. Loads the add-on, plays a scene, and has the functions that scenes use. |
| [scenes/](scenes/) | What to do in Blender and when to capture it, with one file for each topic. |
| [props.py](props.py) | The objects in the images. Model new ones here too, so that no image depends on someone else's work. |
| [compose.py](compose.py) | One function for each image, which crops, labels, and combines captures. |

## Change An Image

**A panel changed.** Run the script for its image. If buttons moved, the numbers no longer line up. Their heights are in the function of that image in [compose.py](compose.py).

**A new image:**

1. Add the steps to a file in [scenes/](scenes/), and call `shot` with a name for the capture. If the file is new, add it to `SCENES` in [make.py](make.py).
2. Add a function to [compose.py](compose.py) that returns the finished picture. Mark it with `@image`, the file name, and the scene.
3. Run `make.py` with the name of the image.
4. Show the image in [the manual](../manual.md).
