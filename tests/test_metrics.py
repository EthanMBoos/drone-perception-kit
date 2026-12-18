import numpy as np

from perception_kit.train.metrics import confusion, depth_errors, fit_scale_shift, iou, merge


def test_iou_of_a_perfect_and_a_half_right_prediction():
    truth = np.array([0, 0, 1, 1, 255])
    assert iou(confusion(truth, truth.clip(0, 1), 2)).tolist() == [1, 1]
    cm = confusion(truth, np.array([0, 1, 1, 1, 0]), 2)
    assert cm.tolist() == [[1, 1], [0, 2]]
    assert np.allclose(iou(cm), [1 / 2, 2 / 3])


def test_merge_adds_the_fine_classes():
    cm = np.array([[5, 1, 0], [2, 3, 0], [0, 0, 4]])
    assert merge(cm, np.array([0, 0, 1]), 2).tolist() == [[11, 0], [0, 4]]


def test_depth_errors_skip_pixels_without_truth():
    truth = np.array([10.0, 20.0, 0.0])
    e = depth_errors(truth, np.array([11.0, 20.0, 99.0]))
    assert np.isclose(e["abs_rel"], 0.05) and np.isclose(e["mae_m"], 0.5) and e["delta1"] == 1


def test_scale_and_shift_recover_metric_depth():
    truth = np.linspace(5, 50, 40)
    rel = 3 / truth + 0.2
    assert np.allclose(fit_scale_shift(truth, rel), truth)
