# TODO

- Learn distances in meters from a depth model. This is next.
- Save and export the model `kit train depth` trains. It is thrown away now.
- Score a simulator run for depth against the true depth.
- More scenes. Try the OpenDroneMap sample photo sets first, then AerialMetric's scenes.
- Check the rebuilt Graz scene against the laser scans that come in its download.
- Get scale from the drone's altitude, or from a second camera.
- Try a depth model that is given the camera's focal length (MoGe-2, UniDepth).
- Test segmentation on a place the model was not trained on.
- True labels in the simulator. Needs scenes built from separate objects, which it cannot load.
- Score the exported model file. Only the PyTorch model has been scored.
- Run the simulator on Linux and on PACE. Only the Mac has been run.
