import numpy as np
import torch
from torch import nn

from perception_kit import view
from perception_kit.model.export import export
from perception_kit.model.predict import Model


class BrightIsClassOne(nn.Module):
    """Scores at a quarter of the input's size, as the real models give."""

    def forward(self, x):
        gray = nn.functional.avg_pool2d(x.mean(1, keepdim=True), 4)
        return torch.cat([-gray, gray], 1)


def test_an_exported_model_labels_a_frame_of_another_size(tmp_path):
    classes = [{"name": "dark", "color": [0, 0, 0]}, {"name": "bright", "color": [255, 255, 255]}]
    export(BrightIsClassOne(), "labels", tmp_path, {"classes": classes}, width=64, height=32)
    model = Model(tmp_path)
    frame = np.zeros((90, 160, 3), np.uint8)
    frame[:, 80:] = 255
    labels = model(frame)
    assert labels.shape == (90, 160) and labels.dtype == np.uint8
    assert labels[:, :70].max() == 0 and labels[:, 90:].min() == 1
    assert model.picture(labels).size == view.SIZE
    scores = model.scores(frame)
    assert scores.shape == (2, 90, 160)
    assert np.allclose(scores.sum(0), 1, atol=1e-3) and (scores.argmax(0) == labels).mean() > 0.99
